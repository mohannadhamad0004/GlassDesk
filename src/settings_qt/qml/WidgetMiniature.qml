import QtQuick
import QtQuick.Layouts

ControlFrame {
    id: sample
    required property string widget
    implicitWidth: Theme.iconSize * 4
    implicitHeight: Theme.controlHeight
    color: Theme.micaScrim
    clip: true

    Text {
        visible: sample.widget === "Clock" || sample.widget === "Date"
        anchors.centerIn: parent
        text: sample.widget === "Clock" ? "10:08" : "FRI 18"
        color: Theme.ink
        font.family: Theme.fontFamily
        font.pixelSize: Theme.titleSize
        font.weight: design.type.clock.weight
    }
    Grid {
        visible: sample.widget === "Calendar"
        anchors.centerIn: parent
        columns: 7
        spacing: Theme.unit
        Repeater {
            model: 14
            Rectangle {
                required property int index
                width: Theme.unit
                height: width
                radius: width / 2
                color: index === 9 ? Theme.accent : Theme.muted
            }
        }
    }
    Row {
        visible: sample.widget === "Performance"
        anchors.centerIn: parent
        spacing: Theme.unit
        Repeater {
            model: [2, 3, 2, 5, 4, 6, 5]
            Rectangle {
                required property int modelData
                anchors.bottom: parent.bottom
                width: Theme.unit
                height: Theme.unit * modelData
                radius: width / 2
                color: design.color.chart.cpu
            }
        }
    }
    FluentIcon {
        visible: ["Battery", "Network", "Music", "Weather", "Timer"].includes(sample.widget)
        anchors.centerIn: parent
        font.pixelSize: Theme.iconSize + Theme.unit
        color: Theme.focus
        text: sample.widget === "Battery" ? "\ue858" : sample.widget === "Network" ? "\ue701"
              : sample.widget === "Weather" ? "\ue706" : sample.widget === "Timer" ? "\ue916" : "\ue8d6"
    }
}
