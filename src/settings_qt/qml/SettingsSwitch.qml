import QtQuick
import QtQuick.Controls.Basic

Switch {
    id: control
    implicitWidth: Theme.controlHeight + 2 * Theme.unit
    implicitHeight: Theme.controlHeight
    padding: Theme.unit
    hoverEnabled: true

    contentItem: Item {}
    indicator: Rectangle {
        anchors.centerIn: parent
        implicitWidth: control.implicitWidth - 2 * Theme.unit
        implicitHeight: Theme.padding + Theme.unit
        radius: height / 2
        color: control.checked ? Theme.accent : control.hovered ? Theme.hover : "transparent"
        border.color: control.checked ? Theme.accent : Theme.muted
        border.width: Theme.line
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            x: control.checked ? parent.width - width - Theme.unit : Theme.unit
            width: Theme.gap
            height: width
            radius: width / 2
            color: control.checked ? Theme.accentInk : Theme.ink
            Behavior on x {
                NumberAnimation {
                    duration: Theme.hoverDuration
                    easing.type: Easing.BezierSpline
                    easing.bezierCurve: Theme.curve
                }
            }
        }
    }
    background: ControlFrame {
        visible: control.visualFocus
        highlighted: true
        color: "transparent"
    }
}
