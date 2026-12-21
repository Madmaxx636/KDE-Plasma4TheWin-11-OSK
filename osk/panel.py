"""Shows the keyboard on the lock screen.

While the screen is locked KWin paints only the lock screen itself and input-method windows. Our normal
window is a layer-shell surface, which KWin hides, and Qt has no way to create the input-panel surface
role that input methods use. So while locked we mirror the keyboard instead: the Qt window keeps running
(hidden by KWin), its picture is copied into a surface with the input-panel role, and taps on that
surface are passed back to the Qt window as mouse events.

Everything here goes over the private Wayland connection KWin gives its input method, which is the only
one allowed to create input-panel surfaces. It is only used while the screen is locked.
"""
import mmap
import os
import struct

import sys

from PyQt6.QtCore import QEvent, QPointF, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QImage, QMouseEvent
from PyQt6.QtQuick import QQuickWindow  # noqa: F401  (gives the window its grabWindow())

# wl_shm formats
ARGB8888 = 0
# wl_seat capabilities
CAP_POINTER, CAP_TOUCH = 1, 4


DEBUG = bool(os.environ.get("OSK_DEBUG"))


def log(*args):
    if DEBUG:
        print("panel:", *args, file=sys.stderr, flush=True)


def fixed(value):
    return struct.unpack_from("<i", value)[0] / 256.0


class InputPanel:
    def __init__(self, im, window):
        self.im = im                  # the v1 InputMethod: its connection and registry
        self.window = window          # the Qt Quick window to mirror
        self.ready = False
        self.shown = False
        self.size = (0, 0)
        self.surface = self.pool = self.shm = self.seat = None
        self.buffers = []             # [(object id, offset, busy)]
        self.last = None
        self.pointer = self.touch = None
        self.px = self.py = self.tx = self.ty = 0.0
        self.buttons = Qt.MouseButton.NoButton
        self.touch_id = None
        self.timer = QTimer(singleShot=False, interval=40, timeout=self._frame)

    # ---- setup ----
    def _init(self):
        im = self.im
        compositor = im.bind("wl_compositor", 4)
        self.shm = im.bind("wl_shm", 1)
        self.seat = im.bind("wl_seat", 5)
        output = im.bind("wl_output", 1)
        panel = im.bind("zwp_input_panel_v1", 1)
        log("globals", {"compositor": compositor, "shm": self.shm, "seat": self.seat, "output": output, "panel": panel})
        if None in (compositor, self.shm, panel, output):
            return False
        self.surface = im.new_id()
        im.send(compositor, 0, struct.pack("<I", self.surface))                    # create_surface
        role = im.new_id()
        im.send(panel, 0, struct.pack("<II", role, self.surface))                  # get_input_panel_surface
        if os.environ.get("OSK_PANEL_MODE", "overlay") == "overlay":     # KWin shows overlay panels without extra approval
            im.send(role, 1)                                                       # set_overlay_panel
        else:
            im.send(role, 0, struct.pack("<II", output, 0))                        # set_toplevel(center_bottom)
        if self.seat is not None:
            im.handlers[self.seat] = self._seat_event
        self.ready = True
        return True

    def _make_buffers(self, w, h):
        """Two shared-memory buffers of w×h, so a frame can be drawn while the last is still on screen."""
        im = self.im
        stride = w * 4
        size = stride * h * 2
        fd = os.memfd_create("osk-panel")
        os.ftruncate(fd, size)
        self.map = mmap.mmap(fd, size)
        self.pool = im.new_id()
        im.send(self.shm, 0, struct.pack("<II", self.pool, size), fds=(fd,))         # create_pool; the fd rides along
        os.close(fd)
        self.buffers = []
        for i in range(2):
            buf = im.new_id()
            im.send(self.pool, 0, struct.pack("<IiiiiI", buf, i * stride * h, w, h, stride, ARGB8888))
            self.buffers.append([buf, i * stride * h, False])
            im.handlers[buf] = lambda opcode, body, i=i: self._released(i, opcode)
        self.size = (w, h)

    def _released(self, index, opcode):
        if opcode == 0:
            self.buffers[index][2] = False

    # ---- showing ----
    def prepare(self):
        """Create the panel role ahead of time, so KWin can allow and show it when asked."""
        return self.ready or self._init()

    def show(self):
        if self.shown or not (self.ready or self._init()):
            return self.shown
        log("show, window", self.window.width(), "x", self.window.height(), "visible", self.window.isVisible())
        self.shown = True
        self.last = None
        self.timer.start()
        self._frame()
        return True

    def hide(self):
        if not self.shown:
            return
        log("hide")
        self.shown = False
        self.timer.stop()
        self.im.send(self.surface, 1, struct.pack("<Iii", 0, 0, 0))               # attach(null)
        self.im.send(self.surface, 6)                                              # commit: unmaps it

    def _frame(self):
        w, h = int(self.window.width()), int(self.window.height())
        if w <= 0 or h <= 0:
            return
        if (w, h) != self.size:
            self._make_buffers(w, h)
            self.last = None
        free = next((b for b in self.buffers if not b[2]), None)
        if free is None:
            return
        img = self.window.grabWindow()
        if img.isNull():
            log("grab returned nothing")
            return
        if self.last is None:
            log("first frame", img.width(), "x", img.height())
        if img.size().width() != w or img.size().height() != h:                    # fractional scaling
            img = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        if self.last is not None and img == self.last:
            return
        self.last = img
        buf, offset, _ = free
        self.map[offset:offset + w * h * 4] = bytes(img.constBits().asstring(w * h * 4))
        free[2] = True
        self.im.send(self.surface, 1, struct.pack("<Iii", buf, 0, 0))             # attach
        self.im.send(self.surface, 9, struct.pack("<iiii", 0, 0, w, h))           # damage_buffer
        self.im.send(self.surface, 6)                                              # commit

    def debug_tap(self, x, y):
        """Test hook (OSK_TEST_TAP): tap the screen at x, y using KWin's fake-input interface, which only
        the input method's own connection may use. Lets tests/lockscreen press a key on the panel."""
        fid = self.im.bind("org_kde_kwin_fake_input", 4)
        if fid is None:
            log("fake input not offered")
            return
        pack = struct.pack
        def s(text):
            data = text.encode() + b"\0"
            return pack("<I", len(data)) + data + b"\0" * ((4 - len(data) % 4) % 4)
        self.im.send(fid, 0, s("osk-test") + s("lock screen test"))                          # authenticate
        QTimer.singleShot(300, lambda: self.im.send(fid, 9, pack("<ii", int(x * 256), int(y * 256))))   # motion_absolute
        QTimer.singleShot(600, lambda: self.im.send(fid, 2, pack("<II", 0x110, 1)))          # press
        QTimer.singleShot(700, lambda: self.im.send(fid, 2, pack("<II", 0x110, 0)))          # release

    # ---- taps on the panel, passed to the Qt window as mouse events ----
    def _seat_event(self, opcode, body):
        if opcode == 0:                                                            # capabilities
            (caps,) = struct.unpack_from("<I", body)
            if caps & CAP_POINTER and self.pointer is None:
                self.pointer = self.im.new_id()
                self.im.send(self.seat, 0, struct.pack("<I", self.pointer))
                self.im.handlers[self.pointer] = self._pointer_event
            if caps & CAP_TOUCH and self.touch is None:
                self.touch = self.im.new_id()
                self.im.send(self.seat, 2, struct.pack("<I", self.touch))
                self.im.handlers[self.touch] = self._touch_event

    def _pointer_event(self, opcode, body):
        if opcode in (0, 2):                                                       # enter / motion
            off = 8 if opcode == 0 else 4
            self.px, self.py = fixed(body[off:off + 4]), fixed(body[off + 4:off + 8])
            if opcode == 2:
                self._mouse(QEvent.Type.MouseMove, self.px, self.py, Qt.MouseButton.NoButton, self.buttons)
        elif opcode == 3:                                                          # button
            _, _, button, state = struct.unpack_from("<IIII", body)
            if button != 0x110:                                                    # BTN_LEFT
                return
            self.buttons = Qt.MouseButton.LeftButton if state else Qt.MouseButton.NoButton
            kind = QEvent.Type.MouseButtonPress if state else QEvent.Type.MouseButtonRelease
            self._mouse(kind, self.px, self.py, Qt.MouseButton.LeftButton)

    def _touch_event(self, opcode, body):
        if opcode == 0:                                                            # down
            _, _, _, tid, x, y = struct.unpack_from("<IIIIii", body)
            if self.touch_id is None:                                              # first finger only
                self.touch_id, self.tx, self.ty = tid, x / 256.0, y / 256.0
                self._mouse(QEvent.Type.MouseButtonPress, self.tx, self.ty, Qt.MouseButton.LeftButton)
        elif opcode == 2:                                                          # motion
            _, tid, x, y = struct.unpack_from("<IIii", body)
            if tid == self.touch_id:
                self.tx, self.ty = x / 256.0, y / 256.0
                self._mouse(QEvent.Type.MouseMove, self.tx, self.ty, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
        elif opcode == 1:                                                          # up
            _, _, tid = struct.unpack_from("<III", body)
            if tid == self.touch_id:
                self._mouse(QEvent.Type.MouseButtonRelease, self.tx, self.ty, Qt.MouseButton.LeftButton)
                self.touch_id = None
        elif opcode == 4:                                                          # cancel
            if self.touch_id is not None:
                self._mouse(QEvent.Type.MouseButtonRelease, self.tx, self.ty, Qt.MouseButton.LeftButton)
                self.touch_id = None

    def _mouse(self, kind, x, y, button, buttons=None):
        pos = QPointF(x, y)
        if buttons is None:
            buttons = Qt.MouseButton.LeftButton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
        QGuiApplication.sendEvent(self.window, QMouseEvent(kind, pos, pos, button, buttons, Qt.KeyboardModifier.NoModifier))
