#!/bin/sh
# Builds dist/kde-plasma4thewin-11-osk-<version>-1.<dist>.noarch.rpm (Fedora 40+; run inside Fedora).
# Needs: rpm-build make git systemd-rpm-macros
set -eu
umask 022
cd "$(dirname "$0")/../.."
PKG=kde-plasma4thewin-11-osk
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' osk/appinfo.py)
TOP=$(mktemp -d)
trap 'rm -rf "$TOP"' EXIT
mkdir -p "$TOP/SOURCES" "$TOP/SPECS" dist

# source tarball from the working tree (so local, uncommitted changes are packaged too)
tar --exclude=.git --exclude=dist --exclude=build --exclude=__pycache__ \
    --transform "s,^\.,$PKG-$VERSION," -czf "$TOP/SOURCES/$PKG-$VERSION.tar.gz" .
sed "s/@VERSION@/$VERSION/" packaging/rpm/$PKG.spec > "$TOP/SPECS/$PKG.spec"
rpmbuild --define "_topdir $TOP" -bb "$TOP/SPECS/$PKG.spec"
cp "$TOP"/RPMS/noarch/*.rpm dist/
ls dist/*.rpm
