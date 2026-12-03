import QtQuick
import org.kde.kirigami as Kirigami

// Emoji, kaomoji, symbols and clipboard history, laid out like the Windows 11 expressive input panel.
Item {
    id: panel
    property var kb
    property string section: "home"     // home | emoji | kaomoji | symbols | clipboard
    property int category: -1           // -1 = recently used
    property var clipItems: []

    readonly property real headH: kb.barH * 1.05
    readonly property real bodyH: height - headH - kb.gap
    readonly property real cell: Math.floor(bodyH / 3)
    readonly property string emojiFont: "Noto Color Emoji"

    readonly property var categories: section === "emoji" ? osk.emojiCategories
                                     : section === "kaomoji" ? osk.kaomojiCategories
                                     : section === "symbols" ? osk.symbolCategories : []

    function open(s) {
        section = s;
        category = -1;
        if (s === "clipboard")
            clipItems = osk.clipboardHistory();
        list.contentX = 0;
    }

    onVisibleChanged: if (!visible) open("home")

    component Tab: Rectangle {
        id: t
        property string icon
        property string label
        property bool active: false
        property bool emoji: false
        signal clicked
        height: panel.headH * 0.8
        width: Math.max(height * 1.2, txt.implicitWidth + kb.gap * 3)
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        radius: kb.radius
        color: tt.pressed ? kb.theme.pressed : "transparent"
        Kirigami.Icon {
            visible: !!t.icon
            anchors.centerIn: parent
            width: panel.headH * 0.42
            height: width
            source: t.icon
            isMask: true
            color: kb.theme.text
        }
        Text {
            id: txt
            visible: !t.icon
            anchors.centerIn: parent
            text: t.label
            color: kb.theme.text
            font.pixelSize: panel.headH * (t.emoji ? 0.42 : 0.34)
            font.family: t.emoji ? panel.emojiFont : Qt.application.font.family
            font.weight: t.active ? Font.DemiBold : Font.Normal
        }
        Rectangle {
            visible: t.active
            anchors.bottom: parent.bottom
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width * 0.5, kb.keyH * 0.3)
            height: 3
            radius: 1.5
            color: kb.theme.accent
        }
        TapHandler { id: tt; onTapped: t.clicked() }
    }

    component Cell: Rectangle {
        id: c
        property string value
        property string kind
        property bool emoji: kind === "emoji"
        radius: kb.radius
        color: ct.pressed ? kb.theme.pressed : kind === "emoji" ? "transparent" : kb.theme.fnKey
        border.width: kind === "emoji" ? 0 : 1
        border.color: kb.theme.keyBorder
        Text {
            anchors.fill: parent
            anchors.margins: 4
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            text: c.value
            color: kb.theme.text
            font.family: c.emoji ? panel.emojiFont : Qt.application.font.family
            font.pixelSize: c.emoji ? c.height * 0.58 : c.kind === "kaomoji" ? c.height * 0.26 : c.height * 0.36
        }
        TapHandler { id: ct; onPressedChanged: if (pressed) kb.click("key"); onTapped: kb.insert(c.value, c.kind) }
    }

    // ---------- search strip (replaces the panel while typing a search) ----------
    Row {
        visible: kb.searching
        anchors.fill: parent
        anchors.margins: kb.gap
        spacing: kb.gap
        Rectangle {
            width: kb.keyH * 4
            height: parent.height
            radius: kb.radius
            color: kb.theme.panel
            border.color: kb.theme.accent
            border.width: 2
            Row {
                anchors.fill: parent
                anchors.leftMargin: kb.gap * 2
                spacing: kb.gap
                Kirigami.Icon {
                    anchors.verticalCenter: parent.verticalCenter
                    width: kb.keyH * 0.28; height: width
                    source: "search"; isMask: true; color: kb.theme.hint
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: kb.searchText + "|"
                    color: kb.theme.text
                    font.pixelSize: kb.keyH * 0.26
                }
            }
            TapHandler { onTapped: kb.searching = false }
        }
        ListView {
            width: parent.width - kb.keyH * 4 - kb.gap
            height: parent.height
            orientation: ListView.Horizontal
            clip: true
            spacing: kb.gap
            model: kb.searching ? osk.searchEmoji(kb.searchText) : []
            delegate: Cell {
                required property string modelData
                value: modelData
                kind: "emoji"
                width: height
                height: ListView.view.height
            }
            Text {
                visible: parent.count === 0
                anchors.centerIn: parent
                text: kb.searchText ? "No emoji found" : "Type to search emoji"
                color: kb.theme.hint
                font.pixelSize: kb.keyH * 0.24
            }
        }
    }

    // ---------- normal panel ----------
    Item {
        visible: !kb.searching
        anchors.fill: parent

        // Header: section tabs, or back + category tabs.
        Item {
            id: head
            width: parent.width
            height: panel.headH

            Flickable {
                anchors.left: parent.left
                anchors.leftMargin: kb.sidePad
                anchors.right: searchBox.visible ? searchBox.left : parent.right
                anchors.rightMargin: kb.gap
                height: parent.height
                contentWidth: tabs.width
                clip: true
                flickableDirection: Flickable.HorizontalFlick
                Row {
                    id: tabs
                    height: parent.height
                    spacing: kb.gap

                    Tab {
                        visible: panel.section !== "home"
                        icon: "go-previous"
                        onClicked: panel.open("home")
                    }
                    Tab {
                        visible: panel.section !== "home" && panel.section !== "clipboard"
                        icon: "view-history"
                        active: panel.category === -1
                        onClicked: panel.category = -1
                    }
                    Repeater {
                        model: panel.section === "home" ? [] : panel.categories
                        Tab {
                            required property var modelData
                            required property int index
                            label: modelData.icon || modelData.name
                            emoji: !!modelData.icon
                            active: panel.category === index
                            onClicked: { panel.category = index; list.contentX = 0; }
                        }
                    }
                    Tab { visible: panel.section === "home"; label: "😀"; emoji: true; onClicked: panel.open("emoji") }
                    Tab { visible: panel.section === "home"; label: ";-)"; onClicked: panel.open("kaomoji") }
                    Tab { visible: panel.section === "home"; label: "Ω"; onClicked: panel.open("symbols") }
                    Tab { visible: panel.section === "home"; icon: "edit-paste"; onClicked: panel.open("clipboard") }
                }
            }

            Rectangle {
                id: searchBox
                visible: panel.section === "home" || panel.section === "emoji"
                anchors.right: parent.right
                anchors.rightMargin: kb.sidePad
                anchors.verticalCenter: parent.verticalCenter
                width: kb.keyH * 3.2
                height: parent.height * 0.75
                radius: kb.radius
                color: kb.theme.panel
                border.width: 1
                border.color: kb.theme.keyBorder
                Row {
                    anchors.fill: parent
                    anchors.leftMargin: kb.gap * 2
                    spacing: kb.gap
                    Kirigami.Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        width: kb.keyH * 0.22; height: width
                        source: "search"; isMask: true; color: kb.theme.hint
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Search emoji"
                        color: kb.theme.hint
                        font.pixelSize: kb.keyH * 0.2
                    }
                }
                TapHandler { onTapped: { kb.searchText = ""; kb.searching = true; } }
            }
        }

        // Body
        Item {
            anchors.top: head.bottom
            anchors.topMargin: kb.gap
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: kb.sidePad
            anchors.rightMargin: kb.sidePad
            height: panel.bodyH

            // Home: recently used emoji, kaomoji and symbols side by side.
            Row {
                visible: panel.section === "home"
                height: parent.height
                spacing: kb.gap * 4
                Repeater {
                    model: [["emoji", 4, 1], ["kaomoji", 2, 2.6], ["symbols", 4, 1]]
                    Grid {
                        id: recentGrid
                        required property var modelData
                        flow: Grid.TopToBottom
                        rows: 3
                        spacing: kb.gap
                        Repeater {
                            model: (osk.recents[recentGrid.modelData[0]] || []).slice(0, 3 * recentGrid.modelData[1])
                            Cell {
                                required property string modelData
                                value: modelData
                                kind: recentGrid.modelData[0]
                                width: panel.cell * recentGrid.modelData[2] - kb.gap
                                height: panel.cell - kb.gap
                            }
                        }
                    }
                }
            }

            // Sections: horizontally scrolling grid, three rows high.
            GridView {
                id: list
                visible: panel.section !== "home" && panel.section !== "clipboard"
                anchors.fill: parent
                flow: GridView.FlowTopToBottom
                clip: true
                readonly property real wide: panel.section === "kaomoji" ? 3.2 : 1
                cellHeight: panel.cell
                cellWidth: panel.cell * wide
                model: !visible ? []
                     : panel.category === -1 ? (osk.recents[panel.section] || [])
                     : panel.categories[panel.category].items
                delegate: Cell {
                    required property string modelData
                    value: modelData
                    kind: panel.section
                    width: list.cellWidth - kb.gap
                    height: list.cellHeight - kb.gap
                }
            }

            // Clipboard history from Klipper.
            ListView {
                visible: panel.section === "clipboard"
                anchors.fill: parent
                orientation: ListView.Horizontal
                spacing: kb.gap
                clip: true
                model: panel.clipItems
                delegate: Rectangle {
                    required property string modelData
                    width: panel.cell * 3
                    height: ListView.view.height
                    radius: kb.radius
                    color: clipTap.pressed ? kb.theme.pressed : kb.theme.fnKey
                    border.width: 1
                    border.color: kb.theme.keyBorder
                    Text {
                        anchors.fill: parent
                        anchors.margins: kb.gap * 2
                        text: parent.modelData
                        color: kb.theme.text
                        wrapMode: Text.Wrap
                        elide: Text.ElideRight
                        font.pixelSize: kb.keyH * 0.2
                    }
                    TapHandler { id: clipTap; onTapped: osk.paste(parent.modelData) }
                }
                Text {
                    visible: parent.count === 0
                    anchors.centerIn: parent
                    text: "Clipboard history is empty"
                    color: kb.theme.hint
                    font.pixelSize: kb.keyH * 0.24
                }
            }
        }
    }
}
