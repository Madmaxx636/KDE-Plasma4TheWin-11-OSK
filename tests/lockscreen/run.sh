#!/bin/sh
# Locks a throwaway nested KWin and checks whether the keyboard shows on its lock screen.
# Safe: everything happens inside a private session bus and a virtual KWin; your real session is untouched.
#
#   tests/lockscreen/run.sh [output-dir]      (default: a new temp dir; prints where it is)
#   OSK_TEST_TAP=x,y                           where to tap (default 303,265: the Q key); needs the default layout
#   QT_LOGGING_RULES='kwin_*.debug=true' ...   adds KWin's own debug output to $OUT/kwin.log
#
# Needs: kwin_wayland, kscreenlocker (greeter), qdbus6, spectacle, python3 with PyQt6.
set -u
SRC=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-$(mktemp -d /tmp/osk-lock-XXXXXX)}
mkdir -p "$OUT/config/kde-plasma4thewin-11-osk"
printf '[General]\nshowMode=always\nsound=false\n' > "$OUT/config/kde-plasma4thewin-11-osk/kde-plasma4thewin-11-osk.conf"

cat > "$OUT/list.js" <<'EOF'
var out = [];
workspace.windowList().forEach(function (w) {
    out.push((w.caption || "?") + " | class=" + w.resourceClass + " | inputMethod=" + w.inputMethod + " | " +
             Math.round(w.frameGeometry.x) + "," + Math.round(w.frameGeometry.y) + " " +
             Math.round(w.frameGeometry.width) + "x" + Math.round(w.frameGeometry.height) + " | hidden=" + w.hidden);
});
print("WINDOWS>> " + out.join("  ##  "));
EOF

cat > "$OUT/app.sh" <<EOF
#!/bin/sh
export XDG_CONFIG_HOME=$OUT/config OSK_DEBUG=1 OSK_TEST_TAP=${OSK_TEST_TAP:-303,265}
cd $SRC
exec python3 -m osk.main --input-method > $OUT/app.log 2>&1
EOF

cat > "$OUT/client.sh" <<EOF
#!/bin/sh
ID=io.github.madmaxx636.Plasma4TheWin11OSK
log() { echo "\$@" >> $OUT/result.log; }
: > $OUT/result.log
sleep 6
log "locking: \$(qdbus6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.Lock 2>&1)"
sleep 8
for prop in available enabled active visible activeClientSupportsTextInput; do
log "KWin VirtualKeyboard.\$prop = \$(qdbus6 org.kde.KWin /VirtualKeyboard org.kde.kwin.VirtualKeyboard.\$prop 2>&1)"
done
log "locked: \$(qdbus6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.GetActive 2>&1)"
qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript $OUT/list.js listwin >/dev/null 2>&1
qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.start >/dev/null 2>&1
sleep 1
spectacle -b -n -f -o $OUT/locked.png >/dev/null 2>&1
log "screenshot: $OUT/locked.png"
sleep 4
log "unlock: \$(qdbus6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.SetActive false 2>&1)"
sleep 3
log "locked after unlock: \$(qdbus6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.GetActive 2>&1)"
EOF
chmod +x "$OUT/app.sh" "$OUT/client.sh"

cd "$OUT" && timeout 100 dbus-run-session -- kwin_wayland --virtual --socket "osk-lock-$$" --width 1280 --height 800 \
    --inputmethod "$OUT/app.sh" --exit-with-session "$OUT/client.sh" > "$OUT/kwin.log" 2>&1
echo "output dir: $OUT"
cat "$OUT/result.log"
echo "--- windows KWin knows:"
grep -a "WINDOWS>>" "$OUT/kwin.log" | sed 's/.*WINDOWS>> //; s/  ##  /\n/g; s/^/    /'
echo "--- keyboard log:"
grep -E "^(panel|sync)" "$OUT/app.log" | sed 's/^/    /'

echo "--- checks:"
fail=0
check() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (expected '$3', got '$2')"; fail=1; fi; }
check "screen is locked" "$(grep '^locked: ' "$OUT/result.log" | head -1 | cut -d' ' -f2)" true
check "KWin shows the keyboard panel" "$(grep 'VirtualKeyboard.visible' "$OUT/result.log" | sed 's/.*= //')" true
check "a tap on the panel types a key" "$(grep -c "^typeText 'q'" "$OUT/app.log" | sed 's/^[1-9].*/yes/;s/^0$/no/')" yes
exit $fail
