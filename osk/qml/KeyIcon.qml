import QtQuick
import QtQuick.Shapes

// Thin outline key glyphs in the style of the Windows 11 touch keyboard, drawn on a 24×24 grid.
//   shift: outline arrow; filled when Shift is on; filled with a bar underneath for Caps Lock
//   enter: return arrow;  backspace: tag with an ×
Item {
    id: icon
    property string name
    property color color: "white"
    property bool filled: false
    property bool underline: false
    property real size: 24
    width: size
    height: size

    readonly property real u: size / 24
    readonly property real sw: Math.max(1.2, size / 16)

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer

        // Shift arrow
        ShapePath {
            strokeColor: icon.name === "shift" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: icon.name === "shift" && icon.filled ? icon.color : "transparent"
            joinStyle: ShapePath.RoundJoin
            startX: 12 * icon.u; startY: 3 * icon.u
            PathLine { x: 21 * icon.u; y: 12.5 * icon.u }
            PathLine { x: 16 * icon.u; y: 12.5 * icon.u }
            PathLine { x: 16 * icon.u; y: (icon.underline ? 17.5 : 20) * icon.u }
            PathLine { x: 8 * icon.u; y: (icon.underline ? 17.5 : 20) * icon.u }
            PathLine { x: 8 * icon.u; y: 12.5 * icon.u }
            PathLine { x: 3 * icon.u; y: 12.5 * icon.u }
            PathLine { x: 12 * icon.u; y: 3 * icon.u }
        }
        // Caps Lock bar
        ShapePath {
            strokeColor: icon.name === "shift" && icon.underline ? icon.color : "transparent"
            strokeWidth: icon.sw
            capStyle: ShapePath.RoundCap
            startX: 8 * icon.u; startY: 21 * icon.u
            PathLine { x: 16 * icon.u; y: 21 * icon.u }
        }

        // Enter: down from the top right, then left to an arrowhead
        ShapePath {
            strokeColor: icon.name === "enter" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 20 * icon.u; startY: 5 * icon.u
            PathLine { x: 20 * icon.u; y: 14 * icon.u }
            PathLine { x: 4.5 * icon.u; y: 14 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "enter" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 9 * icon.u; startY: 9.5 * icon.u
            PathLine { x: 4.5 * icon.u; y: 14 * icon.u }
            PathLine { x: 9 * icon.u; y: 18.5 * icon.u }
        }


        // ---- panel and tab icons (drawn here so they look right on any desktop, with or without an icon theme) ----
        ShapePath {
            strokeColor: icon.name === "close" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 6 * icon.u; startY: 6 * icon.u
            PathLine { x: 18 * icon.u; y: 18 * icon.u }
            PathMove { x: 18 * icon.u; y: 6 * icon.u }
            PathLine { x: 6 * icon.u; y: 18 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "back" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 19 * icon.u; startY: 12 * icon.u
            PathLine { x: 5 * icon.u; y: 12 * icon.u }
            PathMove { x: 11 * icon.u; y: 6 * icon.u }
            PathLine { x: 5 * icon.u; y: 12 * icon.u }
            PathLine { x: 11 * icon.u; y: 18 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "history" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathAngleArc { centerX: 12 * icon.u; centerY: 12 * icon.u; radiusX: 8.5 * icon.u; radiusY: 8.5 * icon.u; startAngle: 0; sweepAngle: 360 }
            PathMove { x: 12 * icon.u; y: 7 * icon.u }
            PathLine { x: 12 * icon.u; y: 12 * icon.u }
            PathLine { x: 15.5 * icon.u; y: 14 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "search" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathAngleArc { centerX: 10.5 * icon.u; centerY: 10.5 * icon.u; radiusX: 6.5 * icon.u; radiusY: 6.5 * icon.u; startAngle: 0; sweepAngle: 360 }
            PathMove { x: 15.3 * icon.u; y: 15.3 * icon.u }
            PathLine { x: 20.5 * icon.u; y: 20.5 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "paste" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 8 * icon.u; startY: 5 * icon.u
            PathLine { x: 6 * icon.u; y: 5 * icon.u }
            PathLine { x: 6 * icon.u; y: 20 * icon.u }
            PathLine { x: 18 * icon.u; y: 20 * icon.u }
            PathLine { x: 18 * icon.u; y: 5 * icon.u }
            PathLine { x: 16 * icon.u; y: 5 * icon.u }
            PathMove { x: 9 * icon.u; y: 3.5 * icon.u }
            PathLine { x: 15 * icon.u; y: 3.5 * icon.u }
            PathLine { x: 15 * icon.u; y: 6.5 * icon.u }
            PathLine { x: 9 * icon.u; y: 6.5 * icon.u }
            PathLine { x: 9 * icon.u; y: 3.5 * icon.u }
            PathMove { x: 9 * icon.u; y: 11 * icon.u }
            PathLine { x: 15 * icon.u; y: 11 * icon.u }
            PathMove { x: 9 * icon.u; y: 15 * icon.u }
            PathLine { x: 15 * icon.u; y: 15 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "dock" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 4 * icon.u; startY: 5 * icon.u
            PathLine { x: 20 * icon.u; y: 5 * icon.u }
            PathLine { x: 20 * icon.u; y: 19 * icon.u }
            PathLine { x: 4 * icon.u; y: 19 * icon.u }
            PathLine { x: 4 * icon.u; y: 5 * icon.u }
            PathMove { x: 4 * icon.u; y: 14 * icon.u }
            PathLine { x: 20 * icon.u; y: 14 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "float" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 5 * icon.u; startY: 4 * icon.u
            PathLine { x: 19 * icon.u; y: 4 * icon.u }
            PathLine { x: 19 * icon.u; y: 13 * icon.u }
            PathLine { x: 5 * icon.u; y: 13 * icon.u }
            PathLine { x: 5 * icon.u; y: 4 * icon.u }
            PathMove { x: 7 * icon.u; y: 18 * icon.u }
            PathLine { x: 17 * icon.u; y: 18 * icon.u }
        }

        // Up / Down chevrons
        ShapePath {
            strokeColor: icon.name === "up" || icon.name === "down" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            startX: 6 * icon.u; startY: (icon.name === "up" ? 14.5 : 9.5) * icon.u
            PathLine { x: 12 * icon.u; y: (icon.name === "up" ? 8.5 : 15.5) * icon.u }
            PathLine { x: 18 * icon.u; y: (icon.name === "up" ? 14.5 : 9.5) * icon.u }
        }

        // Backspace: left-pointing tag with an ×
        ShapePath {
            strokeColor: icon.name === "backspace" ? icon.color : "transparent"
            strokeWidth: icon.sw
            fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin
            startX: 8.5 * icon.u; startY: 6 * icon.u
            PathLine { x: 21 * icon.u; y: 6 * icon.u }
            PathLine { x: 21 * icon.u; y: 18 * icon.u }
            PathLine { x: 8.5 * icon.u; y: 18 * icon.u }
            PathLine { x: 2.5 * icon.u; y: 12 * icon.u }
            PathLine { x: 8.5 * icon.u; y: 6 * icon.u }
        }
        ShapePath {
            strokeColor: icon.name === "backspace" ? icon.color : "transparent"
            strokeWidth: icon.sw
            capStyle: ShapePath.RoundCap
            startX: 11.5 * icon.u; startY: 9.5 * icon.u
            PathLine { x: 16.5 * icon.u; y: 14.5 * icon.u }
            PathMove { x: 16.5 * icon.u; y: 9.5 * icon.u }
            PathLine { x: 11.5 * icon.u; y: 14.5 * icon.u }
        }
    }
}
