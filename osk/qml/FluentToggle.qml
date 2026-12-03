import QtQuick

// Windows-style on/off switch with an "On"/"Off" caption to its left.
Item {
    id: tg
    property var kb
    property bool checked: false
    signal toggled(bool checked)
    implicitWidth: 100
    implicitHeight: 24
    readonly property color fg: kb.theme.dark ? "#ffffff" : "#1b1b1b"

    Text {
        anchors.right: track.left
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        text: tg.checked ? "On" : "Off"
        color: tg.fg
        font.pixelSize: 14
    }
    Rectangle {
        id: track
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 40
        height: 20
        radius: 10
        color: tg.checked ? tg.kb.theme.accent : "transparent"
        border.width: tg.checked ? 0 : 1
        border.color: tg.fg
        Rectangle {
            width: 12
            height: 12
            radius: 6
            anchors.verticalCenter: parent.verticalCenter
            x: tg.checked ? parent.width - width - 4 : 4
            color: tg.checked ? tg.kb.theme.accentText : tg.fg
            Behavior on x { NumberAnimation { duration: 120 } }
        }
    }
    TapHandler { onTapped: tg.toggled(!tg.checked) }
}
