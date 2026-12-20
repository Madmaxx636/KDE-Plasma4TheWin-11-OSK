Name:           kde-plasma4thewin-11-osk
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Windows 11-style on-screen keyboard for KDE Plasma
License:        GPL-3.0-or-later
URL:            https://github.com/Madmaxx636/KDE-Plasma4TheWin-11-OSK
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch

BuildRequires:  make
BuildRequires:  systemd-rpm-macros

Requires:       python3
Requires:       python3-pyqt6
Requires:       qt6-qtdeclarative
Requires:       qt6-qtmultimedia
Requires:       kf6-kirigami
Requires:       layer-shell-qt
Recommends:     hunspell
Recommends:     hunspell-en-US
Recommends:     words
Recommends:     tesseract
Recommends:     tesseract-langpack-eng
Recommends:     google-noto-color-emoji-fonts
Recommends:     plasma-desktop
Recommends:     kf6-kconfig
Recommends:     libnotify

%description
A touch keyboard for KDE Plasma 6 laid out and styled after the Windows 11
touch keyboard. It opens when you tap a text field and types into whatever
app you are using. Includes Default, Small, Split, Traditional and Gamepad
layouts; emoji, kaomoji, symbols and clipboard history; text suggestions and
autocorrect; offline handwriting recognition; themes and key sounds.

%prep
%autosetup

%build
# nothing to compile

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix} \
    UDEVRULESDIR=%{_udevrulesdir} MODULESLOADDIR=%{_modulesloaddir}

%post
modprobe uinput >/dev/null 2>&1 || :
%udev_rules_update
udevadm trigger --sysname-match=uinput >/dev/null 2>&1 || :

%postun
%udev_rules_update

%files
%license LICENSE
%doc README.md CHANGELOG.md
%{_bindir}/%{name}
%{_datadir}/%{name}/
%{_datadir}/applications/io.github.madmaxx636.Plasma4TheWin11OSK.desktop
%{_datadir}/applications/io.github.madmaxx636.Plasma4TheWin11OSK.Settings.desktop
%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg
%{_datadir}/kglobalaccel/io.github.madmaxx636.Plasma4TheWin11OSK.desktop
%{_metainfodir}/io.github.madmaxx636.Plasma4TheWin11OSK.metainfo.xml
%{_udevrulesdir}/70-%{name}-uinput.rules
%{_modulesloaddir}/%{name}.conf

%changelog
* Wed Dec 02 2026 Madmaxx636 <Madmaxx636@users.noreply.github.com> - 1.0.0-1
- First release
