"""Wayland input-method v2 client (zwp_input_method_v2), for wlroots compositors.

Sway, Hyprland, labwc, river, Wayfire and other wlroots-based desktops tell an input method when a
text field gains or loses focus through this protocol, and let it insert text with commit_string.
It is the counterpart of inputmethod.py, which speaks the older v1 protocol that KWin uses. This
class has the same signals and methods, so the rest of the app doesn't care which one is in use.

Unlike KWin, these compositors don't start the input method for us: we connect to the Wayland
socket ourselves, find the seat and the input-method manager, and ask for the input method.
"""
import os
import socket
import sys
import time
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal

from .inputmethod import DISPLAY_ID, _read_string, _string

DEBUG = bool(os.environ.get("OSK_DEBUG"))

# wl_display requests / events
SYNC, GET_REGISTRY = 0, 1
# zwp_input_method_v2 events
ACTIVATE, DEACTIVATE, SURROUNDING_TEXT, TEXT_CHANGE_CAUSE, CONTENT_TYPE, DONE, UNAVAILABLE = range(7)
# zwp_input_method_v2 requests
COMMIT_STRING, SET_PREEDIT_STRING, DELETE_SURROUNDING_TEXT, COMMIT = 0, 1, 2, 3


def socket_path():
    """Where the compositor's Wayland socket is, or None."""
    name = os.environ.get("WAYLAND_DISPLAY", "")
    if name.startswith("/"):
        return name
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and name:
        return os.path.join(runtime, name)
    return None


class InputMethodV2(QObject):
    activated = pyqtSignal()
    deactivated = pyqtSignal()
    contentPurpose = pyqtSignal(int)
    contentType = pyqtSignal(int, int)    # (hint bits, purpose)
    surroundingText = pyqtSignal(str)     # the field's text before the cursor
    failed = pyqtSignal(str)

    def __init__(self, sock=None):
        super().__init__()
        if sock is None:
            path = socket_path()
            if not path:
                raise OSError("no Wayland socket (WAYLAND_DISPLAY is not set)")
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(path)
        self.sock = sock
        self.sock.setblocking(False)
        self.next_id = 2
        self.buf = b""
        self.seat = None
        self.manager = None
        self.im = None
        self.closed = False
        self.serial = 0            # number of `done` events seen; commit() must quote it
        self._active = False
        self._pending = {"active": None, "purpose": None, "hint": 0, "before": None}
        # Compositors drop a commit that quotes a stale serial, and each commit makes the application
        # answer with one or more `done` events. So after committing we wait until those have stopped
        # arriving (_settle) before committing more; text typed in the meantime is joined up and sent
        # together. _release is the upper limit, for fields whose application never answers.
        self._waiting = False
        self._queued = ""
        self._release = QTimer(self, singleShot=True, interval=250, timeout=self._flush)
        self._settle = QTimer(self, singleShot=True, interval=40, timeout=self._flush)
        self.registry = self._new_id()
        self.callback = self._new_id()
        self.notifier = QSocketNotifier(self.sock.fileno(), QSocketNotifier.Type.Read)
        self.notifier.activated.connect(self._readable)
        self._send(DISPLAY_ID, GET_REGISTRY, struct.pack("<I", self.registry))
        self._send(DISPLAY_ID, SYNC, struct.pack("<I", self.callback))   # tells us when all globals arrived

    @property
    def active(self):
        return self._active

    def _new_id(self):
        i = self.next_id
        self.next_id += 1
        return i

    def _send(self, obj, opcode, payload=b""):
        if self.closed:
            return
        try:
            self.sock.sendall(struct.pack("<II", obj, ((8 + len(payload)) << 16) | opcode) + payload)
        except OSError as e:
            self.failed.emit(str(e))

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.notifier.setEnabled(False)
        self._release.stop()
        self._settle.stop()
        self._queued = ""
        was_active, self._active = self._active, False
        try:
            self.sock.close()
        except OSError:
            pass
        if was_active:
            self.deactivated.emit()

    def commit(self, text):
        """Type text into the focused field (any Unicode). False if no field is active."""
        if not self._active or self.im is None:
            return False
        if self._waiting:
            self._queued += text
            return True
        self._send_commit(text)
        return True

    def _send_commit(self, text):
        if DEBUG:
            print("%.2f im commit" % time.monotonic(), repr(text), "serial", self.serial, file=sys.stderr, flush=True)
        self._send(self.im, COMMIT_STRING, _string(text))
        self._send(self.im, COMMIT, struct.pack("<I", self.serial))
        self._waiting = True
        self._release.start()

    def _flush(self):
        self._settle.stop()
        self._release.stop()
        self._waiting = False
        if self._queued and self._active and self.im is not None:
            text, self._queued = self._queued, ""
            self._send_commit(text)
        else:
            self._queued = ""

    def delete_before(self, count):
        """Delete `count` bytes before the cursor (used by compositors' own text-editing needs)."""
        if not self._active or self.im is None:
            return False
        self._send(self.im, DELETE_SURROUNDING_TEXT, struct.pack("<II", count, 0))
        self._send(self.im, COMMIT, struct.pack("<I", self.serial))
        return True

    # ---- incoming ----
    def _readable(self):
        try:
            data = self.sock.recv(65536)
        except BlockingIOError:
            return
        except OSError as e:
            data = b""
            self.failed.emit(str(e))
        if not data:
            self.notifier.setEnabled(False)
            self.failed.emit("connection closed")
            return
        self.buf += data
        while len(self.buf) >= 8:
            obj, word = struct.unpack_from("<II", self.buf)
            size, opcode = word >> 16, word & 0xFFFF
            if size < 8 or len(self.buf) < size:
                break
            body, self.buf = self.buf[8:size], self.buf[size:]
            self._event(obj, opcode, body)

    def _bind(self, name, interface, version):
        new = self._new_id()
        self._send(self.registry, 0, struct.pack("<I", name) + _string(interface) + struct.pack("<II", version, new))
        return new

    def _event(self, obj, opcode, body):
        if obj == DISPLAY_ID and opcode == 0:                     # wl_display.error
            _, code = struct.unpack_from("<II", body)
            msg, _ = _read_string(body, 8)
            self.failed.emit(f"Wayland error {code}: {msg}")
        elif obj == self.registry and opcode == 0:                # wl_registry.global
            (name,) = struct.unpack_from("<I", body)
            interface, off = _read_string(body, 4)
            (version,) = struct.unpack_from("<I", body, off)
            if interface == "wl_seat" and self.seat is None:
                self.seat = self._bind(name, interface, min(version, 5))
            elif interface == "zwp_input_method_manager_v2" and self.manager is None:
                self.manager = self._bind(name, interface, 1)
        elif obj == self.callback and opcode == 0:                # wl_callback.done: all globals seen
            if self.manager is None:
                self.failed.emit("this compositor doesn't support input methods (zwp_input_method_manager_v2)")
            elif self.seat is None:
                self.failed.emit("no seat available")
            else:
                self.im = self._new_id()
                self._send(self.manager, 0, struct.pack("<II", self.seat, self.im))   # get_input_method
        elif self.im is not None and obj == self.im:
            self._input_method_event(opcode, body)

    def _input_method_event(self, opcode, body):
        if DEBUG:
            print("%.2f im event" % time.monotonic(), ("activate", "deactivate", "surrounding", "cause", "content", "done", "unavailable")[opcode], file=sys.stderr, flush=True)
        p = self._pending
        if opcode == ACTIVATE:
            p["active"] = True
            p["before"] = p["purpose"] = None
        elif opcode == DEACTIVATE:
            p["active"] = False
        elif opcode == SURROUNDING_TEXT:
            text, off = _read_string(body, 0)
            cursor, _ = struct.unpack_from("<II", body, off)
            p["before"] = text.encode()[:cursor].decode(errors="ignore")   # cursor is a byte offset
        elif opcode == CONTENT_TYPE:
            p["hint"], p["purpose"] = struct.unpack_from("<II", body)
        elif opcode == DONE:
            self.serial += 1
            self._apply()
            if self._waiting:
                self._settle.start()          # more may follow straight away; wait for quiet
        elif opcode == UNAVAILABLE:
            self.failed.emit("another input method is already running on this seat")

    def _apply(self):
        """A `done` event: the compositor's batched state changes take effect together."""
        p = self._pending
        now = p["active"]
        p["active"] = None
        if now is False:
            self._queued, self._waiting = "", False
        if now is True:
            newly = not self._active
            self._active = True
            if newly:
                self.activated.emit()
        elif now is False and self._active:
            self._active = False
            self.deactivated.emit()
        if self._active:
            if p["purpose"] is not None:
                self.contentType.emit(p["hint"], p["purpose"])
                self.contentPurpose.emit(p["purpose"])
            if p["before"] is not None:
                self.surroundingText.emit(p["before"])
        p["purpose"] = p["before"] = None
