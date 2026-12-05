import QtQuick
import QtQuick.Layouts

ControlFrame {
    id: segments
    required property var options
    required property string value
    signal selected(string value)
    implicitWidth: group.implicitWidth + 2 * Theme.unit
    implicitHeight: group.implicitHeight + 2 * Theme.unit

    RowLayout {
        id: group
        anchors.fill: parent
        anchors.margins: Theme.unit
        spacing: Theme.unit
        Repeater {
            model: segments.options
            SettingsButton {
                required property string modelData
                objectName: segments.objectName + "_" + modelData
                Layout.fillWidth: true
                Layout.preferredWidth: Math.max(implicitWidth, Theme.controlHeight * 2)
                implicitHeight: Theme.controlHeight - 2 * Theme.unit
                quiet: true
                selected: modelData === segments.value
                text: preferences.optionLabel(segments.objectName, modelData)
                Accessible.checkable: true
                Accessible.checked: selected
                onClicked: segments.selected(modelData)
            }
        }
    }
}
