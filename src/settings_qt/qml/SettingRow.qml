import QtQuick
import QtQuick.Layouts

Item {
    id: row
    required property string label
    property bool divider: true
    property Component leading
    default property alias controls: fields.data
    implicitHeight: layout.implicitHeight + 2 * Theme.unit

    RowLayout {
        id: layout
        anchors.fill: parent
        anchors.leftMargin: Theme.padding
        anchors.rightMargin: Theme.padding
        spacing: Theme.gap
        Loader {
            visible: row.leading !== null
            sourceComponent: row.leading
        }
        Text {
            Layout.fillWidth: true
            text: row.label
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
            color: Theme.ink
            wrapMode: Text.Wrap
        }
        RowLayout {
            id: fields
            spacing: Theme.unit * 2
        }
    }
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: Theme.padding
        anchors.rightMargin: Theme.padding
        anchors.bottom: parent.bottom
        height: Theme.line
        color: Theme.panel
        visible: row.divider
    }
}
