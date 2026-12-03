"""The project's names in one place, plus moving data over from earlier (pre-release) names."""
import os
import shutil

NAME = "KDE-Plasma4TheWin-11-OSK"                   # display name
PKG = "kde-plasma4thewin-11-osk"                    # package, command, config and cache folders
APP_ID = "io.github.madmaxx636.Plasma4TheWin11OSK"  # .desktop file and D-Bus service
VERSION = "1.0.0"
URL = "https://github.com/Madmaxx636/KDE-Plasma4TheWin-11-OSK"

CONFIG_DIR = os.path.expanduser(f"~/.config/{PKG}")
CACHE_DIR = os.path.expanduser(f"~/.cache/{PKG}")
DESKTOP_FILE = f"{APP_ID}.desktop"

# Names used before the first release, newest first: (folder name, .desktop file)
OLD_NAMES = [
    ("kde-plasma4thewin-11", "io.github.madmaxx636.Plasma4TheWin11.desktop"),
    ("win11-osk", "win11-osk.desktop"),
]
OLD_DESKTOP_FILES = tuple(d for _, d in OLD_NAMES) + ("win11-osk-inputmethod.desktop",)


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
