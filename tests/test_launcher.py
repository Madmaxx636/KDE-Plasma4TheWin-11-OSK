import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(HERE), "data", "launcher.in")


class Launcher(unittest.TestCase):
    """Which copy does the launcher run? Fake installs print their own name instead of starting a keyboard."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="osk-launcher-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.system = os.path.join(self.tmp, "system")
        self.home = os.path.join(self.tmp, "home")
        self.updates = os.path.join(self.home, "data", "kde-plasma4thewin-11-osk", "updates")
        self.script = os.path.join(self.tmp, "launcher")
        with open(TEMPLATE) as f, open(self.script, "w") as out:
            out.write(f.read().replace("@DATADIR@", self.system))
        os.chmod(self.script, 0o755)
        self.package(self.system, "1.2.0", "system")

    def package(self, root, version, label):
        os.makedirs(os.path.join(root, "osk"), exist_ok=True)
        with open(os.path.join(root, "osk", "appinfo.py"), "w") as f:
            f.write(f'VERSION = "{version}"\n')
        with open(os.path.join(root, "osk", "__init__.py"), "w"):
            pass
        with open(os.path.join(root, "osk", "main.py"), "w") as f:
            f.write(f'import sys\nprint("{label}", *sys.argv[1:])\n')

    def user_copy(self, version, **marks):
        root = os.path.join(self.updates, version)
        self.package(root, version, "user")
        current = os.path.join(self.updates, "current")
        if os.path.lexists(current):
            os.remove(current)
        os.symlink(version, current)
        for name, present in marks.items():
            if present:
                open(os.path.join(root, "." + name), "w").close()
        return root

    def run_launcher(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("OSK_NO_UPDATE", "PYTHONPATH")}
        e.update(XDG_DATA_HOME=os.path.join(self.home, "data"), **env)
        return subprocess.run([self.script, *args], capture_output=True, text=True, env=e, timeout=20).stdout.strip()

    def test_the_installed_copy_is_used_when_there_is_no_update(self):
        self.assertEqual(self.run_launcher("--toggle"), "system --toggle")

    def test_a_newer_updated_copy_wins_and_gets_the_arguments(self):
        self.user_copy("1.3.0")
        self.assertEqual(self.run_launcher("--hidden"), "user --hidden")

    def test_versions_compare_numerically(self):
        self.package(self.system, "1.9.0", "system")
        self.user_copy("1.10.0")
        self.assertEqual(self.run_launcher(), "user")

    def test_an_older_or_equal_updated_copy_is_ignored(self):
        self.user_copy("1.1.0")
        self.assertEqual(self.run_launcher(), "system")
        self.user_copy("1.2.0")
        self.assertEqual(self.run_launcher(), "system")

    def test_a_package_upgrade_beats_an_older_update(self):
        self.user_copy("1.3.0")
        self.package(self.system, "1.4.0", "system")
        self.assertEqual(self.run_launcher(), "system")

    def test_a_bad_version_is_skipped(self):
        self.user_copy("1.3.0", bad=True)
        self.assertEqual(self.run_launcher(), "system")

    def test_started_but_never_healthy_is_marked_bad_and_skipped(self):
        root = self.user_copy("1.3.0", started=True)
        self.assertEqual(self.run_launcher(), "system")
        self.assertTrue(os.path.exists(os.path.join(root, ".bad")))
        self.assertEqual(self.run_launcher(), "system")

    def test_started_and_healthy_keeps_being_used(self):
        self.user_copy("1.3.0", started=True, ok=True)
        self.assertEqual(self.run_launcher(), "user")

    def test_updates_can_be_switched_off(self):
        self.user_copy("1.3.0")
        self.assertEqual(self.run_launcher(OSK_NO_UPDATE="1"), "system")
        open(os.path.join(self.system, "NO_UPDATE"), "w").close()                  # what a packager ships
        self.assertEqual(self.run_launcher(), "system")


if __name__ == "__main__":
    unittest.main()
