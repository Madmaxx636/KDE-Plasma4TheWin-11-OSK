# Changelog

All notable changes to this project are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## [1.2.0] - 2026-12-20

### Added
- **The keyboard now works on the Plasma lock screen.** KWin hides ordinary windows there, and Qt can't create the "input panel" window KWin allows, so while the screen is locked the keyboard draws itself into one and passes taps back to the keyboard. It follows your *Show the touch keyboard* setting (touch or pen input, or always). Set `OSK_NO_LOCKSCREEN=1` to turn it off. Tested against a real KWin lock screen in a nested session (`make test-lockscreen`); not yet tried on a physical touch screen.

### Fixed
- The first letter typed into a password field on the lock screen was capitalised: the field's request for a capital arrived before it identified itself as a password field.

## [1.1.0] - 2026-12-20

### Added
- **Sway, Hyprland, labwc and other wlroots desktops.** The keyboard now speaks the input-method protocol these compositors use, so it opens when you tap a text field and types é, ö, emoji and other non-US characters straight into the field. Verified against a real Sway session in a container (`make test-sway`). See the README for setup.
- `--type "text"` types text into the running keyboard, for scripts.
- A **hide button** (the down chevron in the top bar) that shrinks the keyboard to a small tab at the bottom centre. Tap the tab, or tap a text field, to bring it back.
- **Accent picker**: hold a letter such as `e` to choose its number or an accented form (è é ê ë ē ę), as on the Windows keyboard. Capitals follow Shift.
- Pressed keys now light up in the theme's accent colour, like Windows.
- **Win+Ctrl+O** shows and hides the keyboard, the same shortcut Windows uses. You can change it in System Settings → Shortcuts.
- A proper application icon, in place of a generic keyboard icon.
- An automated test suite (`make test`, 42 tests) covering typing help and autocorrect, Shift and modifier handling, the Plasma input-method protocol, key maps, layouts, themes, sounds and settings migration. It now runs on every push and before every release.

### Fixed
- **Password fields are now private.** Nothing typed into a password, PIN or hidden-text field is suggested, autocorrected or saved to your learned words, and the first letter is no longer capitalised.
- On a rotated screen the keys were sized from the screen height, so in portrait they came out far too large. Size now follows the shorter side of the screen.
- The Up and Down arrow keys on the Traditional layout were blank without a KDE icon theme; they are now drawn by the keyboard itself.
- Switching keyboard layouts while the keyboard was running kept typing the old layout's letters until it was restarted.

### Changed
- Every icon the keyboard shows (pin, close, back, search, clipboard and so on) is now drawn by the keyboard itself, so nothing goes missing on desktops without KDE's icon theme.
- Settings that only make sense on Plasma (the panel button, the System Settings shortcut) are hidden on other desktops.
- Keyboard layout detection also works on Sway and Hyprland.
- GitHub Actions workflows use current action versions, which removes the Node.js 20 deprecation warnings.

## [1.0.0] - 2026-12-02

The first release: a Windows 11–style touch keyboard for KDE Plasma 6.

### Typing
- Five layouts: Default, Small (floating), Split, Traditional (with Fn keys) and Gamepad.
- Opens by itself when you tap a text field, and closes when you leave it. Choose *When using touch*, *Always* or *Never* in settings, or pick it in System Settings → Keyboard → Virtual Keyboard. Number fields open on the `&123` page.
- Text suggestions in the top bar, autocorrect (press Backspace straight after a correction to undo it), a capital letter at the start of each sentence, and a full stop when you double-tap Space. Uses Hunspell with your system dictionary and learns the words you use.
- Emoji, accented letters and other symbols are typed straight into the text field through Plasma's input-method connection, so they work in terminals too and with non-US keyboard layouts.
- Long-press a key for its number or symbol; double-tap Shift for Caps Lock.

### Panels
- Emoji with categories and search, kaomoji, symbols (punctuation, currency, Latin, geometric, maths, Greek and Cyrillic) and Klipper clipboard history, with recently used items first.
- Handwriting pad that recognises neat printing offline using Tesseract.

### Look and feel
- Twelve themes, including gradients, plus keyboard size, key text size and an option to hide key backgrounds.
- Docked (windows shrink to make room) or floating, dragged by the top bar.
- Eleven key-sound packs generated on your machine, a volume control, and a Custom pack for your own WAV files.
- The Meta key shows your distribution's logo.
- A settings window modelled on Windows' Personalization › Text input page.

### Packages
- `.deb` for Debian 13 and Ubuntu 25.04 or newer, `.rpm` for Fedora, a package and PKGBUILD for Arch Linux, and a source tarball with a per-user `install.sh`.
- Packages install a udev rule so the keyboard can type without extra setup.
