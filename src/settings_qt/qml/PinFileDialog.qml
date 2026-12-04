import QtCore
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Qt.labs.folderlistmodel

SettingsDialog {
    id: dialog
    objectName: "pinFileDialog"
    title: "Add application or shortcut"

    function saveFile() {
        if (path.text.trim() && preferences.addFile(path.text))
            accept()
    }

    onOpened: {
        path.clear()
        path.forceActiveFocus()
    }

    FolderListModel {
        id: files
        folder: StandardPaths.writableLocation(StandardPaths.HomeLocation)
        nameFilters: ["*.exe", "*.lnk", "*.url"]
        showDirsFirst: true
    }

    contentItem: ColumnLayout {
        spacing: Theme.gap
        RowLayout {
            Layout.fillWidth: true
            SettingsButton {
                text: "Up"
                glyph: "\ue74a"
                enabled: files.parentFolder.toString().length > 0
                onClicked: {
                    files.folder = files.parentFolder
                    path.clear()
                }
            }
            Text {
                Layout.fillWidth: true
                text: files.folder.toString()
                elide: Text.ElideMiddle
                color: Theme.muted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.bodySize
            }
        }
        ListView {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.controlHeight * 5
            clip: true
            model: dialog.visible ? files : null
            ScrollBar.vertical: ScrollBar {}
            delegate: SettingsButton {
                required property string fileName
                required property string filePath
                required property url fileUrl
                required property bool fileIsDir
                width: ListView.view.width - Theme.unit * 2
                glyph: fileIsDir ? "\ue8b7" : "\ue71d"
                quiet: true
                selected: !fileIsDir && path.text === filePath
                text: fileName
                onClicked: {
                    if (fileIsDir) {
                        files.folder = fileUrl
                        path.clear()
                    } else {
                        path.text = filePath
                    }
                }
                onDoubleClicked: if (!fileIsDir) dialog.saveFile()
            }
        }
        SettingsField {
            id: path
            objectName: "pinFilePath"
            Layout.fillWidth: true
            placeholderText: "Path to an .exe, .lnk, or .url file"
            Accessible.name: "File path"
            onAccepted: dialog.saveFile()
        }
        InfoBar { Layout.fillWidth: true; text: preferences.saveError }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            SettingsButton { text: "Cancel"; onClicked: dialog.reject() }
            SettingsButton {
                objectName: "addPinFile"
                text: "Pin file"
                selected: true
                enabled: path.text.trim().length > 0
                onClicked: dialog.saveFile()
            }
        }
    }
}
