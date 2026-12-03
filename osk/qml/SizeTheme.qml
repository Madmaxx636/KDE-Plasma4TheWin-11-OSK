import QtQuick
import "themes.js" as T

// "Size and theme": keyboard size, key background, key text size, and the theme gallery.
Item {
    id: root
    property var kb
    readonly property real rowH: kb.keyH * 0.75
    readonly property real fontPx: kb.keyH * 0.22
    readonly property color fg: kb.theme.text

    // Header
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
            text: "Size and theme"
            color: root.fg
            font.pixelSize: root.fontPx * 1.15
            font.weight: Font.DemiBold
        }
    }

    // Left: size controls
    Column {
        id: controls
        x: kb.sidePad * 2
        anchors.top: head.bottom
        anchors.topMargin: kb.gap
        width: Math.min(parent.width * 0.4, kb.keyH * 6)
        spacing: kb.gap

        // Keyboard size slider (applies on release so the keyboard doesn't jump while dragging)
        Item {
            width: parent.width
            height: root.rowH
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Keyboard size"
                color: root.fg
                font.pixelSize: root.fontPx
            }
            FluentSlider {
                kb: root.kb
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width * 0.5
                height: parent.height
                from: 0.7
                to: 1.4
                value: kb.sizeScale
                onCommitted: (v) => kb.set("sizeScale", "scale", Math.round(v * 100) / 100)
            }
        }

        // Show key background
        Item {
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
                    color: kb.keyBackground ? kb.theme.accent : "transparent"
                    border.width: kb.keyBackground ? 0 : 2
                    border.color: root.fg
                    Text {
                        anchors.centerIn: parent
                        visible: kb.keyBackground
                        text: "✓"
                        color: kb.theme.accentText
                        font.pixelSize: parent.height * 0.8
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Show key background"
                    color: root.fg
                    font.pixelSize: root.fontPx
                }
            }
            TapHandler { onTapped: kb.set("keyBackground", "keyBackground", !kb.keyBackground) }
        }

        // Key text size
        Item {
            width: parent.width
            height: root.rowH
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Key text size"
                color: root.fg
                font.pixelSize: root.fontPx
            }
            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: kb.gap / 2
                Repeater {
                    model: [["small", "Small"], ["medium", "Medium"], ["large", "Large"]]
                    Rectangle {
                        required property var modelData
                        readonly property bool selected: kb.textSize === modelData[0]
                        width: root.rowH * 1.35
                        height: root.rowH * 0.62
                        radius: kb.radius
                        color: selected ? kb.theme.accent : tsTap.pressed ? kb.theme.pressed : kb.theme.fnKey
                        Text {
                            anchors.centerIn: parent
                            text: parent.modelData[1]
                            color: parent.selected ? kb.theme.accentText : root.fg
                            font.pixelSize: root.fontPx * 0.85
                        }
                        TapHandler { id: tsTap; onTapped: kb.set("textSize", "textSize", parent.modelData[0]) }
                    }
                }
            }
        }
    }

    // Right: theme gallery, swatches like the Windows theme picker ("Aa" key + accent circle)
    GridView {
        id: themes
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
        readonly property real rowsFit: Math.max(1, Math.floor(height / (kb.keyH * 1.05)))
        cellHeight: height / rowsFit
        cellWidth: cellHeight * 1.9
        model: T.list
        delegate: Item {
            required property var modelData
            width: themes.cellWidth
            height: themes.cellHeight
            ThemeSwatch {
                anchors.fill: parent
                anchors.margins: kb.gap
                kb: root.kb
                t: parent.modelData
                onPicked: kb.set("themeId", "theme", t.id)
            }
        }
    }
}
