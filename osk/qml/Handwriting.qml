import QtQuick
import org.kde.kirigami as Kirigami

// "Write here" pad: ink is recognised (offline, Tesseract) after a short pause and typed into the app.
Item {
    id: root
    property var kb
    property var strokes: []
    property string status: ""
    property bool showExtras: false
    readonly property real btnW: kb.keyH * 0.95
    property int count: 0                 // strokes is mutated in place, so track its length here
    readonly property bool empty: count === 0

    function clear() {
        strokes = [];
        count = 0;
        ink.requestPaint();
    }
    function recognise() {
        if (empty)
            return;
        const text = osk.recognize(JSON.stringify(strokes), pad.width, pad.height);
        clear();
        if (text) {
            osk.typeText(text + " ", 0);
            status = text;
        } else {
            status = "Couldn't read that, try again";
        }
    }

    Rectangle {
        id: pad
        x: kb.sidePad
        y: kb.gap
        width: parent.width - 2 * kb.sidePad - root.btnW - kb.gap
        height: parent.height - 2 * kb.gap
        radius: kb.radius * 1.5
        color: kb.keyBackground ? kb.theme.key : "transparent"
        border.width: 1
        border.color: kb.theme.keyBorder

        Rectangle {   // baseline
            x: 0
            y: parent.height * 0.68
            width: parent.width
            height: 1
            color: kb.theme.hint
            opacity: 0.6
        }
        Text {
            visible: root.empty
            x: kb.keyH * 0.25
            anchors.bottom: parent.top
            anchors.bottomMargin: -parent.height * 0.7
            text: "Write here"
            color: kb.theme.hint
            opacity: 0.7
            font.pixelSize: parent.height * 0.36
            font.weight: Font.Light
        }
        Text {
            visible: root.empty && root.status !== ""
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.margins: kb.gap * 2
            text: root.status
            color: kb.theme.hint
            font.pixelSize: kb.keyH * 0.2
        }

        Canvas {
            id: ink
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d");
                ctx.clearRect(0, 0, width, height);
                ctx.strokeStyle = kb.theme.text;
                ctx.lineWidth = Math.max(3, kb.keyH * 0.05);
                ctx.lineCap = "round";
                ctx.lineJoin = "round";
                for (const s of root.strokes) {
                    ctx.beginPath();
                    ctx.moveTo(s[0][0], s[0][1]);
                    for (let i = 1; i < s.length; i++)
                        ctx.lineTo(s[i][0], s[i][1]);
                    if (s.length === 1)
                        ctx.lineTo(s[0][0] + 0.5, s[0][1] + 0.5);
                    ctx.stroke();
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            onPressed: (m) => {
                pause.stop();
                root.status = "";
                root.strokes.push([[m.x, m.y]]);
                root.count = root.strokes.length;
                ink.requestPaint();
            }
            onPositionChanged: (m) => {
                if (root.strokes.length) {
                    root.strokes[root.strokes.length - 1].push([m.x, m.y]);
                    ink.requestPaint();
                }
            }
            onReleased: pause.restart()
        }
        Timer { id: pause; interval: 900; onTriggered: root.recognise() }

        // "⋯" extras: space and common punctuation
        Row {
            visible: root.showExtras
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: kb.gap
            spacing: kb.gap / 2
            Repeater {
                model: ["Space", ",", ".", "?", "!", "'", "@"]
                Rectangle {
                    required property string modelData
                    width: modelData === "Space" ? kb.keyH * 1.4 : kb.keyH * 0.7
                    height: kb.keyH * 0.6
                    radius: kb.radius
                    color: xt.pressed ? kb.theme.pressed : kb.theme.fnKey
                    border.width: 1
                    border.color: kb.theme.keyBorder
                    Text {
                        anchors.centerIn: parent
                        text: parent.modelData
                        color: kb.theme.text
                        font.pixelSize: kb.keyH * 0.24 * kb.textScale
                    }
                    TapHandler {
                        id: xt
                        onTapped: { root.recognise(); osk.typeText(parent.modelData === "Space" ? " " : parent.modelData, 0); }
                    }
                }
            }
        }
    }

    // Right column: backspace, enter, more
    Column {
        anchors.right: parent.right
        anchors.rightMargin: kb.sidePad
        y: kb.gap
        spacing: kb.gap
        Repeater {
            model: [["backspace", "BACKSPACE"], ["enter", "ENTER"], ["", "MORE"]]
            Rectangle {
                required property var modelData
                width: root.btnW
                height: (root.height - 4 * kb.gap) / 3
                radius: kb.radius
                color: bt.pressed || (modelData[1] === "MORE" && root.showExtras) ? kb.theme.pressed
                     : kb.keyBackground ? kb.theme.fnKey : "transparent"
                border.width: 1
                border.color: kb.theme.keyBorder
                KeyIcon {
                    visible: parent.modelData[0] !== ""
                    anchors.centerIn: parent
                    name: parent.modelData[0]
                    size: kb.keyH * 0.34 * kb.textScale
                    color: kb.theme.text
                }
                Text {
                    visible: parent.modelData[0] === ""
                    anchors.centerIn: parent
                    text: "⋯"
                    color: kb.theme.text
                    font.pixelSize: kb.keyH * 0.3
                }
                TapHandler {
                    id: bt
                    onPressedChanged: if (pressed) kb.click(parent.modelData[1] === "BACKSPACE" ? "back" : parent.modelData[1] === "ENTER" ? "enter" : "mod")
                    onTapped: {
                        const k = parent.modelData[1];
                        if (k === "MORE") {
                            root.showExtras = !root.showExtras;
                        } else if (k === "BACKSPACE" && !root.empty) {
                            root.strokes.pop();       // undo the last stroke before deleting text
                            root.count = root.strokes.length;
                            ink.requestPaint();
                        } else {
                            root.recognise();
                            osk.tapKey(k, 0);
                        }
                    }
                }
            }
        }
    }
}
