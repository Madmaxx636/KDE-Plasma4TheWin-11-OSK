import os
import unittest

from osk import appinfo


class Names(unittest.TestCase):
    @staticmethod
    def touch(path):
        with open(path, "w") as f:
            f.write("x")

    def test_names_are_consistent(self):
        self.assertTrue(appinfo.DESKTOP_FILE.startswith(appinfo.APP_ID))
        self.assertEqual(appinfo.PKG, appinfo.NAME.lower())
        with open(os.path.join(os.path.dirname(appinfo.__file__), "..", "CHANGELOG.md")) as f:
            self.assertIn(f"## [{appinfo.VERSION}]", f.read())

    def test_migrates_settings_from_earlier_names(self):
        home = os.path.expanduser("~")
        old = os.path.join(home, ".config", "win11-osk")
        os.makedirs(old)
        for name in ("win11-osk.conf", "words.json"):
            self.touch(os.path.join(old, name))
        os.makedirs(os.path.join(home, ".cache", "win11-osk"))
        os.makedirs(os.path.join(home, ".config", "autostart"), exist_ok=True)
        self.touch(os.path.join(home, ".config", "autostart", "win11-osk.desktop"))
        if os.path.exists(appinfo.CONFIG_DIR):
            os.rename(appinfo.CONFIG_DIR, appinfo.CONFIG_DIR + ".bak")
        appinfo.migrate()
        self.assertTrue(os.path.exists(os.path.join(appinfo.CONFIG_DIR, f"{appinfo.PKG}.conf")))
        self.assertTrue(os.path.exists(os.path.join(appinfo.CONFIG_DIR, "words.json")))
        self.assertFalse(os.path.exists(old))
        self.assertFalse(os.path.exists(os.path.join(home, ".cache", "win11-osk")))
        self.assertFalse(os.path.exists(os.path.join(home, ".config", "autostart", "win11-osk.desktop")))
        appinfo.migrate()                                    # running twice is harmless


if __name__ == "__main__":
    unittest.main()
