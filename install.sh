#!/bin/sh
# Install KDE-Plasma4TheWin-11-OSK for the current user from this source folder (no root needed).
# Distribution packages (.deb/.rpm/Arch) are the easier route; see README.
#
#   ./install.sh              install into ~/.local
#   ./install.sh --uninstall  remove it again
set -eu
SRC="$(dirname "$(readlink -f "$0")")"
cd "$SRC"
PKG=kde-plasma4thewin-11-osk
APPID=io.github.madmaxx636.Plasma4TheWin11OSK
PREFIX="$HOME/.local"
APP_DESKTOP="$PREFIX/share/applications/$APPID.desktop"

kwin_im() { kreadconfig6 --file kwinrc --group Wayland --key InputMethod 2>/dev/null || true; }
kwin_reload() { qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true; }
stop_running() { pkill -f "^python3 -m osk.main" 2>/dev/null || true; }

if ! command -v make >/dev/null 2>&1; then
    echo "install.sh needs 'make' (package: make)." >&2
    exit 1
fi

if [ "${1:-}" = "--uninstall" ]; then
    stop_running
    case "$(kwin_im)" in
        */$APPID.desktop) kwriteconfig6 --file kwinrc --group Wayland --key InputMethod --delete; kwin_reload ;;
    esac
    make uninstall PREFIX="$PREFIX" INSTALL_SYSTEM=no >/dev/null
    rm -f "$HOME/.config/autostart/$PKG.desktop"
    kbuildsycoca6 >/dev/null 2>&1 || true
    echo "Removed $PKG. Your settings are kept in ~/.config/$PKG."
    exit 0
fi

make install PREFIX="$PREFIX" INSTALL_SYSTEM=no >/dev/null
make clean >/dev/null

# Tidy up installs under earlier (pre-release) names and point Plasma at the new entry.
OLD_APPS="$PREFIX/share/applications"
for OLD in "kde-plasma4thewin-11:io.github.madmaxx636.Plasma4TheWin11" "win11-osk:win11-osk"; do
    OLD_PKG=${OLD%%:*}
    OLD_ID=${OLD#*:}
    case "$(kwin_im)" in
        */$OLD_ID.desktop|*/win11-osk-inputmethod.desktop)
            kwriteconfig6 --file kwinrc --group Wayland --key InputMethod "$APP_DESKTOP"
            kwin_reload ;;
    esac
    if [ -e "$OLD_APPS/$OLD_ID.desktop" ] || [ -d "$PREFIX/share/$OLD_PKG" ]; then
        stop_running
        rm -rf "$PREFIX/share/$OLD_PKG"
        rm -f "$PREFIX/bin/$OLD_PKG" "$OLD_APPS/$OLD_ID.desktop" "$OLD_APPS/$OLD_ID.Settings.desktop" \
              "$OLD_APPS/$OLD_PKG-settings.desktop" "$OLD_APPS/win11-osk-inputmethod.desktop" \
              "$HOME/.config/autostart/$OLD_PKG.desktop"
        # a panel icon that pointed at the old entry
        qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
            panels().forEach(function (p) { p.widgets('org.kde.plasma.icon').forEach(function (w) {
                w.currentConfigGroup = ['General'];
                if (String(w.readConfig('url', '')).indexOf('/$OLD_ID.desktop') >= 0) {
                    w.writeConfig('url', 'file://$APP_DESKTOP'); w.reloadConfig(); }
            }); });" >/dev/null 2>&1 || true
        echo "Replaced the earlier $OLD_PKG install (settings carry over on first start)."
    fi
done
kbuildsycoca6 >/dev/null 2>&1 || true

# Register as Plasma's virtual keyboard so it opens on text fields in other apps. An empty setting is
# filled in; another keyboard the user picked is left alone.
if command -v kwriteconfig6 >/dev/null 2>&1 && [ -n "${WAYLAND_DISPLAY:-}" ]; then
    case "$(kwin_im)" in
        "" | */$APPID.desktop)
            kwriteconfig6 --file kwinrc --group Wayland --key InputMethod "$APP_DESKTOP"
            qdbus6 org.kde.KWin /VirtualKeyboard org.freedesktop.DBus.Properties.Set \
                org.kde.kwin.VirtualKeyboard enabled true >/dev/null 2>&1 || true
            kwin_reload
            REGISTERED=1 ;;
        *) echo "Plasma's virtual keyboard is set to another entry; choose this one in System Settings → Keyboard → Virtual Keyboard." ;;
    esac
fi

if [ ! -w /dev/uinput ]; then
    echo
    echo "NOTE: /dev/uinput isn't writable for you yet. Run once, then log out and back in:"
    echo "  sudo install -m644 $SRC/data/70-$PKG-uinput.rules /etc/udev/rules.d/"
    echo "  echo uinput | sudo tee /etc/modules-load.d/$PKG.conf"
    echo "  sudo udevadm control --reload && sudo udevadm trigger --sysname-match=uinput"
fi
case ":$PATH:" in *":$PREFIX/bin:"*) ;; *) echo "(~/.local/bin isn't on your PATH; the app menu entries still work.)" ;; esac
if [ -n "${REGISTERED:-}" ]; then
    # KWin starts its virtual keyboard when a session begins; until then run a copy so it works right away.
    stop_running
    (setsid "$PREFIX/bin/$PKG" --hidden >/dev/null 2>&1 &)
    echo "Registered as Plasma's virtual keyboard (full integration starts at your next login)."
fi
echo "Installed. Open 'KDE-Plasma4TheWin-11-OSK' from the app menu, or run: $PREFIX/bin/$PKG"
