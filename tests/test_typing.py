"""Typing behaviour end to end (backend + QML logic) against a fake uinput keyboard."""
import os
import unittest

try:   # the Qt Quick bindings are optional on CI machines
    import PyQt6.QtQml  # noqa: F401
    import PyQt6.QtQuick  # noqa: F401
except ImportError:
    raise unittest.SkipTest("PyQt6 QtQml/QtQuick not installed")

from PyQt6.QtCore import Q_ARG, QMetaObject, QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow  # noqa: F401  (gives the root window its Quick methods)

from osk.main import HERE, Backend

app = QGuiApplication.instance() or QGuiApplication([])
HUNSPELL = os.path.exists("/usr/share/hunspell/en_US.dic")


PUNCT = {"DOT": ".", "COMMA": ",", "SLASH": "/", "SEMICOLON": ";", "APOSTROPHE": "'", "MINUS": "-"}


class FakeKbd:
    def __init__(self):
        self.log = []

    def tap(self, key, mask=0):
        self.log.append(("tap", key, mask))

    def key(self, name, down):
        self.log.append(("down" if down else "up", name))

    def mods(self, mask, down):
        if mask:
            self.log.append(("mods", mask, down))

    def text(self):
        """What the log would type, applying Backspace taps."""
        out = []
        for e in self.log:
            if e[0] == "tap" and e[1] == "BACKSPACE":
                out and out.pop()
            elif e[0] == "tap" and e[1] in PUNCT:
                out.append(PUNCT[e[1]])
            elif e[0] == "tap" and len(e[1]) == 1:
                ch = e[1]
                out.append(ch.upper() if e[2] & 1 else ch.lower())
                if e[2] & 1 and ch in "1234567890":
                    out[-1] = ch
            elif e[0] in ("tap", "down") and e[1] == "SPACE":
                out.append(" ")
            elif e[0] == "down" and e[1] == "BACKSPACE":
                out and out.pop()
        return "".join(out)


@unittest.skipUnless(HUNSPELL, "no en_US Hunspell dictionary")
class Assist(unittest.TestCase):
    def setUp(self):
        self.k = FakeKbd()
        self.b = Backend(self.k)
        self.b.settings.clear()
        self.addCleanup(self._reset_settings)

    def _reset_settings(self):
        self.b.settings.clear()
        self.b.settings.sync()

    def word(self, w):
        for ch in w:
            self.b.typeText(ch, 0)

    def space(self):
        self.b.pressKey("SPACE", 0)
        self.b.releaseKey("SPACE", 0)

    def test_autocorrects_on_space(self):
        self.word("teh")
        self.space()
        self.assertEqual(self.k.text().strip(), "the")

    def test_backspace_undoes_autocorrect_and_it_sticks(self):
        self.word("recieve")
        self.space()
        self.b.pressKey("BACKSPACE", 0)
        self.b.releaseKey("BACKSPACE", 0)
        self.assertEqual(self.k.text(), "recieve ")
        self.assertTrue(self.b.assist.is_known("recieve"))

    def test_double_space_makes_full_stop(self):
        self.word("hello")
        self.space()
        self.space()
        self.assertEqual(self.k.text(), "hello. ")

    def test_double_space_off(self):
        self.b.settings.setValue("assistPeriod", False)
        self.word("hello")
        self.space()
        self.space()
        self.assertEqual(self.k.text(), "hello  ")

    def test_autocorrect_off(self):
        self.b.settings.setValue("assistAutocorrect", False)
        self.word("teh")
        self.space()
        self.assertEqual(self.k.text().strip(), "teh")

    def test_accepting_a_suggestion(self):
        self.word("tomor")
        self.assertIn("tomorrow", self.b.suggestions)
        self.b.acceptSuggestion(self.b.suggestions.index("tomorrow"))
        self.assertEqual(self.k.text(), "tomorrow ")
        self.assertEqual(self.b.suggestions, [])

    def test_sentence_start_requests_shift(self):
        fired = []
        self.b.autoShift.connect(lambda: fired.append(1))
        self.word("ok")
        self.b.typeText(".", 0)
        self.space()
        self.assertTrue(fired)

    def test_password_fields_are_private(self):
        learned = dict(self.b.assist.learned)
        fired = []
        self.b.autoShift.connect(lambda: fired.append(1))
        self.b._content_type(0x80, 8)                 # sensitive data, password purpose
        self.word("hunter")
        self.assertEqual((self.b.word, self.b.suggestions), ("", []))
        self.space()
        self.b.typeText(".", 0)
        self.space()
        self.assertEqual(self.b.assist.learned, learned)       # nothing remembered
        self.assertFalse(fired)                                # and no capital at the start
        self.assertTrue(self.k.text().startswith("hunter"))       # the text itself is still typed
        self.b._set_private(False)                             # leaving the field restores normal behaviour
        self.word("tomor")
        self.assertIn("tomorrow", self.b.suggestions)

    def test_hidden_text_hint_alone_makes_a_field_private(self):
        self.b._content_type(0x40, 0)
        self.assertTrue(self.b.private)
        self.b._content_type(0, 0)
        self.assertFalse(self.b.private)

    def test_shortcuts_pass_through_and_reset_word(self):
        self.word("hel")
        self.b.pressKey("C", 2)          # Ctrl+C
        self.b.releaseKey("C", 2)
        self.assertEqual(self.b.word, "")
        self.assertIn(("mods", 2, True), self.k.log)


class QmlLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = FakeKbd()
        cls.b = Backend(cls.k)
        cls.engine = QQmlApplicationEngine()
        cls.engine.rootContext().setContextProperty("osk", cls.b)
        cls.engine.load(QUrl.fromLocalFile(os.path.join(HERE, "qml", "Main.qml")))
        cls.w = cls.engine.rootObjects()[0]

    def call(self, fn, *args):
        QMetaObject.invokeMethod(self.w, fn, *[Q_ARG("QVariant", a) for a in args])

    def setUp(self):
        self.w.setProperty("mods", 0)
        self.w.setProperty("caps", False)
        self.w.setProperty("autoShiftPending", False)
        self.k.log.clear()

    def prop(self, name):
        return self.w.property(name)

    def test_enter_after_sentence_is_not_shift_enter(self):
        self.b.autoShift.emit()
        self.assertEqual((self.prop("mods"), self.prop("autoShiftPending")), (1, True))
        pm = self.prop("passMods")
        self.call("keyDown", "ENTER", pm)
        self.call("keyUp", "ENTER", pm)
        self.assertFalse([e for e in self.k.log if e[0] == "mods"])
        self.assertEqual(self.prop("mods"), 1)               # still capitalising the next sentence

    def test_automatic_shift_capitalises_one_letter(self):
        self.b.autoShift.emit()
        self.call("activate", {"c": "a"})
        self.assertIn(("tap", "A", 1), self.k.log)
        self.assertEqual(self.prop("mods"), 0)

    def test_password_field_cancels_a_capital_already_requested(self):
        self.b.autoShift.emit()                      # the empty field asked for a capital first...
        self.assertEqual(self.prop("mods"), 1)
        self.b._set_private(False)
        self.b._content_type(0x48, 0)                # ...then declared itself hidden text
        self.assertEqual((self.prop("mods"), self.prop("autoShiftPending")), (0, False))
        self.b._set_private(False)

    def test_tapping_shift_cancels_automatic_shift(self):
        self.b.autoShift.emit()
        self.call("modTapped", 1)
        self.assertEqual(self.prop("mods"), 0)

    def test_ctrl_is_one_shot_and_sent(self):
        self.call("modTapped", 2)
        self.call("activate", {"c": "c"})
        self.assertIn(("tap", "C", 2), self.k.log)
        self.assertEqual(self.prop("mods"), 0)

    def test_double_tap_shift_is_caps_lock(self):
        self.call("modTapped", 1)
        self.call("modTapped", 1)
        self.assertTrue(self.prop("caps"))
        self.call("modTapped", 1)
        self.assertFalse(self.prop("caps"))

    def key(self, ch):
        def walk(it):
            yield it
            for c in it.childItems():
                yield from walk(c)
        return next(i for i in walk(self.w.contentItem()) if i.objectName() == "key_" + ch)

    def test_collapse_shrinks_to_a_tab_and_restores(self):
        full = (self.prop("width"), self.prop("height"))
        self.call("collapse")
        self.assertTrue(self.prop("collapsed"))
        self.assertEqual(self.prop("width"), self.prop("pillW"))
        self.assertLess(self.prop("height"), full[1])
        self.b.im = object()                       # pretend Plasma's input-method link is up
        self.addCleanup(setattr, self.b, "im", None)
        self.b.imActivated.emit()                  # tapping a text field brings it back
        self.assertFalse(self.prop("collapsed"))
        self.assertEqual((self.prop("width"), self.prop("height")), full)

    def test_held_letters_offer_accents(self):
        e = [str(x) for x in self.key("e").property("accents").toVariant()]
        self.assertEqual(e[0], "3")                # the number comes first
        self.assertIn("é", e)
        self.assertEqual(self.key("q").property("accents").toVariant(), [])

    def test_accents_follow_shift(self):
        self.call("modTapped", 1)
        self.assertIn("É", [str(x) for x in self.key("e").property("accents").toVariant()])

    def test_pressed_key_uses_accent_colour(self):
        k = self.key("e")
        self.assertFalse(k.property("highlighted"))
        k.setProperty("down", True)
        self.assertTrue(k.property("highlighted"))

    def test_key_size_follows_the_shorter_screen_side(self):
        s = QGuiApplication.primaryScreen().size()
        scale = self.prop("sizeScale")
        self.assertEqual(self.prop("keyH"), round(min(s.width(), s.height()) * 0.07 * scale))


if __name__ == "__main__":
    unittest.main()


class LockPanel(unittest.TestCase):
    """The lock-screen panel only appears when the user's setting allows the keyboard to open."""

    def setUp(self):
        from osk import system
        old = os.environ.get("XDG_CURRENT_DESKTOP")
        os.environ["XDG_CURRENT_DESKTOP"] = "KDE"          # these tests are about the Plasma behaviour
        self.addCleanup(lambda: os.environ.pop("XDG_CURRENT_DESKTOP", None) if old is None else os.environ.__setitem__("XDG_CURRENT_DESKTOP", old))
        self.system = system
        self.b = Backend(FakeKbd())
        self.b.settings.clear()
        self.shown, self.hidden, self.forced = [], [], []
        stub = type("Panel", (), {"prepare": lambda s: True, "show": lambda s: self.shown.append(1),
                                  "hide": lambda s: self.hidden.append(1)})()
        self.b.panel = stub
        self.b.window = type("W", (), {"isVisible": lambda s: True, "setProperty": lambda s, *a: None,
                                       "show": lambda s: None})()
        self.b.im = object()                              # pretend Plasma's input-method link is up
        self._would = True
        self.orig = (system.kwin_force_activate, system.kwin_would_show)
        system.kwin_force_activate = lambda: self.forced.append(1)
        system.kwin_would_show = lambda: self._would
        self.addCleanup(lambda: (setattr(system, "kwin_force_activate", self.orig[0]),
                                 setattr(system, "kwin_would_show", self.orig[1]),
                                 self.b.settings.clear(), self.b.settings.sync()))

    def lock_and_focus(self):
        self.b.locked = True
        self.b._field_focus(True)
        from PyQt6.QtTest import QTest
        QTest.qWait(250)                                  # the panel is shown a moment after the request

    def test_always_shows_on_the_lock_screen(self):
        self.b.settings.setValue("showMode", "always")
        self.lock_and_focus()
        self.assertTrue(self.forced and self.shown)

    def test_touch_mode_waits_for_touch_input(self):
        self.b.settings.setValue("showMode", "touch")
        self._would = False                               # last input was the mouse or keyboard
        self.lock_and_focus()
        self.assertFalse(self.forced or self.shown)
        self._would = True                                # the user touched the screen
        self.b._sync_panel()
        from PyQt6.QtTest import QTest
        QTest.qWait(250)
        self.assertTrue(self.forced and self.shown)

    def test_never_keeps_the_lock_screen_clear(self):
        self.b.settings.setValue("showMode", "never")
        self.b.im = None
        self.lock_and_focus()
        self.assertFalse(self.forced or self.shown)

    def test_unlocking_hides_the_panel(self):
        self.b.settings.setValue("showMode", "always")
        self.lock_and_focus()
        self.b.lockChanged(False)
        self.assertTrue(self.hidden)
