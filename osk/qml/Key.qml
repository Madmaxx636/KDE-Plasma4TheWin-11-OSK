import QtQuick
import org.kde.kirigami as Kirigami
import "layouts.js" as L

Item {
    id: key
    objectName: "key_" + (spec.c !== undefined ? spec.c : (spec.k || spec.cmd || ""))
    property var spec: ({})
    property var kb                   // keyboard state object (Main.qml)
    property real unitW
    property real keyH
    property int row: -1
    property int col: -1

    readonly property bool blank: !!spec.spacer || spec.gap !== undefined
    width: spec.spacer ? kb.splitGap : (spec.gap !== undefined ? spec.gap : (spec.w || 1)) * unitW
    height: keyH

    readonly property bool isChar: spec.c !== undefined
    readonly property bool isLetter: kb.isLetter(spec)
    readonly property bool fnActive: kb.fn && spec.fk !== undefined
    readonly property string keyName: fnActive ? spec.fk : (spec.k || "")
    readonly property bool latched: (spec.mod !== undefined && (kb.mods & spec.mod) !== 0)
                                    || (spec.mod === 1 && kb.caps)
                                    || (spec.cmd === "caps" && kb.caps)
                                    || (spec.cmd === "fn" && kb.fn)
    readonly property bool focused: kb.gamepadActive && kb.focusRow === row && kb.focusCol === col
    readonly property bool dark: !isChar && !spec.light
    readonly property bool glyphShift: spec.mod === 1 && spec.glyph === "shift"
    readonly property bool highlighted: (latched && !glyphShift) || focused || (down && !blank)
    // what holding the key offers: its number, then accented forms (capitals while Shift is on)
    readonly property var accents: {
        if (!isLetter)
            return [];
        const list = L.accentsFor(spec.c).map(c => kb.upper ? c.toUpperCase() : c);
        return list.length && spec.alt !== undefined ? [spec.alt].concat(list) : list;
    }
    readonly property string soundKind: spec.k === "SPACE" ? "space" : spec.k === "BACKSPACE" ? "back"
                                      : spec.k === "ENTER" ? "enter" : (spec.c !== undefined || spec.k) ? "key" : "mod"
    readonly property real ts: kb.textScale
    // Meta key: distro logo, Plasma logo, or a word, depending on the setting
    readonly property string iconSource: spec.icon ? spec.icon
        : !spec.meta ? ""
        : kb.metaKey === "distro" ? osk.distro.logo
        : kb.metaKey === "kde" ? "start-here-kde-plasma-symbolic" : ""
    readonly property string labelText: spec.meta ? (kb.metaKey === "super" ? "Super" : "Meta") : (spec.label || "")
    property int heldMods: 0
    property bool down: tap.pressed

    Rectangle {
        visible: !key.blank
        anchors.fill: parent
        anchors.margins: kb.gap / 2
        radius: kb.radius
        color: key.highlighted ? kb.theme.accent
             : key.down ? kb.theme.pressed
             : !kb.keyBackground ? "transparent"
             : key.dark ? kb.theme.fnKey : kb.theme.key
        border.width: kb.keyBackground || key.highlighted ? 1 : 0
        border.color: kb.theme.keyBorder
        Behavior on color { ColorAnimation { duration: 60 } }

        // Two-line label: shifted character above the plain one (punctuation and number keys).
        Column {
            visible: key.isChar && !key.isLetter && key.spec.s !== undefined && !key.fnActive
            anchors.centerIn: parent
            spacing: -key.keyH * 0.04
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: key.spec.s || ""
                color: key.highlighted ? kb.theme.accentText : kb.theme.hint
                font.pixelSize: key.keyH * 0.2 * key.ts
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: key.spec.c || ""
                color: key.highlighted ? kb.theme.accentText : kb.theme.text
                font.pixelSize: key.keyH * 0.26 * key.ts
            }
        }

        // Small hint in the top-left corner (long-press character).
        Text {
            visible: key.isLetter && key.spec.alt !== undefined
            x: key.keyH * 0.12
            y: key.keyH * 0.06
            text: key.spec.alt || ""
            color: key.highlighted ? kb.theme.accentText : kb.theme.hint
            font.pixelSize: key.keyH * 0.2 * key.ts
        }

        Text {
            visible: (((!key.iconSource || !themeIcon.valid) && !key.spec.glyph) || key.fnActive) && !(key.isChar && !key.isLetter && key.spec.s !== undefined && !key.fnActive)
            anchors.fill: parent
            anchors.leftMargin: key.keyH * 0.2
            anchors.rightMargin: key.keyH * 0.2
            horizontalAlignment: key.spec.align === "right" ? Text.AlignRight
                               : (key.dark && (key.spec.w || 1) >= 1.5 && key.spec.align !== "center") ? Text.AlignLeft
                               : Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: key.fnActive ? key.spec.fl
                : key.isLetter ? (kb.upper ? key.spec.c.toUpperCase() : key.spec.c)
                : key.isChar ? key.spec.c
                : key.labelText
            color: key.highlighted ? kb.theme.accentText : kb.theme.text
            font.pixelSize: key.ts * (key.isChar ? key.keyH * 0.34
                          : (text.length <= 2 && !/^[A-Za-z&]/.test(text)) ? key.keyH * 0.36 : key.keyH * 0.22)
        }

        Kirigami.Icon {
            id: themeIcon
            visible: !!key.iconSource && !key.fnActive
            anchors.centerIn: parent
            width: key.keyH * (key.spec.meta ? 0.34 : 0.3) * key.ts
            height: width
            source: key.iconSource
            isMask: true
            color: key.highlighted ? kb.theme.accentText : kb.theme.text
        }

        KeyIcon {
            visible: !!key.spec.glyph && !key.fnActive
            anchors.verticalCenter: parent.verticalCenter
            x: key.spec.align === "left" ? key.keyH * 0.3
             : key.spec.align === "right" ? parent.width - width - key.keyH * 0.3
             : (parent.width - width) / 2
            name: key.spec.glyph || ""
            size: key.keyH * 0.36 * key.ts
            color: key.highlighted ? kb.theme.accentText : kb.theme.text
            filled: key.glyphShift && (kb.shiftLatched || kb.caps)
            underline: key.glyphShift && kb.caps
        }

        // Controller button badge (Gamepad layout).
        Rectangle {
            visible: !!key.spec.pad
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: key.keyH * 0.07
            height: key.keyH * 0.22
            width: Math.max(height, badgeText.implicitWidth + height * 0.5)
            radius: height / 2
            color: kb.theme.text
            opacity: 0.85
            Text {
                id: badgeText
                anchors.centerIn: parent
                text: key.spec.pad || ""
                color: kb.theme.dark ? "#000000" : "#ffffff"
                font.pixelSize: parent.height * 0.62
                font.bold: true
            }
        }
    }

    // Long-press bubble showing the alternate character.
    Rectangle {
        id: bubble
        visible: false
        width: key.width
        height: key.keyH * 0.9
        y: -height
        z: 10
        radius: kb.radius
        color: kb.theme.accent
        Text {
            anchors.centerIn: parent
            text: key.spec.alt || key.spec.s || ""
            color: kb.theme.accentText
            font.pixelSize: key.keyH * 0.36
        }
    }

    TapHandler {
        id: tap
        enabled: !key.blank
        longPressThreshold: (key.isChar && (key.spec.alt !== undefined || key.spec.s !== undefined)) ? 0.45 : 100
        gesturePolicy: key.spec.k ? TapHandler.WithinBounds : TapHandler.ReleaseWithinBounds

        onPressedChanged: {
            if (pressed) {
                kb.accentOwner = null;          // pressing anything closes an open accent picker
                kb.click(key.soundKind);
            }
            if (!key.spec.k)
                return;
            if (pressed) {
                key.heldMods = kb.passMods;
                kb.keyDown(key.keyName, key.heldMods);
            } else {
                kb.keyUp(key.keyName, key.heldMods);
            }
        }
        onTapped: if (!key.spec.k) kb.activate(key.spec)
        onLongPressed: {
            if (key.accents.length) {
                kb.accentOwner = key;
                return;
            }
            bubble.visible = true;
            bubbleTimer.restart();
            kb.typeChar(key.spec.alt || key.spec.s);
        }
    }

    Timer { id: bubbleTimer; interval: 350; onTriggered: bubble.visible = false }
}
