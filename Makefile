# KDE-Plasma4TheWin-11-OSK
#
#   make install                        system-wide into /usr/local (needs root)
#   make install PREFIX=/usr DESTDIR=…  for distribution packages
#   make install PREFIX=~/.local INSTALL_SYSTEM=no   for the current user only (see install.sh)
#   make check                          compile Python, validate desktop and AppStream files
#   make dist                           source tarball in dist/

PKG      := kde-plasma4thewin-11-osk
APPID    := io.github.madmaxx636.Plasma4TheWin11OSK
VERSION  := $(shell sed -n 's/^VERSION = "\(.*\)"/\1/p' osk/appinfo.py)

PREFIX         ?= /usr/local
DESTDIR        ?=
BINDIR         ?= $(PREFIX)/bin
DATAROOTDIR    ?= $(PREFIX)/share
DATADIR        ?= $(DATAROOTDIR)/$(PKG)
APPSDIR        ?= $(DATAROOTDIR)/applications
ICONDIR        ?= $(DATAROOTDIR)/icons/hicolor/scalable/apps
ACCELDIR       ?= $(DATAROOTDIR)/kglobalaccel
METAINFODIR    ?= $(DATAROOTDIR)/metainfo
# udev and modules-load only read /usr/lib and /etc, whatever PREFIX is
UDEVRULESDIR   ?= /usr/lib/udev/rules.d
MODULESLOADDIR ?= /usr/lib/modules-load.d
INSTALL_SYSTEM ?= yes

BUILD := build

.PHONY: all build install uninstall check test test-sway test-lockscreen dist clean

all: build

build: $(BUILD)/$(PKG) $(BUILD)/$(APPID).desktop $(BUILD)/$(APPID).Settings.desktop $(BUILD)/$(APPID).metainfo.xml

$(BUILD)/$(PKG): data/launcher.in osk/appinfo.py
	mkdir -p $(BUILD)
	sed 's|@DATADIR@|$(DATADIR)|g' $< > $@
	chmod 755 $@

$(BUILD)/$(APPID).desktop: data/app.desktop.in
	mkdir -p $(BUILD)
	sed 's|@BINDIR@|$(BINDIR)|g' $< > $@

$(BUILD)/$(APPID).Settings.desktop: data/settings.desktop.in
	mkdir -p $(BUILD)
	sed 's|@BINDIR@|$(BINDIR)|g' $< > $@

$(BUILD)/$(APPID).metainfo.xml: data/metainfo.xml.in osk/appinfo.py
	mkdir -p $(BUILD)
	sed 's|@VERSION@|$(VERSION)|g' $< > $@

install: build
	install -d $(DESTDIR)$(DATADIR)/osk/qml $(DESTDIR)$(BINDIR) $(DESTDIR)$(APPSDIR)
	install -m 644 osk/*.py $(DESTDIR)$(DATADIR)/osk/
	install -m 644 osk/qml/*.qml osk/qml/*.js $(DESTDIR)$(DATADIR)/osk/qml/
	install -m 644 data/dictionaries.json $(DESTDIR)$(DATADIR)/dictionaries.json
	install -m 755 $(BUILD)/$(PKG) $(DESTDIR)$(BINDIR)/$(PKG)
	install -m 644 $(BUILD)/$(APPID).desktop $(BUILD)/$(APPID).Settings.desktop $(DESTDIR)$(APPSDIR)/
	install -d $(DESTDIR)$(ICONDIR) $(DESTDIR)$(ACCELDIR)
	install -m 644 data/icons/$(PKG).svg $(DESTDIR)$(ICONDIR)/
	install -m 644 $(BUILD)/$(APPID).desktop $(DESTDIR)$(ACCELDIR)/   # lets Plasma register the Meta+Ctrl+O shortcut
ifeq ($(INSTALL_SYSTEM),yes)
	install -d $(DESTDIR)$(METAINFODIR) $(DESTDIR)$(UDEVRULESDIR) $(DESTDIR)$(MODULESLOADDIR)
	install -m 644 $(BUILD)/$(APPID).metainfo.xml $(DESTDIR)$(METAINFODIR)/
	install -m 644 data/70-$(PKG)-uinput.rules $(DESTDIR)$(UDEVRULESDIR)/
	install -m 644 data/modules-load.conf $(DESTDIR)$(MODULESLOADDIR)/$(PKG).conf
endif

uninstall:
	rm -rf $(DESTDIR)$(DATADIR)
	rm -f $(DESTDIR)$(BINDIR)/$(PKG)
	rm -f $(DESTDIR)$(APPSDIR)/$(APPID).desktop $(DESTDIR)$(APPSDIR)/$(APPID).Settings.desktop
	rm -f $(DESTDIR)$(ICONDIR)/$(PKG).svg $(DESTDIR)$(ACCELDIR)/$(APPID).desktop
ifeq ($(INSTALL_SYSTEM),yes)
	rm -f $(DESTDIR)$(METAINFODIR)/$(APPID).metainfo.xml
	rm -f $(DESTDIR)$(UDEVRULESDIR)/70-$(PKG)-uinput.rules $(DESTDIR)$(MODULESLOADDIR)/$(PKG).conf
endif

test:
	python3 -m unittest discover -s tests -t . -v

# Real-compositor test: headless Sway in a container (needs podman, or CONTAINER=docker, and /dev/uinput)
test-sway:
	$${CONTAINER:-podman} build -q -t osk-sway tests/sway
	$${CONTAINER:-podman} run --rm --device /dev/uinput -v "$(CURDIR):/w:ro" -v "$(CURDIR)/tests/sway:/t:ro" \
	    osk-sway dbus-run-session -- bash /t/run.sh

# Locks a throwaway nested KWin and checks the keyboard appears and takes a tap (see tests/lockscreen/run.sh)
test-lockscreen:
	tests/lockscreen/run.sh

check: build test
	python3 -m py_compile osk/*.py
	desktop-file-validate $(BUILD)/$(APPID).desktop $(BUILD)/$(APPID).Settings.desktop
	appstreamcli validate --no-net --explain $(BUILD)/$(APPID).metainfo.xml
	@if command -v qmllint >/dev/null 2>&1 || [ -x /usr/lib/qt6/bin/qmllint ]; then \
	    QL=$$(command -v qmllint || echo /usr/lib/qt6/bin/qmllint); \
	    cd osk/qml && $$QL -I . *.qml >/dev/null 2>&1 || echo "qmllint reported warnings (informational)"; \
	fi

dist:
	mkdir -p dist
	git archive --format=tar --prefix=$(PKG)-$(VERSION)/ HEAD | gzip -n > dist/$(PKG)-$(VERSION).tar.gz

clean:
	rm -rf $(BUILD) dist
