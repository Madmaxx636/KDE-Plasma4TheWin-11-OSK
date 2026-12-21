"""Desktop integration: the distro logo for the Meta key, the Plasma panel button, opening System Settings."""
import json
import os
import subprocess

from PyQt6.QtCore import Qt
from PyQt6.QtDBus import QDBusInterface, QDBusMessage
from PyQt6.QtGui import QColor, QIcon, QImage

from . import appinfo

CACHE = appinfo.CACHE_DIR
APP_ID = appinfo.DESKTOP_FILE
OLD_DESKTOP_FILES = appinfo.OLD_DESKTOP_FILES   # pre-release names, still recognised
USER_DESKTOP = os.path.expanduser(f"~/.local/share/applications/{APP_ID}")


def app_desktop():
    """Path of the app's .desktop entry: the user's own, else the one a package installed."""
    dirs = [os.path.expanduser("~/.local/share")]
    dirs += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    for d in dirs:
        path = os.path.join(d, "applications", APP_ID)
        if os.path.exists(path):
            return path
    return USER_DESKTOP


def _kconfig_read(file, group, key):
    """kreadconfig6, or a plain INI read if it isn't installed."""
    try:
        return subprocess.run(["kreadconfig6", "--file", file, "--group", group, "--key", key],
                              capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    import configparser
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read(os.path.expanduser(f"~/.config/{file}"))
        return cp.get(group, key, fallback="")
    except configparser.Error:
        return ""


def is_plasma():
    """True on KDE Plasma, where KWin starts the input method and Plasma tools are available."""
    return "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")


def _active_layout_name():
    """The active keyboard layout's name on Sway or Hyprland (e.g. "English (US)"), or ""."""
    import shutil
    try:
        if shutil.which("swaymsg") and os.environ.get("SWAYSOCK"):
            out = subprocess.run(["swaymsg", "-t", "get_inputs", "-r"], capture_output=True, text=True, timeout=3).stdout
            for dev in json.loads(out):
                if dev.get("type") == "keyboard" and dev.get("xkb_active_layout_name"):
                    return dev["xkb_active_layout_name"]
        elif shutil.which("hyprctl") and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            out = subprocess.run(["hyprctl", "devices", "-j"], capture_output=True, text=True, timeout=3).stdout
            for dev in json.loads(out).get("keyboards", []):
                if dev.get("main") and dev.get("active_keymap"):
                    return dev["active_keymap"]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return ""


def keyboard_layout_is_us():
    """True when the first active keyboard layout is US English (or none can be found)."""
    forced = os.environ.get("XKB_DEFAULT_LAYOUT")
    if forced:
        return forced.split(",")[0].strip() == "us"
    if not is_plasma():
        name = _active_layout_name()
        return not name or name.startswith("English (US)") or name == "us"
    layouts = _kconfig_read("kxkbrc", "Layout", "LayoutList")
    first = layouts.split(",")[0].strip() if layouts else ""
    return first in ("", "us")


def os_release():
    info = {}
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if "=" in line:
                    k, v = line.rstrip("\n").split("=", 1)
                    info[k] = v.strip('"')
    except OSError:
        pass
    return info


def _mono_mask(image, out_path):
    """Turn a colour logo into a white silhouette PNG.

    If the logo sits on a solid background (like Ubuntu's orange square), the background becomes
    transparent and the artwork on it becomes the silhouette; otherwise every opaque pixel does.
    """
    img = image.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    corner = img.pixelColor(1, 1)
    solid_bg = corner.alpha() > 200 and all(
        img.pixelColor(x, y).rgb() == corner.rgb() for x, y in ((w - 2, 1), (1, h - 2), (w - 2, h - 2)))
    out = QImage(w, h, QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.transparent)
    for y in range(h):
        for x in range(w):
            c = img.pixelColor(x, y)
            if solid_bg:
                d = abs(c.red() - corner.red()) + abs(c.green() - corner.green()) + abs(c.blue() - corner.blue())
                a = min(255, d * 2) * c.alpha() // 255
            else:
                a = c.alpha()
            if a:
                out.setPixelColor(x, y, QColor(255, 255, 255, a))
    out.save(out_path)


def distro_logo():
    """(name, icon source) for the Meta key: a theme icon name or a file URL of a white silhouette."""
    info = os_release()
    name = info.get("NAME", "Linux")
    distro_id = info.get("ID", "linux")
    logo = info.get("LOGO", f"distributor-logo-{distro_id}")
    for candidate in (f"{logo}-symbolic", f"distributor-logo-{distro_id}-symbolic", f"start-here-{distro_id}-symbolic"):
        if QIcon.hasThemeIcon(candidate):
            return name, candidate
    os.makedirs(CACHE, exist_ok=True)
    mask = os.path.join(CACHE, f"logo-{distro_id}.png")
    if not os.path.exists(mask):
        source = None
        for ext in ("svg", "png"):
            path = f"/usr/share/pixmaps/{logo}.{ext}"
            if os.path.exists(path):
                source = QIcon(path)
                break
        if source is None and QIcon.hasThemeIcon(logo):
            source = QIcon.fromTheme(logo)
        if source is None or source.isNull():
            return name, ""
        _mono_mask(source.pixmap(96, 96).toImage(), mask)
    return name, "file://" + mask


# ---- Plasma panel button ----
def _plasma(script):
    iface = QDBusInterface("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell")
    reply = iface.call("evaluateScript", script)
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        return None
    return reply.arguments()[0] if reply.arguments() else ""


def ensure_app_desktop(command):
    """The panel button and KWin point at the app's .desktop entry; make sure one exists.
    Returns its path."""
    path = app_desktop()
    if os.path.exists(path):
        if path == USER_DESKTOP:
            with open(path) as f:
                text = f.read()
            if "X-KDE-Wayland-VirtualKeyboard=true" not in text:   # entries from older installs
                with open(path, "a") as f:
                    f.write(("" if text.endswith("\n") else "\n") + "X-KDE-Wayland-VirtualKeyboard=true\n")
        return path
    os.makedirs(os.path.dirname(USER_DESKTOP), exist_ok=True)
    with open(USER_DESKTOP, "w") as f:
        f.write(f"[Desktop Entry]\nType=Application\nName={appinfo.NAME}\nGenericName=On-Screen Keyboard\n"
                "Comment=Touch keyboard with emoji, kaomoji and symbols\n"
                f"Exec={command} --toggle\nIcon=input-keyboard-virtual\n"
                "Categories=Utility;Accessibility;\nStartupNotify=false\n"
                "X-KDE-Wayland-VirtualKeyboard=true\n")
    return USER_DESKTOP


FIND_ICONS = """
var names = %s;
var found = [];
panels().forEach(function (p) {
    p.widgets("org.kde.plasma.icon").forEach(function (w) {
        w.currentConfigGroup = ["General"];
        var url = String(w.readConfig("url", ""));
        names.forEach(function (n) { if (url.slice(-n.length - 1) === "/" + n) found.push(w); });
    });
});
""" % json.dumps([APP_ID, *OLD_DESKTOP_FILES])


def panel_icon_present():
    out = _plasma(FIND_ICONS + 'print(found.length);')
    try:
        return int(out.strip()) > 0
    except (AttributeError, ValueError):
        return False


def set_panel_icon(on, command):
    if on:
        url = json.dumps("file://" + ensure_app_desktop(command))
        _plasma(FIND_ICONS + f"""
if (found.length === 0) {{
    var ps = panels();
    var p = ps.filter(function (x) {{ return x.location === "bottom"; }})[0] || ps[0];
    if (p) {{
        var w = p.addWidget("org.kde.plasma.icon");
        w.currentConfigGroup = ["General"];
        w.writeConfig("url", {url});
        w.reloadConfig();
    }}
}}""")
    else:
        _plasma(FIND_ICONS + "found.forEach(function (w) { w.remove(); });")
    return panel_icon_present()


def open_keyboard_kcm():
    try:
        subprocess.Popen(["systemsettings", "kcm_keyboard"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


# ---- KWin virtual keyboard (auto-open on text fields) ----


def kwin_input_method():
    return _kconfig_read("kwinrc", "Wayland", "InputMethod")


def is_our_input_method():
    """True when KWin's virtual keyboard is this app (picked here or in System Settings)."""
    current = kwin_input_method()
    return os.path.basename(current) in (APP_ID,) + OLD_DESKTOP_FILES


def _kwin_vk(method, *args):
    iface = QDBusInterface("org.kde.KWin", "/VirtualKeyboard", "org.kde.kwin.VirtualKeyboard")
    return iface.call(method, *args)


def set_kwin_input_method(command):
    """Point KWin's virtual keyboard at us (command) or clear it (None), then reload KWin's config.
    Returns False if kwriteconfig6 isn't available."""
    if command:
        args = ["kwriteconfig6", "--file", "kwinrc", "--group", "Wayland", "--key", "InputMethod",
                ensure_app_desktop(command)]
    else:
        args = ["kwriteconfig6", "--file", "kwinrc", "--group", "Wayland", "--key", "InputMethod", "--delete"]
    try:
        subprocess.run(args, timeout=5, check=True)
    except (OSError, subprocess.SubprocessError) as e:
        import sys
        print(appinfo.PKG + ": could not update kwinrc:", e, file=sys.stderr)
        return False
    if command:
        props = QDBusInterface("org.kde.KWin", "/VirtualKeyboard", "org.freedesktop.DBus.Properties")
        from PyQt6.QtDBus import QDBusVariant
        props.call("Set", "org.kde.kwin.VirtualKeyboard", "enabled", QDBusVariant(True))
    QDBusInterface("org.kde.KWin", "/KWin", "org.kde.KWin").call("reconfigure")
    return True


def kwin_force_activate():
    """Ask KWin to allow and show the input panel now, as the lock screen's keyboard button does."""
    reply = _kwin_vk("forceActivate")
    if os.environ.get("OSK_DEBUG"):
        import sys
        print("forceActivate ->", reply.type().name, reply.errorMessage() if hasattr(reply, "errorMessage") else "", file=sys.stderr, flush=True)


def kwin_would_show():
    """KWin's own judgement of whether to show a virtual keyboard now (true after touch / in tablet mode)."""
    reply = _kwin_vk("willShowOnActive")
    if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
        return bool(reply.arguments()[0])
    return True
