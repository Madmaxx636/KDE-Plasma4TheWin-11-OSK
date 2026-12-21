import QtQuick
import QtQuick.Window
import "themes.js" as T

// Full settings page, laid out like Windows Settings › Personalization › Text input.
Window {
    id: page
    property var kb
    transientParent: null        // a normal app window, not tied to the keyboard's panel surface
    title: "Touch keyboard settings"
    width: 1060
    height: 820
    minimumWidth: 720
    minimumHeight: 480
    color: dark ? "#202020" : "#f3f3f3"

    readonly property bool dark: kb.theme.dark
    readonly property color fg: dark ? "#ffffff" : "#1b1b1b"
    readonly property color sub: dark ? "#c5c5c5" : "#5f5f5f"
    readonly property color card: dark ? "#2b2b2b" : "#fbfbfb"
    readonly property color cardBorder: dark ? "#1affffff" : "#14000000"
    readonly property color divider: dark ? "#14ffffff" : "#0f000000"
    readonly property color linkColor: dark ? "#99ebff" : "#005fb8"
    readonly property real contentW: Math.min(width - 80, 1000)

    // ---------- building blocks ----------
    component Expander: Rectangle {
        id: ex
        property string glyph
        property string title
        property string subtitle
        property bool expanded: false
        default property alias content: body.data
        width: page.contentW
        height: visible ? header.height + (expanded ? body.height : 0) : 0
        radius: 6
        color: page.card
        border.width: 1
        border.color: page.cardBorder
        clip: true
        Item {
            id: header
            width: parent.width
            height: 68
            Text {
                x: 20
                anchors.verticalCenter: parent.verticalCenter
                text: ex.glyph
                color: page.fg
                font.pixelSize: 20
            }
            Column {
                x: 62
                anchors.verticalCenter: parent.verticalCenter
                Text { text: ex.title; color: page.fg; font.pixelSize: 14 }
                Text { visible: !!ex.subtitle; text: ex.subtitle; color: page.sub; font.pixelSize: 12 }
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: 22
                anchors.verticalCenter: parent.verticalCenter
                text: ex.expanded ? "⌃" : "⌄"
                color: page.fg
                font.pixelSize: 16
            }
            TapHandler { onTapped: ex.expanded = !ex.expanded }
        }
        Column {
            id: body
            y: header.height
            width: parent.width
        }
    }

    component SettingRow: Item {
        id: row
        property string label
        property string detail
        property real indent: 62
        default property alias control: slot.data
        width: parent ? parent.width : 0
        height: visible ? Math.max(62, slot.childrenRect.height + 20) : 0
        Rectangle { width: parent.width; height: 1; color: page.divider }
        Column {
            x: row.indent
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - row.indent - slot.width - 40
            Text { text: row.label; color: page.fg; font.pixelSize: 14; width: parent.width; wrapMode: Text.Wrap }
            Text { visible: !!row.detail; text: row.detail; color: page.sub; font.pixelSize: 12; width: parent.width; wrapMode: Text.Wrap }
        }
        Item {
            id: slot
            anchors.right: parent.right
            anchors.rightMargin: 22
            anchors.verticalCenter: parent.verticalCenter
            width: childrenRect.width
            height: childrenRect.height
        }
    }

    component Button: Rectangle {
        id: btn
        property string text
        signal clicked
        width: Math.max(120, label.implicitWidth + 32)
        height: 34
        radius: 5
        color: bt.pressed ? (page.dark ? "#1affffff" : "#0d000000") : (page.dark ? "#2dffffff" : "#ffffff")
        border.width: 1
        border.color: page.cardBorder
        Text { id: label; anchors.centerIn: parent; text: btn.text; color: page.fg; font.pixelSize: 14 }
        TapHandler { id: bt; onTapped: btn.clicked() }
    }

    component Check: Row {
        id: ck
        property bool checked
        property string text
        signal toggled(bool checked)
        spacing: 12
        Rectangle {
            width: 20
            height: 20
            radius: 4
            anchors.verticalCenter: parent.verticalCenter
            color: ck.checked ? page.kb.theme.accent : "transparent"
            border.width: ck.checked ? 0 : 1
            border.color: page.fg
            Text {
                anchors.centerIn: parent
                visible: ck.checked
                text: "✓"
                color: page.kb.theme.accentText
                font.pixelSize: 14
            }
        }
        Text { anchors.verticalCenter: parent.verticalCenter; text: ck.text; color: page.fg; font.pixelSize: 14 }
        TapHandler { onTapped: ck.toggled(!ck.checked) }
    }

    // ---------- page ----------
    Flickable {
        anchors.fill: parent
        contentHeight: col.height + 60
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        Column {
            id: col
            x: (page.width - page.contentW) / 2
            y: 28
            spacing: 6

            Row {
                spacing: 14
                bottomPadding: 10
                Text { text: "Personalization"; color: page.sub; font.pixelSize: 28; font.weight: Font.DemiBold }
                Text { text: "›"; color: page.sub; font.pixelSize: 24; anchors.verticalCenter: parent.verticalCenter }
                Text { text: "Text input"; color: page.fg; font.pixelSize: 28; font.weight: Font.DemiBold }
            }
            Text {
                text: "Choose a theme for the touch keyboard, emoji and more, and handwriting."
                color: page.fg
                font.pixelSize: 14
                bottomPadding: 14
            }

            // Preview + try-out card
            Row {
                spacing: 40
                bottomPadding: 22

                Rectangle {   // preview: a little desktop with the keyboard and emoji panel in the current theme
                    width: 420
                    height: 270
                    radius: 10
                    color: "#111111"
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 6
                        radius: 6
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#7fb4e8" }
                            GradientStop { position: 0.55; color: "#cfd9e6" }
                            GradientStop { position: 0.56; color: "#c98a5a" }
                            GradientStop { position: 1; color: "#8a5a3a" }
                        }
                        ThemeSwatch {   // keyboard card
                            x: parent.width * 0.1
                            y: parent.height * 0.3
                            width: parent.width * 0.38
                            height: width / 1.8
                            kb: page.kb
                            t: page.kb.theme
                            border.width: 0
                            Rectangle {
                                anchors.top: parent.top
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.topMargin: 8
                                width: parent.width * 0.7
                                height: 3
                                radius: 1.5
                                color: page.kb.theme.text
                                opacity: 0.5
                            }
                        }
                        Rectangle {   // emoji panel card
                            x: parent.width * 0.52
                            y: parent.height * 0.16
                            width: parent.width * 0.32
                            height: parent.height * 0.62
                            radius: 6
                            color: typeof page.kb.theme.bg === "string" ? page.kb.theme.bg : page.kb.theme.bg[1]
                            Grid {
                                anchors.centerIn: parent
                                columns: 6
                                spacing: 4
                                Repeater {
                                    model: ["#f7c948", "#f0629b", "#f7c948", "#f0629b", "#c46ae8", "#f2603b",
                                            "#ffffff", "#f7c948", "#f7c948", "#f2603b", "#ffffff", "#5b6ef5",
                                            page.kb.theme.key, page.kb.theme.key, page.kb.theme.key,
                                            page.kb.theme.key, page.kb.theme.key, page.kb.theme.key]
                                    Rectangle {
                                        required property string modelData
                                        required property int index
                                        width: 14
                                        height: index < 12 ? 14 : 18
                                        radius: index < 12 ? 7 : 3
                                        color: modelData
                                    }
                                }
                            }
                        }
                        Rectangle {   // handwriting button
                            x: parent.width * 0.27
                            y: parent.height * 0.72
                            width: 54
                            height: 40
                            radius: 6
                            color: typeof page.kb.theme.bg === "string" ? page.kb.theme.bg : page.kb.theme.bg[0]
                            Rectangle {
                                anchors.centerIn: parent
                                width: 22; height: 22; radius: 11
                                color: page.kb.theme.swatch
                            }
                        }
                    }
                }

                Rectangle {   // try it out
                    width: page.contentW - 460
                    height: 210
                    anchors.verticalCenter: parent.verticalCenter
                    radius: 8
                    color: page.card
                    border.width: 1
                    border.color: page.cardBorder
                    Column {
                        anchors.fill: parent
                        anchors.margins: 22
                        spacing: 16
                        Rectangle {
                            width: parent.width
                            height: 36
                            radius: 5
                            color: page.dark ? "#1effffff" : "#ffffff"
                            border.width: 1
                            border.color: page.cardBorder
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: tryField.activeFocus ? 2 : 1
                                color: tryField.activeFocus ? page.kb.theme.accent : page.sub
                            }
                            TextInput {
                                id: tryField
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 12
                                verticalAlignment: TextInput.AlignVCenter
                                color: page.fg
                                selectionColor: page.kb.theme.accent
                                font.pixelSize: 14
                                clip: true
                                onActiveFocusChanged: if (activeFocus) page.kb.visible = true
                                Text {
                                    visible: !tryField.text && !tryField.activeFocus
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Try out your setup"
                                    color: page.sub
                                    font.pixelSize: 14
                                }
                            }
                        }
                        Row {
                            spacing: 14
                            Text { text: "☺︎"; color: page.fg; font.pixelSize: 18; anchors.verticalCenter: parent.verticalCenter }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: "Emoji and more"
                                color: page.linkColor
                                font.pixelSize: 14
                                TapHandler { onTapped: { page.kb.visible = true; page.kb.openView("panel"); } }
                            }
                        }
                        Row {
                            spacing: 14
                            Text { text: "✎︎"; color: page.fg; font.pixelSize: 18; anchors.verticalCenter: parent.verticalCenter }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: "Handwriting"
                                color: page.linkColor
                                font.pixelSize: 14
                                TapHandler {
                                    onTapped: {
                                        page.kb.set("inputMode", "inputMode", "handwriting");
                                        page.kb.openView("keys");
                                        page.kb.visible = true;
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Expander {
                glyph: "◐"
                title: "Theme"
                Item {
                    width: parent.width
                    height: themeGrid.height + 40
                    Rectangle { width: parent.width; height: 1; color: page.divider }
                    Grid {
                        id: themeGrid
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 20
                        columns: 4
                        spacing: 22
                        Repeater {
                            model: T.list
                            ThemeSwatch {
                                required property var modelData
                                width: 200
                                height: 106
                                kb: page.kb
                                t: modelData
                                onPicked: page.kb.set("themeId", "theme", t.id)
                            }
                        }
                    }
                }
            }

            Expander {
                glyph: "⌨︎"
                title: "Touch keyboard"
                expanded: true
                SettingRow {
                    label: "Show the touch keyboard"
                    detail: osk.showMode === "never" ? "Open it from the panel icon or a shortcut"
                          : osk.imConnected ? "Opens when you tap a text field" + (osk.showMode === "touch" ? " with touch or a pen" : "")
                          : osk.isPlasma ? "Connecting to Plasma…" : "Waiting for your compositor to offer an input method…"
                    FluentCombo {
                        kb: page.kb
                        width: 260
                        options: osk.isPlasma ? [["never", "Never"], ["touch", "When using touch"], ["always", "Always"]]
                                              : [["never", "Never"], ["always", "When I tap a text field"]]
                        value: osk.showMode
                        onActivated: (v) => osk.setShowMode(v)
                    }
                }
                SettingRow {
                    label: "Keyboard size"
                    FluentSlider {
                        kb: page.kb
                        width: 330
                        height: 36
                        from: 0.7
                        to: 1.4
                        value: page.kb.sizeScale
                        onCommitted: (v) => page.kb.set("sizeScale", "scale", Math.round(v * 100) / 100)
                    }
                }
                Item {   // checkbox rows sit where the label would be, like Windows
                    width: parent.width
                    height: 62
                    Rectangle { width: parent.width; height: 1; color: page.divider }
                    Check {
                        x: 62
                        anchors.verticalCenter: parent.verticalCenter
                        checked: page.kb.keyBackground
                        text: "Show key background"
                        onToggled: (c) => page.kb.set("keyBackground", "keyBackground", c)
                    }
                }
                SettingRow {
                    label: "Key text size"
                    FluentCombo {
                        kb: page.kb
                        width: 200
                        options: [["small", "Small"], ["medium", "Medium"], ["large", "Large"]]
                        value: page.kb.textSize
                        onActivated: (v) => page.kb.set("textSize", "textSize", v)
                    }
                }
                SettingRow {
                    label: "View your changes"
                    Button {
                        text: "Open keyboard"
                        onClicked: { page.kb.openView("keys"); page.kb.visible = true; }
                    }
                }
                SettingRow {
                    visible: osk.isPlasma          // the panel button is a Plasma widget
                    label: "Related links"
                    indent: 22
                    Text {
                        text: osk.panelIcon ? "Remove touch keyboard icon from panel" : "Show touch keyboard icon in panel"
                        color: page.linkColor
                        font.pixelSize: 14
                        TapHandler { onTapped: osk.setPanelIcon(!osk.panelIcon) }
                    }
                }
            }

            Expander {
                glyph: "⚙︎"
                title: "Layout and keys"
                subtitle: "Default layout, the " + osk.distro.name + " key, where the keyboard sits"
                SettingRow {
                    label: "Keyboard layout"
                    FluentCombo {
                        kb: page.kb
                        width: 200
                        options: [["touch", "Default"], ["small", "Small"], ["split", "Split"],
                                  ["full", "Traditional"], ["gamepad", "Gamepad"]]
                        value: page.kb.layoutName
                        onActivated: (v) => page.kb.chooseLayout(v)
                    }
                }
                SettingRow {
                    label: "Meta key shows"
                    detail: "The key that opens the application launcher"
                    FluentCombo {
                        kb: page.kb
                        width: 200
                        options: [["distro", osk.distro.name + " logo"], ["kde", "KDE Plasma logo"],
                                  ["super", "Super"], ["meta", "Meta"]]
                        value: page.kb.metaKey
                        onActivated: (v) => page.kb.set("metaKey", "metaKey", v)
                    }
                }
                SettingRow {
                    label: "Position"
                    detail: "Docked keeps windows out from under the keyboard"
                    FluentCombo {
                        kb: page.kb
                        width: 200
                        options: [[true, "Docked"], [false, "Floating"]]
                        value: page.kb.docked
                        onActivated: (v) => page.kb.set("docked", "docked", v)
                    }
                }
                SettingRow {
                    label: "Start at login"
                    detail: "Starts hidden, ready for the panel icon or a shortcut"
                    FluentToggle {
                        kb: page.kb
                        checked: osk.autostart
                        onToggled: (c) => osk.setAutostart(c)
                    }
                }
            }

            Expander {
                glyph: "Aa"
                title: "Typing"
                subtitle: "Suggestions, autocorrect and capitals" + (osk.spellLanguage ? " · dictionary: " + osk.spellLanguage : "")
                SettingRow {
                    label: "Show text suggestions when typing on the touch keyboard"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.assistSuggest
                        onToggled: (c) => page.kb.set("assistSuggest", "assistSuggest", c)
                    }
                }
                SettingRow {
                    label: "Autocorrect misspelled words"
                    detail: "Press Backspace straight after a correction to undo it; that word won't be corrected again"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.assistAutocorrect
                        onToggled: (c) => page.kb.set("assistAutocorrect", "assistAutocorrect", c)
                    }
                }
                SettingRow {
                    label: "Capitalize the first letter of each sentence"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.assistCaps
                        onToggled: (c) => page.kb.set("assistCaps", "assistCaps", c)
                    }
                }
                SettingRow {
                    label: "Add a period after I double-tap the Spacebar"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.assistPeriod
                        onToggled: (c) => page.kb.set("assistPeriod", "assistPeriod", c)
                    }
                }
                SettingRow {
                    label: "Use all uppercase letters when I double-tap Shift"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.capsDoubleTap
                        onToggled: (c) => page.kb.set("capsDoubleTap", "capsDoubleTap", c)
                    }
                }
                SettingRow {
                    label: "Spelling language"
                    detail: osk.dictionaryStatus === "downloading…" ? "Downloading the dictionary…"
                          : osk.spellLanguage ? "Using the " + osk.spellLanguage + " dictionary. Others download by themselves when chosen."
                          : "No dictionary available for this language"
                    FluentCombo {
                        kb: page.kb
                        width: 300
                        options: osk.spellLanguages.map((l) => [l.id, l.name])
                        value: osk.spellLanguageSetting
                        onActivated: (v) => osk.setSpellLanguage(v)
                    }
                }
                SettingRow {
                    label: "Learned words"
                    detail: "Words you use most are suggested first; words you keep are added to your dictionary"
                    Button {
                        text: "Clear"
                        onClicked: osk.clearLearnedWords()
                    }
                }
            }

            Expander {
                glyph: "⟳"
                title: "Updates"
                subtitle: osk.updatesAllowed ? "Quietly keeps this keyboard up to date" : "Managed by your distribution"
                visible: osk.updatesAllowed
                SettingRow {
                    label: "Update automatically"
                    detail: (osk.updateStatus || "Checks once a day, in the background") + ". Updates install for you only, and need no password."
                    FluentToggle {
                        kb: page.kb
                        checked: osk.autoUpdate
                        onToggled: (c) => osk.setAutoUpdate(c)
                    }
                }
            }

            Expander {
                glyph: "♪"
                title: "Key sounds"
                SettingRow {
                    label: "Play key sounds as I type"
                    FluentToggle {
                        kb: page.kb
                        checked: page.kb.soundOn
                        onToggled: (c) => page.kb.set("soundOn", "sound", c)
                    }
                }
                SettingRow {
                    label: "Sound"
                    detail: page.kb.soundPack === "custom" ? "Your WAV files in " + osk.customSoundDir : ""
                    FluentCombo {
                        kb: page.kb
                        width: 200
                        options: osk.soundPacks.map((p) => [p.id, p.name])
                        value: page.kb.soundPack
                        onActivated: (v) => { page.kb.set("soundPack", "soundPack", v); previewDelay.restart(); }
                    }
                }
                SettingRow {
                    label: "Volume"
                    FluentSlider {
                        kb: page.kb
                        width: 330
                        height: 36
                        from: 0.05
                        to: 1
                        value: page.kb.soundVolume
                        onCommitted: (v) => { page.kb.set("soundVolume", "soundVolume", Math.round(v * 100) / 100); page.kb.click("key", true); }
                    }
                }
            }

            Text {
                visible: osk.isPlasma
                text: "Related settings"
                color: page.fg
                font.pixelSize: 14
                font.weight: Font.DemiBold
                topPadding: 22
                bottomPadding: 6
            }
            Rectangle {
                visible: osk.isPlasma
                width: page.contentW
                height: visible ? 68 : 0
                radius: 6
                color: relTap.pressed ? page.divider : page.card
                border.width: 1
                border.color: page.cardBorder
                Text { x: 20; anchors.verticalCenter: parent.verticalCenter; text: "⌨︎"; color: page.fg; font.pixelSize: 20 }
                Column {
                    x: 62
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: "Typing settings"; color: page.fg; font.pixelSize: 14 }
                    Text { text: "Keyboard layouts, key repeat, hardware keyboard (System Settings)"; color: page.sub; font.pixelSize: 12 }
                }
                Text {
                    anchors.right: parent.right
                    anchors.rightMargin: 22
                    anchors.verticalCenter: parent.verticalCenter
                    text: "›"
                    color: page.fg
                    font.pixelSize: 20
                }
                TapHandler { id: relTap; onTapped: osk.openKeyboardSystemSettings() }
            }
        }
    }

    Timer { id: previewDelay; interval: 250; onTriggered: page.kb.click("key", true) }
}
