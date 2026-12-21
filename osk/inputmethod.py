"""Plasma input-method connection (zwp_input_method_v1), spoken directly over the Wayland socket.

When KWin is set to use this keyboard as its virtual keyboard, it starts us with WAYLAND_SOCKET set:
a private connection that is allowed to bind zwp_input_method_v1. KWin then sends `activate` when a
text field gains focus and `deactivate` when it loses it, which is what opens and closes the keyboard.

The protocol is small enough to handle by hand: we only need the registry, the bind, the two
input-method events, and commit_string to type text into the focused field.
"""
import os
import socket
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, pyqtSignal

DISPLAY_ID = 1

# text-input content purposes (zwp_text_input_v1)
PURPOSE_DIGITS, PURPOSE_NUMBER, PURPOSE_PHONE = 2, 3, 4


def _string(s):
    data = s.encode() + b"\0"
    pad = (4 - len(data) % 4) % 4
    return struct.pack("<I", len(data)) + data + b"\0" * pad


def _read_string(buf, off):
    (length,) = struct.unpack_from("<I", buf, off)
    text = buf[off + 4: off + 4 + length - 1].decode(errors="replace")
    return text, off + 4 + ((length + 3) // 4) * 4


class InputMethod(QObject):
    activated = pyqtSignal()
    deactivated = pyqtSignal()
    contentPurpose = pyqtSignal(int)
    contentType = pyqtSignal(int, int)    # (hint bits, purpose)
    surroundingText = pyqtSignal(str)     # the field's text before the cursor
    failed = pyqtSignal(str)

    def __init__(self, fd):
        super().__init__()
        self.sock = socket.socket(fileno=fd)
        self.sock.setblocking(False)
        self.next_id = 2
        self.registry = self._new_id()
        self.globals = {}          # interface name -> (registry name, version), for bind()
        self.handlers = {}         # object id -> callable(opcode, body): lets other code share this connection
        self.im = None
        self.context = None
        self.serial = 0
        self.buf = b""
        self.notifier = QSocketNotifier(self.sock.fileno(), QSocketNotifier.Type.Read)
        self.notifier.activated.connect(self._readable)
        self._send(DISPLAY_ID, 1, struct.pack("<I", self.registry))   # wl_display.get_registry

    @property
    def active(self):
        return self.context is not None

    def _new_id(self):
        i = self.next_id
        self.next_id += 1
        return i

    def _send(self, obj, opcode, payload=b"", fds=()):
        size = 8 + len(payload)
        data = struct.pack("<II", obj, (size << 16) | opcode) + payload
        try:
            if fds:      # file descriptors travel as ancillary data (wl_shm.create_pool)
                self.sock.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack(f"{len(fds)}i", *fds))])
            else:
                self.sock.sendall(data)
        except OSError as e:
            self.failed.emit(str(e))

    # ---- for other users of this connection (the lock-screen panel) ----
    def new_id(self):
        return self._new_id()

    def send(self, obj, opcode, payload=b"", fds=()):
        self._send(obj, opcode, payload, fds)

    def bind(self, interface, max_version=1):
        """Bind a global the compositor advertises; returns the new object id, or None if it isn't there."""
        if interface not in self.globals:
            return None
        name, version = self.globals[interface]
        new = self._new_id()
        self._send(self.registry, 0, struct.pack("<I", name) + _string(interface)
                   + struct.pack("<II", min(version, max_version), new))
        return new

    def commit(self, text):
        """Type text into the focused field (any Unicode, no clipboard). False if no field is active."""
        if self.context is None:
            return False
        self._send(self.context, 1, struct.pack("<I", self.serial) + _string(text))   # commit_string
        return True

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

    def _event(self, obj, opcode, body):
        if obj in self.handlers:
            self.handlers[obj](opcode, body)
        elif obj == DISPLAY_ID and opcode == 0:      # wl_display.error
            _, code = struct.unpack_from("<II", body)
            msg, _ = _read_string(body, 8)
            self.failed.emit(f"Wayland error {code}: {msg}")
        elif obj == self.registry and opcode == 0:  # wl_registry.global
            (name,) = struct.unpack_from("<I", body)
            interface, off = _read_string(body, 4)
            (version,) = struct.unpack_from("<I", body, off)
            self.globals.setdefault(interface, (name, version))
            if interface == "zwp_input_method_v1" and self.im is None:
                self.im = self._new_id()
                self._send(self.registry, 0, struct.pack("<I", name) + _string(interface)
                           + struct.pack("<II", 1, self.im))   # wl_registry.bind
        elif obj == self.im and opcode == 0:        # activate(new context)
            (self.context,) = struct.unpack_from("<I", body)
            self.serial = 0
            self.activated.emit()
        elif obj == self.im and opcode == 1:        # deactivate(context)
            (ctx,) = struct.unpack_from("<I", body)
            if ctx == self.context:
                self.context = None
            self._send(ctx, 0)                      # context.destroy
            self.deactivated.emit()
        elif obj == self.context and opcode == 0:   # surrounding_text(text, cursor, anchor)
            text, off = _read_string(body, 0)
            cursor, _ = struct.unpack_from("<II", body, off)
            raw = text.encode()[:cursor]               # cursor is a byte offset
            self.surroundingText.emit(raw.decode(errors="ignore"))
        elif obj == self.context and opcode == 2:   # content_type(hint, purpose)
            hint, purpose = struct.unpack_from("<II", body)
            self.contentType.emit(hint, purpose)
            self.contentPurpose.emit(purpose)
        elif obj == self.context and opcode == 4:   # commit_state(serial)
            (self.serial,) = struct.unpack_from("<I", body)


def take_socket_fd():
    """Claim KWin's WAYLAND_SOCKET before Qt sees it (Qt then connects normally via WAYLAND_DISPLAY)."""
    value = os.environ.pop("WAYLAND_SOCKET", None)
    if value is None:
        return None
    try:
        fd = int(value)
        os.set_inheritable(fd, False)
        return fd
    except (ValueError, OSError):
        return None
