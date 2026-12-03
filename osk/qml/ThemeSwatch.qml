import QtQuick

// One theme in a gallery: the theme's background with an "Aa" key and an accent circle.
Rectangle {
    id: sw
    property var kb
    property var t                       // theme object from themes.js
    readonly property bool gradientBg: typeof t.bg !== "string"
    readonly property bool selected: kb.themeId === t.id
    signal picked

    radius: kb.radius * 1.5
    color: gradientBg ? "transparent" : t.bg
    border.width: selected ? 3 : 1
    border.color: selected ? kb.theme.accent : kb.theme.keyBorder

    Rectangle {
        anchors.fill: parent
        anchors.margins: parent.border.width
        radius: parent.radius
        visible: sw.gradientBg
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: sw.gradientBg ? sw.t.bg[0] : "black" }
            GradientStop { position: 0.5; color: sw.gradientBg ? sw.t.bg[1] : "black" }
            GradientStop { position: 1; color: sw.gradientBg ? sw.t.bg[2] : "black" }
        }
    }
    Rectangle {   // "Aa" key
        x: parent.width * 0.12
        anchors.verticalCenter: parent.verticalCenter
        width: parent.height * 0.55
        height: width
        radius: sw.kb.radius
        color: sw.t.key
        border.width: 1
        border.color: sw.t.keyBorder
        Text {
            anchors.centerIn: parent
            text: "Aa"
            color: sw.t.text
            font.pixelSize: parent.height * 0.42
        }
    }
    Rectangle {   // accent circle
        anchors.right: parent.right
        anchors.rightMargin: parent.width * 0.12
        anchors.verticalCenter: parent.verticalCenter
        width: parent.height * 0.62
        height: width
        radius: width / 2
        color: sw.t.swatch
    }
    TapHandler { onTapped: sw.picked() }
}
