"""KDE-Plasma4TheWin-11-OSK: a Windows 11-style on-screen keyboard for KDE Plasma."""
import ctypes
import json
import re
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time

from PyQt6 import sip
from PyQt6.QtCore import (QMetaObject, QObject, QSettings, QTimer, QUrl, pyqtClassInfo, pyqtProperty,
                          pyqtSignal, pyqtSlot)
from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PyQt6.QtCore import QLocale
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine

from . import appinfo, data, dictionaries, graphics, sounds, system, updater
from .gamepad import Gamepads
from .inputmethod import InputMethod, take_socket_fd
from .inputmethod_v2 import InputMethodV2
from .panel import InputPanel
from .textassist import Assistant
from .ocr import Recognizer
from .uinput import CHARS, VirtualKeyboard

SERVICE = appinfo.APP_ID
HERE = os.path.dirname(os.path.abspath(__file__))
RECENTS_FILE = os.path.join(appinfo.CONFIG_DIR, "recents.json")
AUTOSTART_FILE = os.path.expanduser(f"~/.config/autostart/{appinfo.PKG}.desktop")
LOG = appinfo.PKG + ":"


def locale_name():
    import locale
    return (locale.getlocale()[0] or os.environ.get("LANG", "en_US")).split(".")[0] or "en_US"


def launcher_command():
    """How to start this copy of the keyboard: the launcher on PATH (system or ~/.local install),
    else the script next to this checkout, else python directly."""
    for path in (shutil.which(appinfo.PKG), os.path.expanduser(f"~/.local/bin/{appinfo.PKG}"),
                 os.path.join(os.path.dirname(HERE), appinfo.PKG)):
        if path and os.access(path, os.X_OK):
            return path
    return f"sh -c 'cd {shlex.quote(os.path.dirname(HERE))} && exec python3 -m osk.main'"


def notify(title, body):
    """Desktop notification (used when the keyboard can't start, since it has no window yet)."""
    try:
        subprocess.run(["notify-send", f"--app-name={appinfo.NAME}", "--icon=input-keyboard-virtual",
                        title, body], timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


class LayerShell:
    """Calls LayerShellQt through ctypes so the window docks like a panel and never takes focus."""
    BOTTOM, LEFT, RIGHT = 2, 4, 8

    class Margins(ctypes.Structure):
        _fields_ = [("left", ctypes.c_int), ("top", ctypes.c_int),
                    ("right", ctypes.c_int), ("bottom", ctypes.c_int)]

    def __init__(self, window):
        self.lib = ctypes.CDLL("libLayerShellQtInterface.so.6")
        get = self._fn("_ZN12LayerShellQt6Window3getEP7QWindow", [ctypes.c_void_p])
        get.restype = ctypes.c_void_p
        self.ptr = get(sip.unwrapinstance(window))
        self._call("_ZN12LayerShellQt6Window8setLayerENS0_5LayerE", ctypes.c_int,
                   2)  # layer-shell "top"
        self._call("_ZN12LayerShellQt6Window24setKeyboardInteractivityENS0_21KeyboardInteractivityE",
                   ctypes.c_int, 0)  # never take keyboard focus
        self._call("_ZN12LayerShellQt6Window17setActivateOnShowEb", ctypes.c_bool, False)

    def _fn(self, sym, argtypes):
        f = getattr(self.lib, sym)
        f.argtypes = argtypes
        return f

    def _call(self, sym, argtype, value):
        try:
            self._fn(sym, [ctypes.c_void_p, argtype])(self.ptr, value)
        except AttributeError:
            pass  # older LayerShellQt without this setter

    def apply(self, docked, height, x, y):
        if docked:
            anchors, zone, m = self.BOTTOM | self.LEFT | self.RIGHT, height, self.Margins(0, 0, 0, 0)
        else:
            anchors, zone, m = self.BOTTOM | self.LEFT, 0, self.Margins(x, 0, 0, y)
        self._call("_ZN12LayerShellQt6Window10setAnchorsE6QFlagsINS0_6AnchorEE", ctypes.c_int, anchors)
        self._call("_ZN12LayerShellQt6Window16setExclusiveZoneEi", ctypes.c_int, zone)
        self._call("_ZN12LayerShellQt6Window10setMarginsERK8QMargins",
                   ctypes.POINTER(self.Margins), ctypes.byref(m))


class Backend(QObject):
    recentsChanged = pyqtSignal()
    autostartChanged = pyqtSignal()
    panelIconChanged = pyqtSignal()
    showModeChanged = pyqtSignal()
    imActivated = pyqtSignal()
    imDeactivated = pyqtSignal()
    imPurpose = pyqtSignal(int)
    suggestionsChanged = pyqtSignal()
    autoShift = pyqtSignal()          # start of a sentence: QML latches Shift
    autoShiftCancel = pyqtSignal()    # ...unless the field turns out to be a password field
    dictionaryChanged = pyqtSignal()
    updateStatusChanged = pyqtSignal()
    _backgroundDone = pyqtSignal(str, str)    # (what, result): emitted from worker threads, handled on the main thread
    gamepadButton = pyqtSignal(str)
    gamepadMove = pyqtSignal(str)

    def __init__(self, kbd):
        super().__init__()
        self.kbd = kbd
        self.window = None
        self.shell = None
        self.settings = QSettings(appinfo.PKG, appinfo.PKG)
        self._us_checked, self._us = 0.0, True
        self._emoji, self._emoji_index = data.load_emoji()
        self._symbols = data.load_symbols()
        try:
            with open(RECENTS_FILE) as f:
                self._recents = {**data.DEFAULT_RECENTS, **json.load(f)}
        except (OSError, ValueError):
            self._recents = dict(data.DEFAULT_RECENTS)
        self.gamepads = Gamepads()
        self.gamepads.button.connect(self.gamepadButton)
        self.gamepads.move.connect(self.gamepadMove)
        self.recognizer = None   # created on first use; loading Tesseract takes a moment
        self.im = None           # Plasma input-method connection, when KWin started us
        self.settings_open = False
        # typing assistance state
        self.assist = Assistant(self.wanted_language())
        self.word = ""               # the word being typed, as far as we know
        self.private = False         # a password-type field is focused
        self.panel = None            # lock-screen mirror (Plasma only)
        self._dictionary_status = ""
        self._pending_assistant = None
        self._update_status = ""
        self.locked = False
        self.field_focused = False
        self._suggestions = []
        self.undo = None             # (typed, corrected) right after an autocorrect, for Backspace
        self.after_end = False       # last character ended a sentence (. ! ?)
        self.space_after_word = False
        self.last_space = 0.0
        self.last_input = 0.0
        self.swallowed = set()       # keys whose press we handled ourselves
        self.press_time = {}

    @property
    def us_layout(self):
        """Whether the active keyboard layout is US; re-read every few seconds so switching layouts works."""
        now = time.monotonic()
        if now - self._us_checked > 5:
            self._us, self._us_checked = system.keyboard_layout_is_us(), now
        return self._us

    def attach_im(self, im):
        self.im = im
        im.activated.connect(self.imActivated)
        im.deactivated.connect(self.imDeactivated)
        im.contentPurpose.connect(self.imPurpose)
        im.contentType.connect(self._content_type)
        im.deactivated.connect(lambda: self._set_private(False))
        im.activated.connect(lambda: self._reset_word())
        im.deactivated.connect(lambda: self._reset_word())
        im.surroundingText.connect(self._surrounding)
        if isinstance(im, InputMethod) and self.window is not None and not os.environ.get("OSK_NO_LOCKSCREEN"):
            self.panel = InputPanel(im, self.window)
            im.activated.connect(lambda: self._field_focus(True))
            im.deactivated.connect(lambda: self._field_focus(False))
            self._watch_lock()
        im.failed.connect(lambda msg: print(LOG, "input method:", msg, file=sys.stderr))
        im.failed.connect(lambda _: self._reset_word())
        self.showModeChanged.emit()

    # ---- lock screen: KWin hides our window there, so show a mirror of it as an input panel ----
    def _watch_lock(self):
        bus = QDBusConnection.sessionBus()
        bus.connect("", "", "org.freedesktop.ScreenSaver", "ActiveChanged", self.lockChanged)
        reply = QDBusInterface("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver").call("GetActive")
        if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
            self.locked = bool(reply.arguments()[0])

    @pyqtSlot(bool)
    def lockChanged(self, locked):
        self.locked = locked
        self._sync_panel()

    def _panel_wanted(self):
        """The same rule as on the desktop: always, or only after touch or pen input."""
        mode = self.showMode
        return mode == "always" or (mode == "touch" and system.kwin_would_show())

    def _field_focus(self, focused):
        self.field_focused = focused
        self._sync_panel()

    def _sync_panel(self):
        if os.environ.get("OSK_DEBUG"):
            print("sync panel: locked", self.locked, "field", self.field_focused, "panel", self.panel is not None, file=sys.stderr, flush=True)
        if self.panel is None:
            return
        if self.locked and self.field_focused and self._panel_wanted():
            if not self.window.isVisible():          # the mirror needs the window to be rendering
                self.window.setProperty("autoShown", True)
                self.window.show()
            self.panel.prepare()                       # KWin must already know the panel when it is asked to show it
            system.kwin_force_activate()               # KWin only shows the panel after touch input or this
            QTimer.singleShot(150, lambda: self.locked and self.field_focused and self.panel.show())
            if os.environ.get("OSK_TEST_TAP"):
                x, y = (float(v) for v in os.environ["OSK_TEST_TAP"].split(","))
                QTimer.singleShot(2500, lambda: self.panel.debug_tap(x, y))
        else:
            self.panel.hide()

    # ---- opening on text fields (KWin virtual keyboard) ----
    @pyqtProperty(bool, notify=showModeChanged)
    def imConnected(self):
        return self.im is not None

    @pyqtProperty(str, notify=showModeChanged)
    def showMode(self):
        """never | touch | always: when to open on text fields."""
        if not self.isPlasma:      # wlroots desktops: opt-in, and "touch" can't be told apart from "always"
            mode = self.settings.value("showMode", "never")
            return "always" if mode in ("touch", "always") else "never"
        if self.im is None and not system.is_our_input_method():
            return "never"
        mode = self.settings.value("showMode", "touch")
        return mode if mode in ("touch", "always") else "touch"

    @pyqtProperty(bool, constant=True)
    def isPlasma(self):
        return system.is_plasma()

    def connect_compositor_im(self):
        """On wlroots desktops, connect to the compositor's input-method protocol ourselves."""
        if self.im is not None or QGuiApplication.platformName() != "wayland":
            return
        try:
            im = InputMethodV2()
        except OSError as e:
            print(LOG, "input method:", e, file=sys.stderr)
            return
        self.attach_im(im)
        # a compositor with no input-method support, or another input method already running
        im.failed.connect(lambda _msg, im=im: self.im is im and self.disconnect_compositor_im())

    def disconnect_compositor_im(self):
        if isinstance(self.im, InputMethodV2):
            self.im.close()
            self.im = None
            self.showModeChanged.emit()

    @pyqtSlot(str)
    def setShowMode(self, mode):
        if not self.isPlasma:
            self.settings.setValue("showMode", "always" if mode in ("touch", "always") else "never")
            if mode == "never":
                self.disconnect_compositor_im()
            else:
                self.connect_compositor_im()
            self.showModeChanged.emit()
            return
        if mode in ("touch", "always"):
            self.settings.setValue("showMode", mode)
            if not system.is_our_input_method():
                # KWin starts a new copy as its input method; that copy takes over from this one.
                system.set_kwin_input_method(launcher_command())
        elif system.is_our_input_method():
            if self.im is not None:
                # KWin will stop this process; start a plain copy that takes over first.
                flags = ["--takeover"] + (["--settings"] if self.settings_open else ["--hidden"])
                subprocess.Popen(shlex.split(launcher_command()) + flags, start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            system.set_kwin_input_method(None)
        self.showModeChanged.emit()

    @pyqtSlot(result=bool)
    def kwinWouldShow(self):
        return system.kwin_would_show()

    @pyqtSlot(bool)
    def setSettingsOpen(self, is_open):
        self.settings_open = is_open

    # ---- desktop integration ----
    @pyqtProperty("QVariantMap", constant=True)
    def distro(self):
        if not hasattr(self, "_distro"):
            name, logo = system.distro_logo()
            self._distro = {"name": name, "logo": logo}
        return self._distro

    @pyqtProperty(bool, notify=panelIconChanged)
    def panelIcon(self):
        if not hasattr(self, "_panel_icon"):
            self._panel_icon = system.panel_icon_present()
        return self._panel_icon

    @pyqtSlot(bool)
    def setPanelIcon(self, on):
        self._panel_icon = system.set_panel_icon(on, launcher_command())
        self.panelIconChanged.emit()

    @pyqtSlot()
    def openKeyboardSystemSettings(self):
        system.open_keyboard_kcm()

    # ---- key sounds ----
    @pyqtProperty("QVariantList", constant=True)
    def soundPacks(self):
        return [{"id": pid, "name": name} for pid, name in sounds.PACKS]

    @pyqtProperty(str, constant=True)
    def customSoundDir(self):
        return sounds.CUSTOM_DIR

    @pyqtSlot(str, result="QVariantMap")
    def soundFiles(self, pack):
        """{kind: [file URLs]} for a pack; generated on first use."""
        try:
            files = sounds.pack_files(pack)
        except (OSError, ValueError):
            return {}
        return {kind: [QUrl.fromLocalFile(f).toString() for f in paths] for kind, paths in files.items()}

    # ---- gamepad, handwriting, autostart ----
    @pyqtSlot(bool)
    def setGamepadEnabled(self, on):
        self.gamepads.set_enabled(on)

    @pyqtSlot(str, float, float, result=str)
    def recognize(self, strokes_json, width, height):
        if self.recognizer is None:
            self.recognizer = Recognizer()
        if not self.recognizer.available:
            return ""
        try:
            strokes = [s for s in json.loads(strokes_json) if s]
        except ValueError:
            return ""
        return self.recognizer.read(strokes)

    @pyqtProperty(bool, notify=autostartChanged)
    def autostart(self):
        return os.path.exists(AUTOSTART_FILE)

    @pyqtSlot(bool)
    def setAutostart(self, on):
        if on:
            os.makedirs(os.path.dirname(AUTOSTART_FILE), exist_ok=True)
            with open(AUTOSTART_FILE, "w") as f:
                f.write(f"[Desktop Entry]\nType=Application\nName={appinfo.NAME}\n"
                        f"Exec={launcher_command()} --hidden\nIcon=input-keyboard-virtual\n"
                        "X-KDE-autostart-phase=2\n")
        elif os.path.exists(AUTOSTART_FILE):
            os.remove(AUTOSTART_FILE)
        self.autostartChanged.emit()

    # ---- data for the expressive panel ----
    @pyqtProperty("QVariantList", constant=True)
    def emojiCategories(self):
        return self._emoji

    @pyqtProperty("QVariantList", constant=True)
    def symbolCategories(self):
        return self._symbols

    @pyqtProperty("QVariantList", constant=True)
    def kaomojiCategories(self):
        return data.KAOMOJI

    @pyqtProperty("QVariantMap", notify=recentsChanged)
    def recents(self):
        return self._recents

    @pyqtSlot(str, result="QStringList")
    def searchEmoji(self, query):
        words = query.lower().split()
        if not words:
            return []
        hits = [(c, text) for c, text in self._emoji_index if all(w in text for w in words)]
        # Whole-word and word-start matches first, so "cat" finds 🐈 before "intoxicated" 🥴.
        def rank(hit):
            tokens = hit[1].split()
            return (0 if all(w in tokens for w in words) else
                    1 if all(any(t.startswith(w) for t in tokens) for w in words) else 2)
        return [c for c, _ in sorted(hits, key=rank)][:200]

    @staticmethod
    def _klipper():
        # made per call: Plasma's shell may start after us (e.g. when KWin launches us at login)
        return QDBusInterface("org.kde.plasmashell", "/klipper", "org.kde.klipper.klipper")

    @pyqtSlot(result="QStringList")
    def clipboardHistory(self):
        reply = self._klipper().call("getClipboardHistoryMenu")
        if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
            return [s for s in reply.arguments()[0] if s.strip()][:30]
        text = QGuiApplication.clipboard().text()
        return [text] if text else []

    @pyqtSlot(str, str)
    def addRecent(self, kind, value):
        items = [v for v in self._recents.get(kind, []) if v != value]
        self._recents[kind] = [value] + items[:23]
        self.recentsChanged.emit()
        try:
            os.makedirs(os.path.dirname(RECENTS_FILE), exist_ok=True)
            with open(RECENTS_FILE, "w") as f:
                json.dump(self._recents, f, ensure_ascii=False)
        except OSError as e:
            print(LOG, "could not save recents:", e, file=sys.stderr)

    # ---- settings ----
    @pyqtSlot(str, "QVariant", result="QVariant")
    def setting(self, key, default):
        value = self.settings.value(key, default)
        if isinstance(default, bool):
            return value in (True, "true")
        if isinstance(default, (int, float)):   # QML numbers may arrive as int (1.0 -> 1)
            try:
                return float(value)
            except (TypeError, ValueError):
                return default
        return value

    @pyqtSlot(str, "QVariant")
    def setSetting(self, key, value):
        self.settings.setValue(key, value)

    @pyqtSlot(bool, int, int, int)
    def placeWindow(self, docked, height, x, y):
        if self.shell:
            self.shell.apply(docked, height, x, y)
        elif self.window is not None:   # X11 or other non-layer-shell sessions: position it ourselves
            screen = self.window.screen().geometry()
            if docked:
                self.window.setPosition(screen.x(), screen.y() + screen.height() - height)
            else:
                self.window.setPosition(screen.x() + x, screen.y() + screen.height() - height - y)

    # ---- typing ----
    # ---- typing assistance: suggestions, autocorrect, capitals, double-space full stop ----
    def _opt(self, key, default=True):
        value = self.settings.value(key, default)
        return value in (True, "true")

    @pyqtProperty("QStringList", notify=suggestionsChanged)
    def suggestions(self):
        return self._suggestions

    def _set_word(self, word):
        if self.private:
            word = ""
        self.word = word
        self._suggestions = self.assist.suggestions(word) if word and self._opt("assistSuggest") else []
        self.suggestionsChanged.emit()

    def _reset_word(self):
        self.undo = None
        if self.word or self._suggestions:
            self._set_word("")

    def _sentence_start(self):
        if self._opt("assistCaps") and not self.private:
            self.autoShift.emit()

    # Password and PIN fields: nothing typed there is suggested, corrected, remembered or capitalised.
    # Content hints: hidden_text 0x40, sensitive_data 0x80. Purposes: password 8, pin 9.
    def _content_type(self, hint, purpose):
        if os.environ.get("OSK_DEBUG"):
            print("content type: hint", hex(hint), "purpose", purpose, file=sys.stderr, flush=True)
        self._set_private(bool(hint & 0xC0) or purpose in (8, 9))

    def _set_private(self, private):
        if private != self.private:
            self.private = private
            if private:
                self.autoShiftCancel.emit()      # a capital may already have been requested for this field
            self._set_word("")
            self.undo = None

    def _surrounding(self, before):
        """Resync from the field's real text, unless it's an echo of what we just typed."""
        if time.monotonic() - self.last_input < 0.6:
            return
        m = re.search(r"(?:[^\W\d_]|')+$", before)
        self._set_word(m.group(0) if m else "")
        self.undo = None
        if not before.strip() or re.search(r"[.!?]\s+$", before):
            self._sentence_start()

    def _emit(self, text, mods=0):
        """Type text: US-layout characters as key presses, anything else straight into the field
        through the input method when connected, otherwise through the clipboard.
        With a non-US keyboard layout, key positions would give the wrong letters, so plain text
        goes through the input method whenever it's connected."""
        if not mods and not self.us_layout and self.im is not None and text not in ("\n", "\t") \
                and self.im.commit(text):
            return
        if all(c in CHARS for c in text):
            for i, c in enumerate(text):
                key, shift = CHARS[c]
                if i:
                    time.sleep(0.008)  # bursts of events with no gap get dropped by the compositor
                self.kbd.tap(key, mods | (1 if shift else 0))
        elif not (self.im is not None and self.im.commit(text)):
            self.paste(text)

    def _replace(self, old_len, new_text):
        for i in range(old_len):
            if i:
                time.sleep(0.008)
            self.kbd.tap("BACKSPACE")
        time.sleep(0.01)
        self._emit(new_text)

    def _autocorrect(self):
        """Fix the word just finished, if confident. Returns True when it changed something."""
        word = self.word
        fix = self.assist.autocorrection(word) if self._opt("assistAutocorrect") else None
        if fix and fix != word:
            self._replace(len(word), fix)
            self.undo = (word, fix)
            self.assist.learn(fix)
            return True
        if self.assist.is_known(word):
            self.assist.learn(word)
        return False

    @pyqtSlot(str, int)
    def typeText(self, text, mods):
        if os.environ.get("OSK_DEBUG"):
            print("typeText", repr(text), file=sys.stderr, flush=True)
        self.last_input = time.monotonic()
        if mods & ~1 or len(text) != 1:      # shortcuts, emoji, kaomoji, pasted text
            self._emit(text, mods)
            self._reset_word()
            self.after_end = False
            return
        if text.isalpha() or (text == "'" and self.word):
            self._emit(text)
            self.undo = None
            self.space_after_word = False
            self.after_end = False
            self._set_word(self.word + text)
            return
        if text in ".,!?;:" and self.word:
            self._autocorrect()
        self._emit(text)
        self.after_end = text in ".!?"
        self.space_after_word = False
        self.undo = None
        self._set_word("")

    def _space(self):
        """Space pressed. Returns True if it was turned into ". " (double-space full stop)."""
        now = time.monotonic()
        if (self._opt("assistPeriod") and self.space_after_word and not self.word
                and now - self.last_space < 1.2):
            self.kbd.tap("BACKSPACE")
            time.sleep(0.01)
            self._emit(". ")
            self.space_after_word = False
            self.undo = None
            self._sentence_start()
            return True
        had_word = bool(self.word)
        if had_word:
            self._autocorrect()
        undo = self.undo
        self._set_word("")
        self.undo = undo                     # Backspace right after the space can still undo it
        self.space_after_word = had_word
        self.last_space = now
        if self.after_end:
            self._sentence_start()
        self.after_end = False
        return False

    def _backspace(self):
        """Backspace pressed. Returns True if it undid an autocorrect instead of deleting."""
        if self.undo:
            typed, fixed = self.undo
            self._replace(len(fixed) + 1, typed + " ")
            self.assist.remember(typed)       # don't correct this word again
            self.undo = None
            return True
        if self.word:
            self._set_word(self.word[:-1])
        self.space_after_word = False
        return False

    @pyqtSlot(str, int)
    def pressKey(self, name, mods):
        self.last_input = time.monotonic()
        self.press_time[name] = self.last_input
        plain = not (mods & ~1)
        if not plain:                        # Ctrl/Alt/Meta shortcuts: the word context is gone
            self._reset_word()
        if name == "SPACE" and plain and self._space():
            self.swallowed.add(name)
            return
        if name == "BACKSPACE" and plain and self._backspace():
            self.swallowed.add(name)
            return
        if name not in ("SPACE", "BACKSPACE"):
            self._reset_word()
            self.after_end = False
        self.kbd.mods(mods, True)
        self.kbd.key(name, True)

    @pyqtSlot(str, int)
    def releaseKey(self, name, mods):
        if name in self.swallowed:
            self.swallowed.discard(name)
            return
        self.kbd.key(name, False)
        self.kbd.mods(mods, False)
        held = time.monotonic() - self.press_time.pop(name, time.monotonic())
        if name == "BACKSPACE" and held > 0.4:   # auto-repeat deleted an unknown amount
            self._reset_word()
        if name == "ENTER":
            self._sentence_start()

    @pyqtSlot(str, int)
    def tapKey(self, name, mods):
        self._reset_word()
        self.kbd.tap(name, mods)

    @pyqtSlot(int)
    def acceptSuggestion(self, index):
        """Tap on the suggestion bar: replace the current word with the choice and add a space."""
        if not self.word or index >= len(self._suggestions):
            return
        choice = self._suggestions[index]
        self.last_input = time.monotonic()
        if choice == self.word:
            if not self.assist.is_known(choice):
                self.assist.remember(choice)   # keeping what you typed teaches it the word
            self._emit(" ")
        else:
            self._replace(len(self.word), choice + " ")
        self.assist.learn(choice)
        self.undo = None
        self._set_word("")
        self.space_after_word = True
        self.last_space = time.monotonic()

    @pyqtSlot()
    def clearLearnedWords(self):
        self.assist.forget_all()

    # ---- spelling dictionaries and updates: quiet background work, nothing is ever shown or asked ----
    @property
    def offline(self):
        return bool(os.environ.get("OSK_OFFLINE"))

    def start_background(self):
        """Called once at start-up: fetch the dictionary for the user's language and look for updates."""
        self._backgroundDone.connect(self._background_finished)
        QTimer.singleShot(8_000, self.ensure_dictionary)
        if self.updatesAllowed:
            QTimer.singleShot(90_000, self.check_for_updates)
            QTimer(self, interval=6 * 3600 * 1000, timeout=self.check_for_updates).start()

    def _in_thread(self, what, work):
        def run():
            try:
                result = work() or ""
            except Exception as e:           # a background task must never take the keyboard down
                result = f"failed: {e}"
            self._backgroundDone.emit(what, str(result))
        threading.Thread(target=run, name=f"osk-{what}", daemon=True).start()

    def _background_finished(self, what, result):
        if what == "dictionary":
            self._dictionary_status = result
            if self._pending_assistant is not None:       # built off the main thread, so a big dictionary doesn't stall typing
                self.assist, self._pending_assistant = self._pending_assistant, None
                self.dictionaryChanged.emit()
            else:
                self.dictionaryChanged.emit()
        else:
            self._update_status = result
            self.updateStatusChanged.emit()

    # dictionaries
    @pyqtProperty(str, notify=dictionaryChanged)
    def spellLanguage(self):
        """The dictionary actually in use, e.g. 'de'."""
        return getattr(self.assist.speller, "lang", "") or ""

    @pyqtProperty(str, notify=dictionaryChanged)
    def spellLanguageSetting(self):
        return str(self.settings.value("spellLanguage", "auto"))

    @pyqtProperty("QVariantList", constant=True)
    def spellLanguages(self):
        """[{id, name}]: Automatic first, then every language the manifest offers, by native name."""
        langs = dictionaries.load_manifest()["languages"]
        named = sorted(((QLocale(code.replace("-", "_")).nativeLanguageName() or code, code) for code in langs),
                       key=lambda t: t[0].casefold())
        rows = []
        for name, code in named:
            label = name[:1].upper() + name[1:]
            if "-" in code:
                label += f" ({code})"
            rows.append({"id": code, "name": label})
        return [{"id": "auto", "name": "Automatic (follow the system language)"}] + rows

    @pyqtProperty(str, notify=dictionaryChanged)
    def dictionaryStatus(self):
        return self._dictionary_status

    def wanted_language(self):
        setting = self.spellLanguageSetting
        return (locale_name() if setting == "auto" else setting)

    def reload_assistant(self):
        self.assist.save()
        self.assist = Assistant(self.wanted_language())
        self.dictionaryChanged.emit()

    @pyqtSlot(str)
    def setSpellLanguage(self, code):
        self.settings.setValue("spellLanguage", code)
        self.reload_assistant()
        self.ensure_dictionary()

    @pyqtSlot()
    def ensure_dictionary(self):
        """Download the dictionary for the wanted language if the system doesn't have it. Silent."""
        want = self.wanted_language()
        manifest = dictionaries.load_manifest()
        lang = dictionaries.pick(want, manifest)
        if self.offline or dictionaries.find(want, manifest) or not lang:
            self._dictionary_status = "built in" if dictionaries.find(want, manifest) else ""
            self.dictionaryChanged.emit()
            return
        self._dictionary_status = "downloading…"
        self.dictionaryChanged.emit()
        self.assist.save()                                # the new checker starts from the saved learned words

        def work():
            dictionaries.download(lang, manifest)
            self._pending_assistant = Assistant(want)
            return "downloaded"
        self._in_thread("dictionary", work)

    # updates
    @pyqtProperty(bool, constant=True)
    def updatesAllowed(self):
        """False when a packager or the environment switched self-updates off."""
        return not (self.offline or os.environ.get("OSK_NO_UPDATE") or updater.disabled_by_packager())

    @pyqtProperty(bool, notify=updateStatusChanged)
    def autoUpdate(self):
        return self.updatesAllowed and self.settings.value("autoUpdate", True) in (True, "true")

    @pyqtSlot(bool)
    def setAutoUpdate(self, on):
        self.settings.setValue("autoUpdate", on)
        self.updateStatusChanged.emit()
        if on:
            self.check_for_updates()

    @pyqtProperty(str, notify=updateStatusChanged)
    def updateStatus(self):
        return self._update_status or updater.last_result()

    @pyqtSlot()
    def check_for_updates(self):
        if self.autoUpdate:
            self._in_thread("update", lambda: updater.run())

    @pyqtSlot(str)
    def paste(self, text):
        """Insert text with Ctrl+V through Klipper, then put the previous clipboard text back."""
        self._reset_word()
        klipper = self._klipper()
        previous = None
        reply = klipper.call("getClipboardContents")
        if reply.type() == QDBusMessage.MessageType.ReplyMessage:
            previous = reply.arguments()[0]
            klipper.call("setClipboardContents", text)
        else:
            QGuiApplication.clipboard().setText(text)
        QTimer.singleShot(80, lambda: self.kbd.tap("V", 2))
        if previous:
            QTimer.singleShot(600, lambda: self._klipper().call("setClipboardContents", previous))

    # ---- visibility ----
    @pyqtSlot()
    def hide(self):
        self.window.hide()


@pyqtClassInfo("D-Bus Interface", SERVICE)
class DBusControl(QObject):
    def __init__(self, window, backend):
        super().__init__()
        self.window = window
        self.backend = backend

    @pyqtSlot()
    def show(self):
        self.window.show()

    @pyqtSlot()
    def hide(self):
        self.window.hide()

    @pyqtSlot()
    def toggle(self):
        self.window.setVisible(not self.window.isVisible())

    @pyqtSlot()
    def settings(self):
        QMetaObject.invokeMethod(self.window, "openSettings")

    @pyqtSlot(result=bool)
    def visible(self):
        return bool(self.window.isVisible())

    @pyqtSlot(str)
    def type(self, text):
        """Type text as if tapped on the keyboard (for scripts: `--type "hello"`)."""
        for ch in text:
            self.backend.typeText(ch, 0)

    @pyqtSlot(result="QVariantMap")
    def handoff(self):
        """Another copy is taking over (e.g. KWin started us as its input method): report state, then quit."""
        state = {"visible": bool(self.window.isVisible()), "settings": bool(self.backend.settings_open)}
        QTimer.singleShot(50, QGuiApplication.quit)
        return state


def take_over(bus):
    """Ask the running copy to hand over and quit; returns its state once its D-Bus name is free."""
    reply = QDBusInterface(SERVICE, "/", SERVICE, bus).call("handoff")
    state = {}
    if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
        state = dict(reply.arguments()[0])
    for _ in range(50):
        QGuiApplication.processEvents()
        if bus.registerService(SERVICE):
            return state
        time.sleep(0.1)
    return None


def main():
    args = sys.argv[1:]
    if "--version" in args:
        print(appinfo.NAME, appinfo.VERSION)
        return 0
    if "--update" in args:                 # check for an update now and report (what the background check does)
        print(updater.run(force=True))
        return 0
    if "--download-dictionary" in args:    # e.g. --download-dictionary de
        i = args.index("--download-dictionary")
        lang = dictionaries.pick(args[i + 1] if i + 1 < len(args) else "")
        if not lang:
            print("no dictionary for that language; see data/dictionaries.json")
            return 1
        dictionaries.download(lang)
        print("downloaded", lang)
        return 0
    appinfo.mark_started()
    appinfo.migrate()
    im_fd = take_socket_fd()          # set when KWin starts us as its virtual keyboard
    if im_fd is not None:
        os.environ.setdefault("WAYLAND_DISPLAY", "wayland-0")
    bus = QDBusConnection.sessionBus()
    graphics.use_built_in_graphics()     # must come before Qt loads a graphics library
    app = QGuiApplication(sys.argv)
    app.setApplicationName(appinfo.PKG)
    app.setApplicationDisplayName(appinfo.NAME)
    app.setApplicationVersion(appinfo.VERSION)
    app.setDesktopFileName(appinfo.APP_ID)
    app.setQuitOnLastWindowClosed(False)

    handed = {}
    if not bus.registerService(SERVICE):
        if im_fd is not None or "--takeover" in args:
            handed = take_over(bus)
            if handed is None:
                print(LOG, "the running copy did not hand over", file=sys.stderr)
                return 1
        else:
            action = "toggle"
            for flag in ("--show", "--hide", "--toggle", "--settings"):
                if flag in args:
                    action = flag[2:]
            iface = QDBusInterface(SERVICE, "/", SERVICE, bus)
            if "--type" in args and args.index("--type") + 1 < len(args):
                iface.call("type", args[args.index("--type") + 1])
            else:
                iface.call(action)
            return 0

    try:
        kbd = VirtualKeyboard()
    except OSError as e:
        print(LOG, f"cannot open /dev/uinput ({e}). See README for the udev rule.",
              file=sys.stderr)
        notify("The on-screen keyboard can't type yet",
               "It needs access to /dev/uinput. Reinstall the package, or see the README for the "
               "one-line udev rule, then log out and back in.")
        return 1

    backend = Backend(kbd)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("osk", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "qml", "Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]
    backend.window = window
    if QGuiApplication.platformName() == "wayland":
        backend.shell = LayerShell(window)
    window.setProperty("ready", True)
    appinfo.mark_healthy()                  # a self-updated copy that got this far is good (see the launcher)
    backend.start_background()

    if im_fd is not None:
        backend.attach_im(InputMethod(im_fd))
    elif not backend.isPlasma and (backend.showMode != "never" or "--input-method" in args):
        if "--input-method" in args:
            backend.settings.setValue("showMode", "always")
        backend.connect_compositor_im()

    control = DBusControl(window, backend)
    bus.registerObject("/", control, QDBusConnection.RegisterOption.ExportAllSlots)
    if handed.get("settings") or "--settings" in args:
        QMetaObject.invokeMethod(window, "openSettings")
    if handed.get("visible") or (not handed and im_fd is None and not {"--hidden", "--hide", "--settings"} & set(args)):
        window.show()
    try:
        return app.exec()
    finally:
        sip.delete(engine)          # tear the UI down before the backend it binds to
        backend.assist.save()
        backend.gamepads.set_enabled(False)
        if backend.recognizer:
            backend.recognizer.close()
        kbd.close()


if __name__ == "__main__":
    sys.exit(main())
