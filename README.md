# KDE-Plasma4TheWin-11-OSK

A Windows 11–style on-screen keyboard for KDE Plasma 6. It opens when you tap a text field, types into whatever app you're using, and comes with emoji, handwriting, spell check and themes.

![The keyboard with text suggestions](docs/screenshots/keyboard.png)

This is an independent project. It isn't affiliated with or endorsed by Microsoft or KDE.

## Features

- **Five layouts** (gear → Keyboard layout):
  - **Default**: big touch keys, numbers by long-press, and an `&123` page with a number pad
  - **Small**: a compact floating keyboard
  - **Split**: two halves at the screen edges for thumb typing
  - **Traditional**: a full PC layout with an Fn key for F1–F12, Home/End and Page Up/Down
  - **Gamepad**: type with a game controller (see below)
- **Opens on text fields**: tap a text box and the keyboard appears; it closes when you leave. Number fields open on the `&123` page.
- **Typing help**: suggestions as you type, autocorrect, a capital letter at the start of each sentence, and a full stop when you double-tap Space. It learns the words you use.
- **Emoji and more**: emoji with search, kaomoji, symbols, and your clipboard history.
- **Handwriting**: write with a pen or finger; neat printing is recognised offline.
- **Your style**: twelve themes, adjustable size and text size, docked or floating, and eleven key-sound packs (or your own sounds).
- **Windows-style details**: pressed keys light up, hold a letter for accents (é, ñ, ü…) and its number, and a hide button collapses the keyboard to a small tab.
- **Fits in**: the Meta key shows your distribution's logo, and it never steals focus from the app you're typing in.

## Screenshots

| | |
|---|---|
| **Emoji** ![Emoji panel](docs/screenshots/emoji.png) | **Kaomoji** ![Kaomoji panel](docs/screenshots/kaomoji.png) |
| **Symbols** ![Symbols panel](docs/screenshots/symbols.png) | **Handwriting** ![Handwriting pad](docs/screenshots/handwriting.png) |
| **Traditional layout, light theme** ![Traditional layout](docs/screenshots/traditional-light.png) | **Split layout** ![Split layout](docs/screenshots/split.png) |
| **Small floating layout** ![Small layout](docs/screenshots/small.png) | **Gamepad layout** ![Gamepad layout](docs/screenshots/gamepad.png) |
| **Sunset theme** ![Sunset theme](docs/screenshots/theme-sunset.png) | **Sky theme** ![Sky theme](docs/screenshots/theme-sky.png) |

**Settings**

![Settings window](docs/screenshots/settings.png)

## Requirements

**KDE Plasma 6** on Wayland (Debian 13, Ubuntu/Kubuntu 25.04, KDE neon, Fedora 40, Arch Linux, openSUSE Tumbleweed, or newer) is the fully supported setup.

It also works on **Sway, Hyprland, labwc and other wlroots desktops** (see below). On X11 it runs but can't reserve screen space or open on text fields. On GNOME it isn't usable: GNOME can't keep a window from taking focus, and it has its own built-in keyboard.

## Install

Download the package for your distribution from the [latest release](https://github.com/Madmaxx636/KDE-Plasma4TheWin-11-OSK/releases/latest).

**Debian, Ubuntu, Kubuntu, KDE neon**
```sh
sudo apt install ./kde-plasma4thewin-11-osk_*_all.deb
```

**Fedora**
```sh
sudo dnf install ./kde-plasma4thewin-11-osk-*.noarch.rpm
```

**Arch Linux**
```sh
sudo pacman -U kde-plasma4thewin-11-osk-*-any.pkg.tar.zst
```
Or build it from [`packaging/arch/PKGBUILD`](packaging/arch/PKGBUILD) with `makepkg -si`.

**Any other distribution (from source, for your user only)**
```sh
tar xf kde-plasma4thewin-11-osk-*.tar.gz && cd kde-plasma4thewin-11-osk-*/
./install.sh            # ./install.sh --uninstall to remove it
```
Install the dependencies listed in [`packaging/arch/PKGBUILD`](packaging/arch/PKGBUILD) with your package manager first. `install.sh` explains the one-time step if your account can't access `/dev/uinput` yet. To install system-wide instead, run `sudo make install PREFIX=/usr`.

After installing, log out and back in once, so the access rule for `/dev/uinput` takes effect.

## Getting started

1. Open **KDE-Plasma4TheWin-11-OSK** from the app menu. Tapping that entry again hides it.
2. To have it open whenever you tap a text field, open **Touch Keyboard Settings**, then set *Show the touch keyboard* to **When using touch**. Choosing it in System Settings → Keyboard → Virtual Keyboard does the same.
3. Optional: in settings, click *Show touch keyboard icon in panel* for a toggle button on your panel.

Command line: `kde-plasma4thewin-11-osk [--show | --hide | --toggle | --settings | --hidden | --version]`. Bind `kde-plasma4thewin-11-osk --toggle` to a shortcut in System Settings → Shortcuts if you like.

Apps need Wayland text-input support to open the keyboard automatically, which Qt, GTK, Firefox and most native apps have. Chromium and Electron apps need the `--enable-wayland-ime` flag.

### Sway, Hyprland, labwc and other wlroots desktops

Typing works out of the box once your user can write to `/dev/uinput` (the packages set this up; log out and in once). To also open the keyboard when you tap a text field, start it with your compositor and turn the option on:

```sh
# Sway (~/.config/sway/config)
exec kde-plasma4thewin-11-osk --hidden --input-method
bindsym $mod+Ctrl+o exec kde-plasma4thewin-11-osk --toggle

# Hyprland (~/.config/hypr/hyprland.conf)
exec-once = kde-plasma4thewin-11-osk --hidden --input-method
bind = SUPER CTRL, O, exec, kde-plasma4thewin-11-osk --toggle
```

`--input-method` is remembered, and you can switch it off again under *Show the touch keyboard* in settings. This needs a compositor with `zwp_input_method_v2`; only one input method can run per seat, so stop other on-screen keyboards or IMEs (squeekboard, fcitx5…) first.

## Spelling dictionaries and updates

**Dictionaries.** Spell check and suggestions use Hunspell. If your distribution has no dictionary for your language, the keyboard downloads one by itself (about 1 to 2 MB) and starts using it. Choose a different language under *Settings → Typing → Spelling language*. Files come from a pinned commit of [wooorm/dictionaries](https://github.com/wooorm/dictionaries); each language keeps its own upstream licence, and a file is rejected unless its SHA-256 matches `data/dictionaries.json`. `kde-plasma4thewin-11-osk --download-dictionary de` fetches one by hand.

**Updates.** The keyboard updates itself quietly: no password, no prompts, no notifications. It looks for a newer release once a day and keeps the download in your own folder (`~/.local/share/kde-plasma4thewin-11-osk/updates`), so it needs no root and never changes system files. The new version starts the next time the keyboard does. Your package manager keeps working: whichever copy is newer runs.

What protects an unattended update: release checksums must be signed with the project's Ed25519 key (built into the app), the download must match, the archive is unpacked defensively, the new version must start before it is switched in, and a version that never reached a working window is skipped afterwards. What it can't protect against is a leak of the project's signing key.

To turn it off: *Settings → Updates*, or set `OSK_NO_UPDATE=1`. Distributions can ship an empty `NO_UPDATE` file next to the `osk` folder, and `OSK_OFFLINE=1` stops every background download. `kde-plasma4thewin-11-osk --update` checks right now.

## Tips

| Action | How |
|---|---|
| Caps Lock | Double-tap Shift |
| Number, or accents like é | Hold the letter, then tap your choice |
| Hide the keyboard | The down-chevron in the top bar; tap the tab to bring it back |
| Ctrl/Alt/Meta shortcuts | Tap the modifier, then the key |
| Undo an autocorrection | Press Backspace straight after it |
| Back to the keys from the emoji panel | Tap the dimmed keyboard |
| Search emoji | Tap *Search emoji* and type on the keyboard below |

### Gamepad layout

| Button | Action |
|---|---|
| Stick / D-pad | Move the highlighted key |
| A | Press the highlighted key |
| B | Hide the keyboard |
| X / Y | Backspace / Space |
| LB / RB | Cursor left / right |
| LT | Switch to `&123` |
| Start / View | Enter / emoji panel |
| L3 / R3 | Shift |

Controllers are read without grabbing them, so a game in the background still gets the input.

### Custom key sounds

Pick **Custom** under Sounds, then put WAV files in `~/.config/kde-plasma4thewin-11-osk/sounds/custom/`: `key.wav` (required), and optionally `space.wav`, `backspace.wav`, `enter.wav` and `modifier.wav`. Missing files fall back to `key.wav`.

## How it works

- **Typing:** keys are typed through a virtual keyboard on `/dev/uinput`. The packages install a udev rule that gives the logged-in user access.
- **Docking and focus:** the keyboard is a layer-shell surface, so it docks like a panel, reserves screen space, and never takes focus.
- **Graphics:** on a laptop with an NVIDIA chip next to Intel or AMD graphics, the keyboard uses the built-in graphics only, and skips the video hardware check its sound library would make, so it doesn't hold the NVIDIA chip open. Set `OSK_ALLOW_NVIDIA=1` to turn this off.
- **Opening on text fields:** Plasma launches the keyboard as its input method and tells it when a text field gains or loses focus. Emoji and accented letters are committed straight into the field through that connection. Without it, they're pasted through Klipper.
- **Spelling and handwriting:** spelling uses Hunspell with your system dictionary, and handwriting uses Tesseract. Both run offline.
- **Your data:** settings, learned words and recently used emoji are kept in `~/.config/kde-plasma4thewin-11-osk/`.

## Limitations

- Key labels follow the US layout. With another layout active, letters are typed correctly when the keyboard opens on text fields, but the labels don't change.
- There's no grammar checking. Apps with their own checker (LibreOffice, Firefox, KDE apps) still underline mistakes.
- On Sway, if the only window with a text field closes and nothing else has focus, Sway doesn't tell input methods the field is gone, so the keyboard stays up. Use the hide button.
- Handwriting recognition is built for printed text, so joined-up cursive often isn't recognised.
- Lock screen: KDE's own keyboards don't appear there ([bug 467209](https://bugs.kde.org/show_bug.cgi?id=467209)), so this keyboard draws itself in the one window type KWin allows. It was tested on a real KWin lock screen in a nested session, but not yet on a physical touch screen. Set `OSK_NO_LOCKSCREEN=1` to turn it off. It appears only when *Show the touch keyboard* allows it.
- Voice typing and GIF search from Windows aren't included.

## Building packages

```sh
make check                          # validate Python, desktop and AppStream files
packaging/debian/build-deb.sh       # .deb
packaging/rpm/build-rpm.sh          # .rpm (inside Fedora)
packaging/arch/build-arch.sh        # Arch package (inside Arch, as a normal user)
make test                           # unit tests (no display needed)
make test-sway                      # integration test against headless Sway in a container
make test-lockscreen                # locks a nested KWin and checks the keyboard shows (needs kwin_wayland and spectacle)
tools/make-dictionary-manifest.py   # re-pin the downloadable dictionaries to a newer upstream commit
make dist                           # source tarball
```

Pushing a `v*` tag builds every package and publishes a release with SHA-256 checksums (see `.github/workflows/release.yml`).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
