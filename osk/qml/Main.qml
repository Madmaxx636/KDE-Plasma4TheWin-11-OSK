import QtQuick
import QtQuick.Window
import QtMultimedia
import QtQml
import org.kde.kirigami as Kirigami
import "layouts.js" as L
import "themes.js" as T

Window {
    id: win
    visible: false
    color: "transparent"
    title: "On-screen keyboard"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowStaysOnTopHint

    // ---- settings ----
    property bool ready: false
    property string layoutName: osk.setting("layout", "touch")    // touch | small | split | full | gamepad
    property real sizeScale: osk.setting("scale", 1.0)
    property bool docked: osk.setting("docked", true)
    property string themeId: osk.setting("theme", "dark")
    property bool keyBackground: osk.setting("keyBackground", true)
    property string textSize: osk.setting("textSize", "medium")
    property string inputMode: osk.setting("inputMode", "keys")  // keys | handwriting
    property int floatX: osk.setting("floatX", 200)
    property int floatY: osk.setting("floatY", 40)
    property bool soundOn: osk.setting("sound", true)
    property string soundPack: osk.setting("soundPack", "soft")
    property real soundVolume: osk.setting("soundVolume", 0.6)
    property string metaKey: osk.setting("metaKey", "distro")     // distro | kde | super | meta
    property bool assistSuggest: osk.setting("assistSuggest", true)
    property bool assistAutocorrect: osk.setting("assistAutocorrect", true)
    property bool assistCaps: osk.setting("assistCaps", true)
    property bool assistPeriod: osk.setting("assistPeriod", true)
    property bool capsDoubleTap: osk.setting("capsDoubleTap", true)

    // ---- keyboard state ----
    property int mods: 0            // one-shot modifiers: 1 Shift, 2 Ctrl, 4 Alt, 8 Meta
    property bool caps: false
    property bool fn: false
    property bool symbolsMode: false
    property string view: "keys"    // keys | panel | sizetheme | sounds
    property string menu: ""        // "" | main | layout | more
    property var accentOwner: null  // the key whose accent picker is open
    property bool collapsed: false  // hidden down to a small tab at the bottom centre
    property bool searching: false
    property string searchText: ""
    property double lastShiftTap: 0
    property var swallowed: ({})
    property int focusRow: 1
    property int focusCol: 1

    property bool autoShiftPending: false   // Shift turned on by the keyboard for a new sentence
    readonly property bool shiftLatched: (mods & 1) !== 0
    // Modifiers sent with Enter, Backspace, arrows…: the automatic sentence Shift is for letters only,
    // otherwise Enter after "Hello. " would be Shift+Enter (a new line instead of sending in chat apps).
    readonly property int passMods: autoShiftPending ? (mods & ~1) : mods
    readonly property bool upper: caps !== shiftLatched
    readonly property var theme: T.byId(themeId)
    readonly property real textScale: textSize === "small" ? 0.85 : textSize === "large" ? 1.18 : 1.0

    // ---- layout + geometry ----
    readonly property bool isSmall: layoutName === "small"
    readonly property bool isFull: layoutName === "full"
    readonly property bool gamepadActive: layoutName === "gamepad" && inputMode === "keys"
    readonly property bool effDocked: docked && !isSmall
    readonly property var layout: isFull ? L.full
                                : isSmall ? (symbolsMode ? L.smallSymbols : L.small)
                                : layoutName === "split" ? (symbolsMode ? L.symbols : L.split)
                                : layoutName === "gamepad" ? (symbolsMode ? L.gamepadSymbols : L.gamepad)
                                : (symbolsMode ? L.symbols : L.touch)
    readonly property real keyH: Math.round(Math.min(Screen.width, Screen.height) * (isFull ? 0.06 : isSmall ? 0.052 : 0.07) * sizeScale)
    readonly property real gap: Math.max(3, Math.round(keyH * 0.07))
    readonly property real radius: Math.round(keyH * 0.08)
    readonly property real barH: Math.round(keyH * (isSmall ? 0.6 : 0.5))
    readonly property real sidePad: Math.round(keyH * 0.25)
    readonly property real avail: Screen.width - 2 * sidePad
    readonly property real keyboardW: isFull ? Math.min(avail, keyH * 1.25 * 15.5)
                                    : isSmall ? keyH * 1.05 * 10
                                    : layout.split ? avail
                                    : Math.min(avail, keyH * 1.2 * 13)
    readonly property real unitW: layout.split ? keyH * 1.15 : keyboardW / layout.units
    readonly property real splitGap: layout.split ? keyboardW - layout.units * unitW : 0
    readonly property real rowsH: layout.rows.length * keyH + sidePad * 0.5
    readonly property real keysH: inputMode === "handwriting" ? Math.round(keyH * 2.6) : rowsH
    readonly property real fullH: Math.max(keysH, 4 * keyH + sidePad * 0.5)
    readonly property real peekH: Math.round(keyH * 1.4)
    readonly property real searchH: Math.round(keyH * 1.1)
    readonly property real panelH: view !== "panel" ? 0 : (searching ? searchH : fullH - peekH)
    readonly property real contentH: view === "panel" ? (searching ? keysH : peekH)
                                   : (view === "sizetheme" || view === "sounds") ? Math.max(fullH, keyH * 4.6) : keysH

    readonly property real pillW: Math.round(keyH * 2.4)
    readonly property real pillH: Math.round(barH * 1.2)
    width: collapsed ? pillW : (effDocked ? Screen.width : keyboardW + 2 * sidePad)
    height: collapsed ? pillH : barH + panelH + contentH

    function place() {
        if (!ready)
            return;
        if (!effDocked) {
            floatX = Math.max(0, Math.min(Screen.width - width, floatX));
            floatY = Math.max(0, Math.min(Screen.height - height, floatY));
        }
        if (collapsed)
            osk.placeWindow(false, height, Math.round((Screen.width - width) / 2), 0);
        else
            osk.placeWindow(effDocked, height, floatX, floatY);
    }
    function collapse() {
        openView("keys");
        collapsed = true;
    }
    onCollapsedChanged: place()
    onReadyChanged: place()
    onHeightChanged: place()
    onEffDockedChanged: place()
    onWidthChanged: place()
    onVisibleChanged: {
        menu = "";
        if (!visible) {
            autoShown = false;
            collapsed = false;
        }
        updateGamepad();
    }
    onGamepadActiveChanged: updateGamepad()
    onLayoutChanged: clampFocus()

    function save(key, value) { osk.setSetting(key, value); }
    function set(prop, key, value) { win[prop] = value; save(key, value); }

    // ---- actions used by keys ----
    function isLetter(spec) {
        return spec.c !== undefined && spec.c.length === 1 && spec.c.toLowerCase() !== spec.c.toUpperCase();
    }
    function charFor(spec) {
        if (isLetter(spec))
            return upper ? spec.c.toUpperCase() : spec.c;
        return shiftLatched && spec.s ? spec.s : spec.c;
    }
    function activate(spec) {
        if (spec.c !== undefined)
            typeChar(charFor(spec));
        else if (spec.mod !== undefined)
            modTapped(spec.mod);
        else if (spec.cmd)
            command(spec.cmd);
        else if (spec.k) {
            const k = fn && spec.fk ? spec.fk : spec.k, m = passMods;
            keyDown(k, m);
            keyUp(k, m);
        }
    }
    function typeChar(ch) {
        if (searching) {
            searchText += ch;
            return;
        }
        osk.typeText(ch, mods & ~1);
        mods = 0;
        autoShiftPending = false;
    }
    function keyDown(name, m) {
        if (searching) {
            swallowed[name] = true;
            if (name === "BACKSPACE")
                searchText = searchText.slice(0, -1);
            else if (name === "SPACE")
                searchText += " ";
            else if (name === "ENTER" || name === "ESC")
                searching = false;
            return;
        }
        osk.pressKey(name, m);
    }
    function keyUp(name, m) {
        if (swallowed[name]) {
            delete swallowed[name];
            return;
        }
        osk.releaseKey(name, m);
        // keep a Shift the keyboard just turned on for the next sentence (Space/Enter trigger it)
        mods = autoShiftPending && !caps ? 1 : 0;
    }
    function modTapped(m) {
        if (m === 1) {
            autoShiftPending = false;
            const now = Date.now();
            if (caps) {
                caps = false;
                mods &= ~1;
            } else if (shiftLatched && now - lastShiftTap < 450 && !isFull && capsDoubleTap) {
                caps = true;         // double-tap Shift = caps lock, like Windows
                mods &= ~1;
            } else {
                mods ^= 1;
            }
            lastShiftTap = now;
        } else {
            mods ^= m;
        }
    }
    function command(c) {
        menu = "";
        if (c === "symbols") symbolsMode = true;
        else if (c === "abc") symbolsMode = false;
        else if (c === "caps") caps = !caps;
        else if (c === "fn") fn = !fn;
        else if (c === "emoji") openView(view === "panel" ? "keys" : "panel");
        else if (c === "settings") menu = "main";
    }
    function openView(v) {
        searching = false;
        searchText = "";
        menu = "";
        view = v;
    }
    function insert(text, kind) {
        osk.typeText(text, 0);
        if (kind)
            osk.addRecent(kind, text);
    }
    function openSettings() {
        menu = "";
        settingsWindow.show();
        settingsWindow.raise();
        settingsWindow.requestActivate();
    }
    SettingsWindow {
        id: settingsWindow
        kb: win
        onVisibleChanged: osk.setSettingsOpen(visible)
    }

    // ---- opening on text fields (Plasma input method) ----
    property bool autoShown: false       // opened by a text field, so close again when it loses focus
    property bool autoSymbols: false
    Timer {
        id: autoHide
        interval: 400                    // focus often hops between fields; don't flicker
        onTriggered: {
            if (win.autoSymbols)
                win.symbolsMode = false;
            win.autoSymbols = false;
            if (win.autoShown && win.view === "keys" && win.menu === "") {
                win.autoShown = false;
                win.visible = false;
            }
        }
    }
    Connections {
        target: osk
        function onImActivated() {
            autoHide.stop();
            if (win.collapsed && osk.showMode !== "never")
                win.collapsed = false;      // tapping a text field brings it back
            if (osk.showMode === "never" || (osk.showMode === "touch" && !osk.kwinWouldShow()))
                return;
            if (!win.visible) {
                win.openView("keys");
                win.autoShown = true;
                win.visible = true;
            }
        }
        function onImDeactivated() { autoHide.restart(); }
        function onAutoShift() {
            if (!win.caps && (win.mods & 1) === 0) {
                win.mods |= 1;          // capitalise the next letter, like Windows
                win.autoShiftPending = true;
            }
        }
        function onImPurpose(purpose) {
            // number, digit and phone fields open on the &123 page, like Windows
            if ((purpose === 2 || purpose === 3 || purpose === 4) && !win.symbolsMode) {
                win.symbolsMode = true;
                win.autoSymbols = true;
            }
        }
    }

    function chooseLayout(name) {
        symbolsMode = false;
        fn = false;
        set("inputMode", "inputMode", "keys");
        set("layoutName", "layout", name);
        openView("keys");
    }

    // ---- key sounds ----
    readonly property var soundSet: osk.soundFiles(soundPack)        // {kind: [file URLs]}
    readonly property var soundList: {
        const out = [];
        for (const kind in soundSet)
            for (const url of soundSet[kind])
                out.push({ kind: kind, url: url });
        return out;
    }
    property var soundFx: ({})
    property int soundTurn: 0
    function click(kind, force) {
        if (!soundOn && !force)
            return;
        const list = soundFx[kind] && soundFx[kind].length ? soundFx[kind] : soundFx["key"];
        if (!list || !list.length)
            return;
        const fx = list[soundTurn++ % list.length];
        fx.volume = soundVolume;
        fx.play();
    }
    Instantiator {
        model: win.soundList
        onObjectAdded: (index, fx) => {
            const all = win.soundFx;
            (all[fx.kind] = all[fx.kind] || []).push(fx);
        }
        onObjectRemoved: (index, fx) => {
            const list = win.soundFx[fx.kind] || [];
            const i = list.indexOf(fx);
            if (i >= 0)
                list.splice(i, 1);
        }
        delegate: SoundEffect {
            required property var modelData
            readonly property string kind: modelData.kind
            source: modelData.url
        }
    }

    // ---- gamepad navigation ----
    function updateGamepad() { osk.setGamepadEnabled(visible && gamepadActive); }
    function keyWidth(spec) { return spec.spacer ? splitGap / unitW : (spec.gap !== undefined ? spec.gap : (spec.w || 1)); }
    function focusable(spec) { return !spec.spacer && spec.gap === undefined; }
    function centerOf(r, c) {
        let x = 0;
        const row = layout.rows[r];
        for (let i = 0; i < c; i++)
            x += keyWidth(row[i]);
        return x + keyWidth(row[c]) / 2;
    }
    function clampFocus() {
        focusRow = Math.min(focusRow, layout.rows.length - 1);
        focusCol = Math.min(focusCol, layout.rows[focusRow].length - 1);
    }
    function moveFocus(dir) {
        clampFocus();
        let r = focusRow, c = focusCol;
        const rows = layout.rows;
        if (dir === "left" || dir === "right") {
            const step = dir === "left" ? -1 : 1;
            do { c = (c + step + rows[r].length) % rows[r].length; } while (!focusable(rows[r][c]));
        } else {
            const x = centerOf(r, c);
            r = (r + (dir === "up" ? -1 : 1) + rows.length) % rows.length;
            let best = 0, bestD = 1e9;
            for (let i = 0; i < rows[r].length; i++) {
                if (!focusable(rows[r][i]))
                    continue;
                const d = Math.abs(centerOf(r, i) - x);
                if (d < bestD) { bestD = d; best = i; }
            }
            c = best;
        }
        focusRow = r;
        focusCol = c;
    }
    function gamepadButton(b) {
        if (!gamepadActive || view !== "keys")
            return;
        if (b === "A") { clampFocus(); activate(layout.rows[focusRow][focusCol]); }
        else if (b === "B") { openView("keys"); osk.hide(); }
        else if (b === "X") activate({ k: "BACKSPACE" });
        else if (b === "Y") activate({ k: "SPACE" });
        else if (b === "LB") activate({ k: "LEFT" });
        else if (b === "RB") activate({ k: "RIGHT" });
        else if (b === "START") activate({ k: "ENTER" });
        else if (b === "LT") symbolsMode = !symbolsMode;
        else if (b === "SELECT") command("emoji");
        else if (b === "LS" || b === "RS") modTapped(1);
    }
    Connections {
        target: osk
        function onGamepadButton(b) { win.gamepadButton(b); }
        function onGamepadMove(dir) { if (win.gamepadActive && win.view === "keys") win.moveFocus(dir); }
    }

    component BarButton: Rectangle {
        id: bb
        property string icon
        property string glyph
        property string keyicon          // a KeyIcon name (drawn, no icon theme needed)
        property bool active: false
        signal clicked
        width: win.barH * 1.1
        height: win.barH * 0.85
        anchors.verticalCenter: parent.verticalCenter
        radius: win.radius
        color: active ? win.theme.accent : bbTap.pressed ? win.theme.pressed : "transparent"
        Text {
            visible: !!bb.glyph
            anchors.centerIn: parent
            text: bb.glyph
            color: bb.active ? win.theme.accentText : win.theme.text
            font.pixelSize: win.barH * 0.5
        }
        KeyIcon {
            visible: !!bb.keyicon
            anchors.centerIn: parent
            name: bb.keyicon
            size: win.barH * 0.5
            color: bb.active ? win.theme.accentText : win.theme.text
        }
        Kirigami.Icon {
            visible: !!bb.icon
            anchors.centerIn: parent
            width: win.barH * 0.45
            height: width
            source: bb.icon
            isMask: true
            color: bb.active ? win.theme.accentText : win.theme.text
        }
        TapHandler { id: bbTap; onTapped: bb.clicked() }
    }

    Rectangle {
        id: frame
        anchors.fill: parent
        color: (typeof win.theme.bg !== "string") ? "transparent" : win.theme.bg
        radius: win.effDocked && !win.collapsed ? 0 : win.radius * 2
        border.width: win.effDocked && !win.collapsed ? 0 : 1
        border.color: win.theme.keyBorder
        clip: true

        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            visible: (typeof win.theme.bg !== "string")
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: (typeof win.theme.bg !== "string") ? win.theme.bg[0] : "black" }
                GradientStop { position: 0.5; color: (typeof win.theme.bg !== "string") ? win.theme.bg[1] : "black" }
                GradientStop { position: 1.0; color: (typeof win.theme.bg !== "string") ? win.theme.bg[2] : "black" }
            }
        }

        // The collapsed tab: tap to bring the keyboard back
        Item {
            visible: win.collapsed
            anchors.fill: parent
            KeyIcon {
                anchors.centerIn: parent
                name: "up"
                size: win.pillH * 0.6
                color: win.theme.text
            }
            TapHandler { onTapped: win.collapsed = false }
        }

        Column {
            visible: !win.collapsed
            anchors.fill: parent

            ExpressivePanel {
                objectName: "panel"
                kb: win
                width: parent.width
                height: win.panelH
                visible: win.view === "panel"
            }

            // ---- top bar (also the drag handle when floating) ----
            Item {
                id: bar
                width: parent.width
                height: win.barH

                Row {
                    x: win.sidePad
                    height: parent.height
                    spacing: win.gap
                    BarButton {
                        glyph: "⚙︎"
                        active: win.menu !== "" || win.view === "sizetheme" || win.view === "sounds"
                        onClicked: win.menu = win.menu === "" ? "main" : ""
                    }
                    BarButton {
                        glyph: "☺︎"
                        active: win.view === "panel"
                        onClicked: win.command("emoji")
                    }
                }
                Text {
                    anchors.centerIn: parent
                    visible: win.view === "panel" && !win.searching
                    text: "Tap keyboard to bring it back"
                    color: win.theme.text
                    font.pixelSize: win.barH * 0.38
                }
                // Text suggestions, in the bar like Windows: tap one to use it
                Row {
                    id: suggestionRow
                    readonly property bool shown: win.assistSuggest && win.view === "keys"
                                                  && win.inputMode === "keys" && osk.suggestions.length > 0
                    visible: shown
                    anchors.centerIn: parent
                    height: parent.height
                    Repeater {
                        model: osk.suggestions
                        Row {
                            id: sug
                            required property string modelData
                            required property int index
                            height: suggestionRow.height
                            Rectangle {   // divider between suggestions
                                visible: sug.index > 0
                                width: 1
                                height: parent.height * 0.5
                                anchors.verticalCenter: parent.verticalCenter
                                color: win.theme.text
                                opacity: 0.25
                            }
                            Rectangle {
                                width: Math.max(win.keyH * 1.8, word.implicitWidth + win.keyH * 0.6)
                                height: parent.height * 0.85
                                anchors.verticalCenter: parent.verticalCenter
                                radius: win.radius
                                color: sTap.pressed ? win.theme.pressed : "transparent"
                                Text {
                                    id: word
                                    anchors.centerIn: parent
                                    text: sug.modelData
                                    color: win.theme.text
                                    font.pixelSize: win.barH * 0.42 * win.textScale
                                    font.weight: sug.index === 1 ? Font.DemiBold : Font.Normal
                                }
                                TapHandler {
                                    id: sTap
                                    onPressedChanged: if (pressed) win.click("key")
                                    onTapped: osk.acceptSuggestion(sug.index)
                                }
                            }
                        }
                    }
                }
                Rectangle {   // drag handle when floating
                    anchors.centerIn: parent
                    visible: !win.effDocked && win.view !== "panel" && !suggestionRow.shown
                    width: win.keyH * 0.7
                    height: 4
                    radius: 2
                    color: win.theme.text
                    opacity: 0.7
                }
                Row {
                    anchors.right: parent.right
                    anchors.rightMargin: win.sidePad
                    height: parent.height
                    spacing: win.gap
                    BarButton {
                        visible: !win.isSmall
                        icon: win.docked ? "window-unpin" : "window-pin"
                        onClicked: win.set("docked", "docked", !win.docked)
                    }
                    BarButton {
                        keyicon: "down"
                        onClicked: win.collapse()
                    }
                    BarButton {
                        icon: "window-close"
                        onClicked: { win.openView("keys"); osk.hide(); }
                    }
                }
                DragHandler {
                    enabled: !win.effDocked
                    target: null
                    property point last
                    onActiveChanged: {
                        if (active)
                            last = centroid.scenePosition;
                        else {
                            win.save("floatX", win.floatX);
                            win.save("floatY", win.floatY);
                        }
                    }
                    onCentroidChanged: {
                        if (!active)
                            return;
                        const p = centroid.scenePosition;
                        win.floatX = Math.max(0, Math.min(Screen.width - win.width, win.floatX + p.x - last.x));
                        win.floatY = Math.max(0, Math.min(Screen.height - win.height, win.floatY - (p.y - last.y)));
                        win.place();
                    }
                }
            }

            // ---- keys / handwriting (or the dimmed peek strip under the panel) ----
            Item {
                id: keysArea
                width: parent.width
                height: (win.view === "sizetheme" || win.view === "sounds") ? 0 : win.contentH
                clip: win.view === "panel"
                z: 1
                visible: win.view !== "sizetheme" && win.view !== "sounds"
                opacity: win.view === "panel" && !win.searching ? 0.45 : 1

                Column {
                    visible: win.inputMode === "keys"
                    anchors.horizontalCenter: parent.horizontalCenter
                    Repeater {
                        model: win.layout.rows
                        Row {
                            id: keyRow
                            required property var modelData
                            required property int index
                            anchors.horizontalCenter: parent.horizontalCenter
                            Repeater {
                                model: keyRow.modelData
                                Key {
                                    required property var modelData
                                    required property int index
                                    spec: modelData
                                    kb: win
                                    unitW: win.unitW
                                    keyH: win.keyH
                                    row: keyRow.index
                                    col: index
                                }
                            }
                        }
                    }
                }

                Handwriting {
                    visible: win.inputMode === "handwriting"
                    kb: win
                    width: parent.width
                    height: win.keysH
                }

                // Tapping the dimmed keyboard closes the panel.
                MouseArea {
                    anchors.fill: parent
                    enabled: win.view === "panel" && !win.searching
                    visible: enabled
                    onClicked: win.openView("keys")
                }
            }

            Sounds {
                kb: win
                width: parent.width
                height: win.view === "sounds" ? win.contentH : 0
                visible: win.view === "sounds"
            }

            SizeTheme {
                kb: win
                width: parent.width
                height: win.view === "sizetheme" ? win.contentH : 0
                visible: win.view === "sizetheme"
            }
        }

        // ---- accent picker (held letter): a row of choices above the key, below it on the top row ----
        Rectangle {
            id: picker
            readonly property var owner: win.accentOwner
            readonly property var choices: owner ? owner.accents : []
            readonly property real cellW: win.keyH * 0.85
            property real px: 0
            property real py: 0
            visible: owner !== null
            z: 25
            x: px
            y: py
            width: choices.length * cellW + win.gap * 2
            height: win.keyH * 0.95
            radius: win.radius * 1.5
            color: win.theme.dark ? "#2c2c2c" : "#fbfbfb"
            border.width: 1
            border.color: win.theme.dark ? "#33ffffff" : "#26000000"
            onOwnerChanged: {
                if (!owner)
                    return;
                const p = owner.mapToItem(frame, 0, 0);
                px = Math.max(win.gap, Math.min(p.x + (owner.width - width) / 2, frame.width - width - win.gap));
                py = owner.row === 0 ? p.y + owner.height : p.y - height;
            }
            Row {
                anchors.centerIn: parent
                Repeater {
                    model: picker.choices
                    Rectangle {
                        id: choice
                        required property string modelData
                        width: picker.cellW
                        height: picker.height - win.gap * 1.5
                        radius: win.radius
                        color: ct.pressed ? win.theme.accent : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: choice.modelData
                            color: ct.pressed ? win.theme.accentText : win.theme.text
                            font.pixelSize: win.keyH * 0.4
                        }
                        TapHandler {
                            id: ct
                            onPressedChanged: if (pressed) win.click("key")
                            onTapped: { win.accentOwner = null; win.typeChar(choice.modelData); }
                        }
                    }
                }
            }
        }

        // ---- settings menu (gear) ----
        MouseArea {   // tap outside closes the menu
            anchors.fill: parent
            visible: win.menu !== ""
            z: 19
            onClicked: win.menu = ""
        }
        SettingsMenu {
            kb: win
            z: 20
            x: win.sidePad
            y: win.panelH + win.barH
            visible: win.menu !== ""
        }
    }
}
