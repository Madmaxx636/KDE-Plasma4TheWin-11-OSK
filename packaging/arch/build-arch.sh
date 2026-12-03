#!/bin/sh
# Builds dist/kde-plasma4thewin-11-osk-<version>-1-any.pkg.tar.zst from the working tree
# (run inside Arch as a normal user; needs base-devel). The PKGBUILD itself builds from the
# release tag, which is what the AUR uses; here the source is swapped for a local tarball.
set -eu
umask 022
cd "$(dirname "$0")/../.."
PKG=kde-plasma4thewin-11-osk
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' osk/appinfo.py)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p dist
tar --exclude=.git --exclude=dist --exclude=build --exclude=__pycache__ \
    --transform "s,^\.,$PKG," -czf "$WORK/$PKG-$VERSION.tar.gz" .
sed -e "s/^pkgver=.*/pkgver=$VERSION/" \
    -e "s|^source=.*|source=(\"$PKG-$VERSION.tar.gz\")|" \
    -e "s/^makedepends=.*/makedepends=('make')/" \
    packaging/arch/PKGBUILD > "$WORK/PKGBUILD"
cp packaging/arch/$PKG.install "$WORK/"
(cd "$WORK" && makepkg --nodeps --force --noconfirm)
cp "$WORK"/*.pkg.tar.zst dist/
ls dist/*.pkg.tar.zst
