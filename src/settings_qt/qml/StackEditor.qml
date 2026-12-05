import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

SettingsDialog {
    id: editor
    objectName: "dockStackEditor"
    property string stackId: ""
    property var selectedPaths: []
    readonly property bool creating: stackId === ""
    readonly property var currentStack: preferences.dockLayout.find(item => item.stackId === stackId && item.kind === "stack")
    readonly property var loosePins: preferences.dockLayout.filter(item => item.kind === "pin")
    title: creating ? "New dock stack" : "Edit dock stack"

    function edit(id) {
        stackId = id
        selectedPaths = []
        nameField.text = currentStack ? currentStack.name : ""
        open()
        nameField.forceActiveFocus()
    }

    function saveName() {
        if (!nameField.text.trim())
            return
        if (creating) {
            const id = preferences.createStack(nameField.text, selectedPaths)
            if (id) {
                stackId = id
                selectedPaths = []
                nameField.text = currentStack.name
            }
        } else if (preferences.renameStack(stackId, nameField.text)) {
            nameField.text = currentStack.name
        }
    }

    contentItem: ColumnLayout {
        spacing: Theme.gap
        RowLayout {
            Layout.fillWidth: true
            SettingsField {
                id: nameField
                objectName: "dockStackName"
                Layout.fillWidth: true
                placeholderText: "Stack name"
                Accessible.name: placeholderText
                onAccepted: editor.saveName()
            }
            SettingsButton {
                objectName: "saveDockStack"
                text: editor.creating ? "Create stack" : "Save name"
                selected: true
                enabled: nameField.text.trim().length > 0 && (editor.creating
                         || (!!editor.currentStack && nameField.text.trim() !== editor.currentStack.name))
                onClicked: editor.saveName()
            }
        }

        ListView {
            id: members
            objectName: "dockStackMembers"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, Theme.controlHeight * 3)
            visible: count > 0
            clip: true
            model: editor.visible && editor.currentStack ? editor.currentStack.members : []
            ScrollBar.vertical: ScrollBar {}
            delegate: SettingRow {
                id: member
                required property int index
                required property var modelData
                width: members.width - Theme.unit * 2
                label: modelData.name
                descriptionKey: "stackMemberOrder"
                SettingsButton {
                    glyph: "\ue74a"
                    Accessible.name: "Move " + member.label + " up"
                    enabled: member.index > 0
                    onClicked: preferences.moveStackMember(editor.stackId, member.modelData.path, -1)
                }
                SettingsButton {
                    glyph: "\ue74b"
                    Accessible.name: "Move " + member.label + " down"
                    enabled: member.index < members.count - 1
                    onClicked: preferences.moveStackMember(editor.stackId, member.modelData.path, 1)
                }
                SettingsButton {
                    glyph: "\ue738"
                    Accessible.name: "Return " + member.label + " to the dock"
                    onClicked: preferences.setStackMember(editor.stackId, member.modelData.path, false)
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: editor.loosePins.length ? "Available dock pins" : "No loose dock pins are available."
            color: Theme.ink
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
        }
        ListView {
            id: available
            objectName: "dockStackAvailablePins"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, Theme.controlHeight * 3)
            visible: count > 0
            clip: true
            model: editor.visible ? editor.loosePins : []
            ScrollBar.vertical: ScrollBar {}
            delegate: SettingsButton {
                id: pin
                required property var modelData
                width: available.width - Theme.unit * 2
                text: modelData.name
                glyph: selected ? "\ue73e" : "\ue710"
                quiet: true
                selected: editor.selectedPaths.includes(modelData.path)
                Accessible.name: (selected ? "Deselect " : "Add ") + text
                Accessible.checkable: editor.creating
                Accessible.checked: selected
                onClicked: {
                    const path = pin.modelData.path
                    if (editor.creating) {
                        editor.selectedPaths = pin.selected ? editor.selectedPaths.filter(item => item !== path)
                                                           : editor.selectedPaths.concat(path)
                    } else {
                        preferences.setStackMember(editor.stackId, path, true)
                    }
                }
            }
        }

        InfoBar { Layout.fillWidth: true; text: preferences.saveError }
        RowLayout {
            Layout.fillWidth: true
            SettingsButton {
                text: "Delete stack…"
                visible: !editor.creating
                onClicked: confirmDelete.open()
            }
            Item { Layout.fillWidth: true }
            SettingsButton {
                text: editor.creating ? "Cancel" : "Done"
                onClicked: editor.close()
            }
        }
    }

    ConfirmDialog {
        id: confirmDelete
        title: "Delete this stack?"
        message: "Its members will return to the dock."
        action: "Delete stack"
        onAccepted: {
            if (preferences.deleteStack(editor.stackId))
                editor.close()
        }
    }
}
