"""Minimal virtual keyboard on /dev/uinput, no third-party dependencies."""
import fcntl
import os
import struct
import time

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
EV_SYN, EV_KEY = 0, 1
BUS_VIRTUAL = 0x06

KEYS = {
    "ESC": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11,
    "MINUS": 12, "EQUAL": 13, "BACKSPACE": 14, "TAB": 15,
    "Q": 16, "W": 17, "E": 18, "R": 19, "T": 20, "Y": 21, "U": 22, "I": 23, "O": 24, "P": 25,
    "LEFTBRACE": 26, "RIGHTBRACE": 27, "ENTER": 28, "LEFTCTRL": 29,
    "A": 30, "S": 31, "D": 32, "F": 33, "G": 34, "H": 35, "J": 36, "K": 37, "L": 38,
    "SEMICOLON": 39, "APOSTROPHE": 40, "GRAVE": 41, "LEFTSHIFT": 42, "BACKSLASH": 43,
    "Z": 44, "X": 45, "C": 46, "V": 47, "B": 48, "N": 49, "M": 50,
    "COMMA": 51, "DOT": 52, "SLASH": 53, "RIGHTSHIFT": 54, "LEFTALT": 56, "SPACE": 57,
    "CAPSLOCK": 58, "F1": 59, "F2": 60, "F3": 61, "F4": 62, "F5": 63, "F6": 64, "F7": 65,
    "F8": 66, "F9": 67, "F10": 68, "F11": 87, "F12": 88, "RIGHTCTRL": 97, "RIGHTALT": 100,
    "HOME": 102, "UP": 103, "PAGEUP": 104, "LEFT": 105, "RIGHT": 106, "END": 107,
    "DOWN": 108, "PAGEDOWN": 109, "INSERT": 110, "DELETE": 111, "LEFTMETA": 125,
}

MODS = {1: "LEFTSHIFT", 2: "LEFTCTRL", 4: "LEFTALT", 8: "LEFTMETA"}

# US layout: character -> (key, needs shift)
CHARS = {" ": ("SPACE", False), "\n": ("ENTER", False), "\t": ("TAB", False)}
for c in "abcdefghijklmnopqrstuvwxyz":
    CHARS[c] = (c.upper(), False)
    CHARS[c.upper()] = (c.upper(), True)
for c in "1234567890":
    CHARS[c] = (c, False)
for c, k in zip("!@#$%^&*()", "1234567890"):
    CHARS[c] = (k, True)
for plain, shifted, key in [("-", "_", "MINUS"), ("=", "+", "EQUAL"), ("[", "{", "LEFTBRACE"),
                            ("]", "}", "RIGHTBRACE"), ("\\", "|", "BACKSLASH"),
                            (";", ":", "SEMICOLON"), ("'", '"', "APOSTROPHE"),
                            ("`", "~", "GRAVE"), (",", "<", "COMMA"), (".", ">", "DOT"),
                            ("/", "?", "SLASH")]:
    CHARS[plain] = (key, False)
    CHARS[shifted] = (key, True)


class VirtualKeyboard:
    def __init__(self, name=b"KDE-Plasma4TheWin-11-OSK virtual keyboard"):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_SYN)
        for code in range(1, 249):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
        setup = struct.pack("<HHHH80sI", BUS_VIRTUAL, 0x1209, 0x0511, 1, name, 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(0.15)  # let the compositor pick up the new device

    def _emit(self, etype, code, value):
        now = time.time()
        sec = int(now)
        os.write(self.fd, struct.pack("<qqHHi", sec, int((now - sec) * 1e6), etype, code, value))

    def key(self, name, down):
        self._emit(EV_KEY, KEYS[name], 1 if down else 0)
        self._emit(EV_SYN, 0, 0)

    def mods(self, mask, down):
        for bit, name in MODS.items():
            if mask & bit:
                self.key(name, down)

    def tap(self, name, mask=0):
        self.mods(mask, True)
        self.key(name, True)
        self.key(name, False)
        self.mods(mask, False)

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)
