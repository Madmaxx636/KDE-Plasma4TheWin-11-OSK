# Runs inside the container (see `make test-sway`): headless Sway + a GTK text field + the keyboard.
set -u
export XDG_RUNTIME_DIR=/tmp/xdg
mkdir -p $XDG_RUNTIME_DIR
chmod 700 $XDG_RUNTIME_DIR
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 XDG_CURRENT_DESKTOP=sway
export GSK_RENDERER=cairo GDK_BACKEND=wayland QT_QPA_PLATFORM=wayland QT_QUICK_BACKEND=software
echo 'output HEADLESS-1 resolution 1280x800' > /tmp/sway.conf
cp /usr/bin/sway /tmp/sway-bin   # the packaged binary needs a capability rootless containers don't have
/tmp/sway-bin -c /tmp/sway.conf >/tmp/sway.log 2>&1 &
for _ in $(seq 40); do [ -S $XDG_RUNTIME_DIR/wayland-1 ] && break; sleep 0.25; done
export WAYLAND_DISPLAY=wayland-1
cd /w || exit 1
python3 -m osk.main --hidden --input-method >/tmp/osk.log 2>&1 &
sleep 5

ID=io.github.madmaxx636.Plasma4TheWin11OSK
visible() { gdbus call --session --dest $ID --object-path / --method $ID.visible 2>&1 | tr -d '(), '; }
fail=0
check() {
    if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (expected '$3', got '$2')"; fail=1; fi
}

check "keyboard starts hidden" "$(visible)" false
python3 /t/gtk_entry.py /tmp/entry.txt >/dev/null 2>&1 &
sleep 4
check "opens when a text field gets focus" "$(visible)" true
gdbus call --session --dest $ID --object-path / --method $ID.type "héllo 😀" >/dev/null 2>&1
sleep 2
# plain ASCII goes through /dev/uinput, which this compositor can't see; é and the emoji go through the input method
typed=$(tr -d 'hello \n' < /tmp/entry.txt 2>/dev/null)
check "é and an emoji arrive in the field" "$typed" "é😀"
python3 /t/plain.py >/dev/null 2>&1 &
sleep 4
check "hides when focus moves to a window without a text field" "$(visible)" false
echo "--- keyboard log:"
grep -v -E "portal|VDPAU|ffmpeg|qt.qpa" /tmp/osk.log | head -5
exit $fail
