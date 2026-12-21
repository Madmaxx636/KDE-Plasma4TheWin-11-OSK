import QtQuick
import QtQuick.Controls.Basic as B

// Windows-style dropdown: shows the current choice; tapping opens a list over the page.
Rectangle {
    id: combo
    property var kb
    property var options: []      // [[value, label], ...]
    property var value
    signal activated(var value)

    readonly property string currentLabel: {
        for (const o of options)
            if (o[0] === value)
                return o[1];
        return "";
    }
    implicitWidth: 200
    implicitHeight: 36
    radius: 5
    color: tap.pressed ? kb.theme.pressed : (kb.theme.dark ? "#2dffffff" : "#ffffff")
    border.width: 1
    border.color: kb.theme.dark ? "#1affffff" : "#1f000000"

    Text {
        anchors.left: parent.left
        anchors.leftMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: combo.currentLabel
        color: combo.kb.theme.dark ? "#ffffff" : "#1b1b1b"
        font.pixelSize: 14
    }
    Text {
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: "⌄"
        color: combo.kb.theme.dark ? "#ffffff" : "#1b1b1b"
        font.pixelSize: 16
    }
    // Tapping the box toggles the list. The popup only closes itself for taps outside the box,
    // otherwise the same tap would close it and then reopen it.
    TapHandler { id: tap; onTapped: popup.visible ? popup.close() : popup.open() }

    B.Popup {
        id: popup
        y: combo.height + 2
        closePolicy: B.Popup.CloseOnEscape | B.Popup.CloseOnPressOutsideParent
        width: combo.width
        padding: 4
        background: Rectangle {
            radius: 7
            color: combo.kb.theme.dark ? "#2c2c2c" : "#f9f9f9"
            border.width: 1
            border.color: combo.kb.theme.dark ? "#26ffffff" : "#1f000000"
        }
        contentItem: ListView {
            id: list
            implicitHeight: Math.min(contentHeight, 340)       // long lists (spelling languages) scroll
            model: combo.options
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property bool selected: combo.value === modelData[0]
                width: list.width
                height: 34
                radius: 4
                color: optTap.pressed || selected ? (combo.kb.theme.dark ? "#14ffffff" : "#0f000000") : "transparent"
                Rectangle {
                    visible: row.selected
                    x: 2
                    anchors.verticalCenter: parent.verticalCenter
                    width: 3
                    height: 16
                    radius: 1.5
                    color: combo.kb.theme.accent
                }
                Text {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.modelData[1]
                    color: combo.kb.theme.dark ? "#ffffff" : "#1b1b1b"
                    font.pixelSize: 14
                }
                TapHandler {
                    id: optTap
                    onTapped: {
                        popup.close();
                        combo.activated(row.modelData[0]);
                    }
                }
            }
        }
    }
}
