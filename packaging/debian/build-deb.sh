#!/bin/sh
# Builds dist/kde-plasma4thewin-11-osk_<version>_all.deb (Debian 13+, Ubuntu 25.04+, KDE neon).
set -eu
umask 022
cd "$(dirname "$0")/../.."
PKG=kde-plasma4thewin-11-osk
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' osk/appinfo.py)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
chmod 755 "$STAGE"

make clean >/dev/null
make install DESTDIR="$STAGE" PREFIX=/usr
rm -rf build

mkdir -p "$STAGE/DEBIAN" "$STAGE/usr/share/doc/$PKG"
install -m 644 README.md CHANGELOG.md "$STAGE/usr/share/doc/$PKG/"
install -m 644 packaging/debian/copyright "$STAGE/usr/share/doc/$PKG/copyright"
install -m 755 packaging/debian/postinst "$STAGE/DEBIAN/postinst"
SIZE=$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)
sed -e "s/@VERSION@/$VERSION/" -e "s/@SIZE@/$SIZE/" packaging/debian/control.in > "$STAGE/DEBIAN/control"

mkdir -p dist
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "dist/${PKG}_${VERSION}_all.deb"
echo "dist/${PKG}_${VERSION}_all.deb"
