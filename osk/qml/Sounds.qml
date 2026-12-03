import QtQuick

// "Sounds": key sounds on/off, volume, and the sound pack gallery (tap a pack to hear it).
Item {
    id: root
    property var kb
    readonly property real rowH: kb.keyH * 0.75
    readonly property real fontPx: kb.keyH * 0.22
    readonly property color fg: kb.theme.text
    readonly property bool customMissing: kb.soundPack === "custom" && !(kb.soundSet.key && kb.soundSet.key.length)

    function preview() {
        kb.click("key", true);
        previewTimer.step = 0;
        previewTimer.restart();
    }
    Timer { id: previewDelay; interval: 250; onTriggered: root.preview() }
    Timer {   // key, key, space, enter: a short demo of the pack
        id: previewTimer
        property int step: 0
        interval: 140
        repeat: true
        onTriggered: {
            kb.click(["key", "space", "enter"][step], true);
            if (++step >= 3)
                stop();
        }
    }

    Row {
        id: head
        x: kb.sidePad
        height: kb.keyH * 0.6
        spacing: kb.gap * 2
        Rectangle {
            width: height * 1.2
            height: parent.height * 0.8
            anchors.verticalCenter: parent.verticalCenter
            radius: kb.radius
            color: backTap.pressed ? kb.theme.pressed : "transparent"
            Text { anchors.centerIn: parent; text: "←"; color: root.fg; font.pixelSize: root.fontPx * 1.2 }
            TapHandler { id: backTap; onTapped: kb.openView("keys") }
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: "Sounds"
            color: root.fg
            font.pixelSize: root.fontPx * 1.15
            font.weight: Font.DemiBold
        }
    }

    Column {
        id: controls
        x: kb.sidePad * 2
        anchors.top: head.bottom
        anchors.topMargin: kb.gap
        width: Math.min(parent.width * 0.4, kb.keyH * 6)
        spacing: kb.gap

        Item {   // on/off
            width: parent.width
            height: root.rowH
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: kb.gap * 2
                Rectangle {
                    width: root.rowH * 0.42
                    height: width
                    radius: kb.radius
                    anchors.verticalCenter: parent.verticalCenter
                    color: kb.soundOn ? kb.theme.accent : "transparent"
                    border.width: kb.soundOn ? 0 : 2
                    border.color: root.fg
                    Text {
                        anchors.centerIn: parent
                        visible: kb.soundOn
                        text: "✓"
                        color: kb.theme.accentText
                        font.pixelSize: parent.height * 0.8
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Play key sounds as I type"
                    color: root.fg
                    font.pixelSize: root.fontPx
                }
            }
            TapHandler { onTapped: kb.set("soundOn", "sound", !kb.soundOn) }
        }

        Item {   // volume
            width: parent.width
            height: root.rowH
            opacity: kb.soundOn ? 1 : 0.4
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Volume"
                color: root.fg
                font.pixelSize: root.fontPx
            }
            FluentSlider {
                kb: root.kb
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width * 0.5
                height: parent.height
                from: 0.05
                to: 1
                value: kb.soundVolume
                onCommitted: (v) => { kb.set("soundVolume", "soundVolume", Math.round(v * 100) / 100); kb.click("key", true); }
            }
        }

        Text {   // where custom sounds go
            visible: kb.soundPack === "custom"
            width: parent.width
            wrapMode: Text.Wrap
            color: root.customMissing ? kb.theme.accent : kb.theme.hint
            font.pixelSize: root.fontPx * 0.8
            text: (root.customMissing ? "No custom sounds found. " : "")
                  + "Put key.wav (and optionally space.wav, backspace.wav, enter.wav, modifier.wav) in "
                  + osk.customSoundDir
        }
    }

    GridView {
        id: packs
        anchors.left: controls.right
        anchors.leftMargin: kb.sidePad * 3
        anchors.right: parent.right
        anchors.rightMargin: kb.sidePad
        anchors.top: head.bottom
        anchors.topMargin: kb.gap
        anchors.bottom: parent.bottom
        anchors.bottomMargin: kb.gap
        clip: true
        flow: GridView.FlowTopToBottom
        readonly property real rowsFit: Math.max(1, Math.floor(height / (kb.keyH * 0.8)))
        cellHeight: height / rowsFit
        cellWidth: cellHeight * 2.6
        model: osk.soundPacks
        delegate: Item {
            id: pack
            required property var modelData
            readonly property bool selected: kb.soundPack === modelData.id
            width: packs.cellWidth
            height: packs.cellHeight
            Rectangle {
                anchors.fill: parent
                anchors.margins: kb.gap / 2
                radius: kb.radius * 1.5
                color: pack.selected ? kb.theme.accent : chip.pressed ? kb.theme.pressed : kb.theme.fnKey
                border.width: 1
                border.color: kb.theme.keyBorder
                Row {
                    anchors.centerIn: parent
                    spacing: kb.gap
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: pack.modelData.id === "custom" ? "＋" : "♪"
                        color: pack.selected ? kb.theme.accentText : root.fg
                        font.pixelSize: root.fontPx
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: pack.modelData.name
                        color: pack.selected ? kb.theme.accentText : root.fg
                        font.pixelSize: root.fontPx * 0.9
                    }
                }
                TapHandler {
                    id: chip
                    onTapped: {
                        kb.set("soundPack", "soundPack", pack.modelData.id);
                        previewDelay.restart();   // give the new pack a moment to load
                    }
                }
            }
        }
    }
}
