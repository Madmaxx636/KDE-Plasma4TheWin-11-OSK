"""The project's names in one place, plus moving data over from earlier (pre-release) names."""
import os
import shutil

NAME = "KDE-Plasma4TheWin-11-OSK"                   # display name
PKG = "kde-plasma4thewin-11-osk"                    # package, command, config and cache folders
APP_ID = "io.github.madmaxx636.Plasma4TheWin11OSK"  # .desktop file and D-Bus service
VERSION = "1.3.1"
# Ed25519 key that signs release checksums; the matching private key lives only in the release workflow's secrets
UPDATE_PUBLIC_KEY = "a2b7f7031b9fc415c199de4a38a05a4d96cab750df66272cf0464e3ff4042d26"
URL = "https://github.com/Madmaxx636/KDE-Plasma4TheWin-11-OSK"

CONFIG_DIR = os.path.expanduser(f"~/.config/{PKG}")
DATA_DIR = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), PKG)   # downloads and updates
CACHE_DIR = os.path.expanduser(f"~/.cache/{PKG}")
DESKTOP_FILE = f"{APP_ID}.desktop"

# Names used before the first release, newest first: (folder name, .desktop file)
OLD_NAMES = [
    ("kde-plasma4thewin-11", "io.github.madmaxx636.Plasma4TheWin11.desktop"),
    ("win11-osk", "win11-osk.desktop"),
]
OLD_DESKTOP_FILES = tuple(d for _, d in OLD_NAMES) + ("win11-osk-inputmethod.desktop",)


def running_update():
    """The folder of the self-updated copy this process runs from, or None if it is the installed one."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return root if f"{os.sep}updates{os.sep}" in root + os.sep else None


def mark_started():
    """First thing a self-updated copy does. The launcher treats 'started but never healthy' as a bad version."""
    root = running_update()
    if root and not os.path.exists(os.path.join(root, ".ok")):
        open(os.path.join(root, ".started"), "w").close()


def mark_healthy():
    root = running_update()
    if root:
        open(os.path.join(root, ".ok"), "w").close()


def migrate():
    """Carry settings, learned words and recents over from an earlier name, once."""
    for old_pkg, _ in OLD_NAMES:
        old = os.path.expanduser(f"~/.config/{old_pkg}")
        if os.path.isdir(old) and not os.path.exists(CONFIG_DIR):
            try:
                shutil.move(old, CONFIG_DIR)
                old_conf = os.path.join(CONFIG_DIR, f"{old_pkg}.conf")
                if os.path.exists(old_conf):
                    os.rename(old_conf, os.path.join(CONFIG_DIR, f"{PKG}.conf"))
            except OSError:
                pass
        old_cache = os.path.expanduser(f"~/.cache/{old_pkg}")
        if os.path.isdir(old_cache):
            shutil.rmtree(old_cache, ignore_errors=True)   # generated sounds and logo; rebuilt on demand
        old_autostart = os.path.expanduser(f"~/.config/autostart/{old_pkg}.desktop")
        if os.path.exists(old_autostart):
            try:
                os.remove(old_autostart)   # the new name's entry replaces it if turned back on
            except OSError:
                pass
