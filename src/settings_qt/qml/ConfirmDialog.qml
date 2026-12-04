import QtQuick
import QtQuick.Layouts

SettingsDialog {
    id: dialog
    required property string message
    required property string action

    contentItem: ColumnLayout {
        spacing: Theme.gap
        Text {
            Layout.fillWidth: true
            text: dialog.message
            wrapMode: Text.Wrap
            color: Theme.ink
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            SettingsButton { text: "Cancel"; onClicked: dialog.reject() }
            SettingsButton {
                objectName: dialog.objectName + "Confirm"
                text: dialog.action
                selected: true
                onClicked: dialog.accept()
            }
        }
    }
}
