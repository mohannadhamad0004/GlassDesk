import QtQuick
import QtQuick.Controls.Basic

Slider {
    id: control
    signal committed(int amount)
    property bool commitWhileDragging: false
    stepSize: 1
    snapMode: Slider.SnapAlways
    implicitHeight: Theme.controlHeight
    implicitWidth: Theme.controlHeight * 5
    leftPadding: Theme.unit
    rightPadding: Theme.unit
    hoverEnabled: true
    onMoved: {
        if (commitWhileDragging || !pressed)
            committed(Math.round(value))
    }
    onPressedChanged: {
        if (!commitWhileDragging && !pressed)
            committed(Math.round(value))
    }

    background: Item {
        ControlFrame {
            anchors.fill: parent
            highlighted: true
            visible: control.visualFocus
            color: "transparent"
        }
        Rectangle {
            x: control.leftPadding + thumb.width / 2
            width: control.availableWidth - thumb.width
            anchors.verticalCenter: parent.verticalCenter
            height: Theme.unit
            radius: height / 2
            color: Theme.border
            Rectangle {
                width: control.visualPosition * parent.width
                height: parent.height
                radius: parent.radius
                color: Theme.accent
            }
        }
    }
    handle: Rectangle {
        id: thumb
        x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
        y: (control.height - height) / 2
        implicitWidth: Theme.iconSize
        implicitHeight: implicitWidth
        radius: width / 2
        color: Theme.base
        border.color: Theme.focus
        border.width: Theme.line
        Rectangle {
            anchors.centerIn: parent
            width: Theme.unit * 2
            height: width
            radius: width / 2
            color: Theme.accent
        }
    }
}
