import QtQuick
import QtQuick.Layouts

ControlFrame {
    id: bar
    property alias text: message.text
    visible: text.length > 0
    implicitHeight: body.implicitHeight + 2 * Theme.gap
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text

    RowLayout {
        id: body
        anchors.fill: parent
        anchors.margins: Theme.gap
        FluentIcon {
            text: "\ue946"
            color: Theme.focus
        }
        Text {
            id: message
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
            color: Theme.ink
        }
    }
}
