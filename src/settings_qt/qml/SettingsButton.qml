import QtQuick
import QtQuick.Controls.Basic

Button {
    id: control
    property string glyph: ""
    property bool selected: false
    property bool quiet: false
    property color scrim: "transparent"
    implicitHeight: Theme.controlHeight
    hoverEnabled: true
    spacing: Theme.gap
    padding: Theme.gap
    font.family: Theme.fontFamily
    font.pixelSize: Theme.bodySize

    contentItem: Item {
        implicitWidth: label.implicitWidth + (icon.visible ? icon.implicitWidth + control.spacing : 0)
        implicitHeight: Math.max(label.implicitHeight, icon.implicitHeight)
        FluentIcon {
            id: icon
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            visible: control.glyph !== ""
            text: control.glyph
            color: label.color
        }
        Text {
            id: label
            anchors.left: icon.visible ? icon.right : parent.left
            anchors.leftMargin: icon.visible ? control.spacing : 0
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            horizontalAlignment: icon.visible ? Text.AlignLeft : Text.AlignHCenter
            text: control.text
            font: control.font
            elide: Text.ElideRight
            color: control.selected ? Theme.accentInk : control.enabled ? Theme.ink : Theme.muted
        }
    }

    background: ControlFrame {
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            z: -1
            color: control.scrim
        }
        highlighted: control.visualFocus
        border.color: highlighted && control.selected ? Theme.accentInk
                      : highlighted ? Theme.focus : control.quiet ? "transparent" : Theme.border
        color: control.selected ? Theme.accent
             : control.hovered || control.down ? Theme.hover
             : control.quiet ? "transparent" : Theme.panel
    }

    transform: [
        Translate {
            y: control.hovered && !control.down ? design.motion.hover_lift : 0
            Behavior on y {
                NumberAnimation {
                    duration: Theme.hoverDuration
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: Theme.curve
                }
            }
        },
        Scale {
            origin.x: control.width / 2
            origin.y: control.height / 2
            xScale: control.down ? design.motion.press_scale : 1
            yScale: xScale
            Behavior on xScale {
                NumberAnimation {
                    duration: Theme.hoverDuration
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: Theme.curve
                }
            }
        }
    ]
}
