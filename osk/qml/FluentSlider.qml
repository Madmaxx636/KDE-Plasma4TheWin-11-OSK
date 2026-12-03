import QtQuick

// Windows-style slider: accent track and a ringed knob. `value` follows the finger; `committed` fires on release.
Item {
    id: slider
    property var kb
    property real from: 0
    property real to: 1
    property real value: 0
    signal committed(real value)

    function setFrom(px) {
        const f = Math.max(0, Math.min(1, (px - knob.width / 2) / (width - knob.width)));
        value = from + f * (to - from);
    }

    Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: 4
        radius: 2
        color: slider.kb.theme.dark ? "#66ffffff" : "#40000000"
    }
    Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: knob.x + knob.width / 2
        height: 4
        radius: 2
        color: slider.kb.theme.accent
    }
    Rectangle {
        id: knob
        width: slider.height * 0.42
        height: width
        radius: width / 2
        anchors.verticalCenter: parent.verticalCenter
        x: (slider.value - slider.from) / (slider.to - slider.from) * (slider.width - width)
        color: slider.kb.theme.accent
        border.width: width * 0.22
        border.color: slider.kb.theme.dark ? "#454545" : "#ffffff"
    }
    DragHandler {
        target: null
        yAxis.enabled: false
        onCentroidChanged: if (active) slider.setFrom(centroid.position.x)
        onActiveChanged: if (!active) slider.committed(slider.value)
    }
    TapHandler {
        onTapped: (point) => {
            slider.setFrom(point.position.x);
            slider.committed(slider.value);
        }
    }
}
