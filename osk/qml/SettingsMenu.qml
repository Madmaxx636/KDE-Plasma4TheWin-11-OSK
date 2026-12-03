import QtQuick

// Gear menu: Keyboard layout ▸, Handwriting, Size and theme, More settings ▸
Item {
    id: root
    property var kb
    readonly property real itemH: Math.min(kb.keyH * 0.62, (kb.contentH - kb.gap * 3) / 5.2)
    readonly property real menuW: kb.keyH * 3.4
    width: menuW * 2 + kb.gap
    height: main.height

    readonly property var mainItems: [
        { glyph: "⌨︎", label: "Keyboard layout", sub: "layout" },
        { glyph: "✎︎", label: "Handwriting", act: "handwriting", checked: kb.inputMode === "handwriting" },
        { glyph: "◐", label: "Size and theme", act: "sizetheme" },
        { glyph: "♪", label: "Sounds", act: "sounds" },
        { glyph: "⋯", label: "More settings", sub: "more" }
    ]
    readonly property var layoutItems: [
        { glyph: "⌨︎", label: "Default", act: "touch" },
        { glyph: "▭", label: "Small", act: "small" },
        { glyph: "◫", label: "Split", act: "split" },
        { glyph: "⌨︎", label: "Traditional", act: "full" },
        { glyph: "🎮︎", label: "Gamepad", act: "gamepad" }
    ]
    readonly property var moreItems: [
        { glyph: "📌︎", label: kb.docked ? "Float keyboard" : "Dock keyboard", act: "dock",
          disabled: kb.isSmall },
        { glyph: "⏻", label: "Start at login", act: "autostart", checked: osk.autostart },
        { glyph: "⚙\uFE0E", label: "All settings", act: "allsettings" }
    ]

    function run(item, kind) {
        if (item.disabled)
            return;
        if (item.sub) {
            kb.menu = kb.menu === item.sub ? "main" : item.sub;
            return;
        }
        if (kind === "layout") {
            kb.chooseLayout(item.act);
        } else if (item.act === "handwriting") {
            kb.set("inputMode", "inputMode", kb.inputMode === "handwriting" ? "keys" : "handwriting");
            kb.openView("keys");
        } else if (item.act === "sizetheme" || item.act === "sounds") {
            kb.openView(item.act);
        } else if (item.act === "dock") {
            kb.set("docked", "docked", !kb.docked);
            kb.menu = "";
        } else if (item.act === "allsettings") {
            kb.openSettings();
        } else if (item.act === "autostart") {
            osk.setAutostart(!osk.autostart);
        }
    }

    component MenuList: Rectangle {
        id: list
        property var items: []
        property string kind: "main"
        property string current: ""      // item highlighted with the accent bar
        width: root.menuW
        height: col.height + kb.gap * 2
        radius: kb.radius * 1.5
        color: kb.theme.dark ? "#2c2c2c" : "#fbfbfb"
        border.width: 1
        border.color: kb.theme.dark ? "#26ffffff" : "#1f000000"

        Column {
            id: col
            y: kb.gap
            width: parent.width
            Repeater {
                model: list.items
                Rectangle {
                    required property var modelData
                    readonly property bool selected: list.current === (modelData.sub || modelData.act)
                    width: col.width
                    height: root.itemH
                    color: t.pressed || selected ? (kb.theme.dark ? "#14ffffff" : "#0f000000") : "transparent"
                    opacity: modelData.disabled ? 0.4 : 1
                    Rectangle {    // accent bar on the active entry
                        visible: parent.selected
                        x: 3
                        anchors.verticalCenter: parent.verticalCenter
                        width: 3
                        height: parent.height * 0.45
                        radius: 1.5
                        color: kb.theme.accent
                    }
                    Text {
                        x: kb.gap * 3
                        width: root.itemH * 0.7
                        anchors.verticalCenter: parent.verticalCenter
                        horizontalAlignment: Text.AlignHCenter
                        text: parent.modelData.glyph
                        color: kb.theme.dark ? "#ffffff" : "#1b1b1b"
                        font.pixelSize: root.itemH * 0.42
                    }
                    Text {
                        x: kb.gap * 3 + root.itemH
                        anchors.verticalCenter: parent.verticalCenter
                        text: parent.modelData.label
                        color: kb.theme.dark ? "#ffffff" : "#1b1b1b"
                        font.pixelSize: root.itemH * 0.36
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.rightMargin: kb.gap * 2
                        anchors.verticalCenter: parent.verticalCenter
                        text: parent.modelData.sub ? "›" : parent.modelData.checked ? "✓" : ""
                        color: kb.theme.dark ? "#ffffff" : "#1b1b1b"
                        font.pixelSize: root.itemH * 0.42
                    }
                    TapHandler { id: t; onTapped: root.run(parent.modelData, list.kind) }
                }
            }
        }
    }

    MenuList {
        id: main
        items: root.mainItems
        current: kb.menu === "layout" || kb.menu === "more" ? kb.menu : ""
    }
    MenuList {
        x: root.menuW + kb.gap
        visible: kb.menu === "layout"
        kind: "layout"
        items: root.layoutItems
        current: kb.layoutName
    }
    MenuList {
        x: root.menuW + kb.gap
        visible: kb.menu === "more"
        kind: "more"
        items: root.moreItems
    }
}
