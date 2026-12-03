"""Reads game controllers from /dev/input (evdev) for the Gamepad layout. Read-only: games still get input."""
import fcntl
import glob
import os
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal

EV_KEY, EV_ABS = 1, 3
BTN_SOUTH = 0x130
BUTTONS = {0x130: "A", 0x131: "B", 0x133: "Y", 0x134: "X", 0x136: "LB", 0x137: "RB",
           0x138: "LT", 0x139: "RT", 0x13A: "SELECT", 0x13B: "START", 0x13D: "LS", 0x13E: "RS"}
DPAD_BUTTONS = {0x220: "up", 0x221: "down", 0x222: "left", 0x223: "right"}
ABS_X, ABS_Y, ABS_Z, ABS_RZ, ABS_HAT0X, ABS_HAT0Y = 0x00, 0x01, 0x02, 0x05, 0x10, 0x11
EVENT = struct.Struct("<qqHHi")


def _has_key(event_path, code):
    """True if the device's key capability bitmap (sysfs, most significant word first) has `code`."""
    name = os.path.basename(event_path)
    try:
        with open(f"/sys/class/input/{name}/device/capabilities/key") as f:
            words = f.read().split()
    except OSError:
        return False
    bits = 64 if struct.calcsize("l") == 8 else 32
    idx = code // bits
    if idx >= len(words):
        return False
    return bool(int(words[-1 - idx], 16) >> (code % bits) & 1)


def _absinfo(fd, axis):
    """(min, max) for an axis via EVIOCGABS."""
    buf = bytearray(24)
    try:
        fcntl.ioctl(fd, 0x80184540 + axis, buf)
    except OSError:
        return -32768, 32767
    _, lo, hi, _, _, _ = struct.unpack("<6i", buf)
    return lo, hi if hi > lo else lo + 1


class Pad:
    def __init__(self, path, owner):
        self.path = path
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.ranges = {a: _absinfo(self.fd, a) for a in (ABS_X, ABS_Y, ABS_Z, ABS_RZ)}
        self.stick = [0.0, 0.0]
        self.triggers = {ABS_Z: False, ABS_RZ: False}
        self.notifier = QSocketNotifier(self.fd, QSocketNotifier.Type.Read)
        self.notifier.activated.connect(lambda _: owner._read(self))

    def norm(self, axis, value):
        lo, hi = self.ranges[axis]
        return (value - lo) / (hi - lo) * 2 - 1

    def close(self):
        self.notifier.setEnabled(False)
        os.close(self.fd)


class Gamepads(QObject):
    button = pyqtSignal(str)
    move = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.pads = {}
        self.scan_timer = QTimer(self, interval=3000, timeout=self.scan)
        self.repeat = QTimer(self, interval=170, timeout=self._repeat_move)
        self.held_dir = ""

    def set_enabled(self, on):
        if on:
            self.scan()
            self.scan_timer.start()
        else:
            self.scan_timer.stop()
            self.repeat.stop()
            self.held_dir = ""
            for pad in self.pads.values():
                pad.close()
            self.pads.clear()

    def scan(self):
        for path in glob.glob("/dev/input/event*"):
            if path in self.pads or not os.access(path, os.R_OK) or not _has_key(path, BTN_SOUTH):
                continue
            try:
                self.pads[path] = Pad(path, self)
            except OSError:
                pass

    def _read(self, pad):
        try:
            data = os.read(pad.fd, EVENT.size * 64)
        except BlockingIOError:
            return
        except OSError:  # unplugged
            pad.close()
            self.pads.pop(pad.path, None)
            return
        for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _, _, etype, code, value = EVENT.unpack_from(data, off)
            if etype == EV_KEY and value == 1:
                if code in BUTTONS:
                    self.button.emit(BUTTONS[code])
                elif code in DPAD_BUTTONS:
                    self.move.emit(DPAD_BUTTONS[code])
            elif etype == EV_ABS:
                self._abs(pad, code, value)

    def _abs(self, pad, code, value):
        if code == ABS_HAT0X and value:
            self.move.emit("left" if value < 0 else "right")
        elif code == ABS_HAT0Y and value:
            self.move.emit("up" if value < 0 else "down")
        elif code in (ABS_Z, ABS_RZ):    # analog triggers: fire once when pressed past halfway
            pressed = pad.norm(code, value) > 0
            if pressed and not pad.triggers[code]:
                self.button.emit("LT" if code == ABS_Z else "RT")
            pad.triggers[code] = pressed
        elif code in (ABS_X, ABS_Y):
            pad.stick[0 if code == ABS_X else 1] = pad.norm(code, value)
            x, y = pad.stick
            direction = ""
            if max(abs(x), abs(y)) > 0.6:
                direction = ("left" if x < 0 else "right") if abs(x) > abs(y) else ("up" if y < 0 else "down")
            if direction != self.held_dir:
                self.held_dir = direction
                if direction:
                    self.move.emit(direction)
                    self.repeat.start(380)   # first repeat waits a little longer
                else:
                    self.repeat.stop()

    def _repeat_move(self):
        if self.held_dir:
            self.move.emit(self.held_dir)
            self.repeat.setInterval(170)
