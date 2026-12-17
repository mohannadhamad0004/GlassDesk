import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

PageLayout {
    objectName: "startupPage"
    title: "Startup & Recovery"
    Component.onCompleted: preferences.loadStartup()

    SettingsGroup {
        title: "Startup"
        rows: preferences.groups.startup
        SettingRow {
            Layout.fillWidth: true
            label: "Start GlassDesk when I sign in"
            descriptionKey: "startupShortcut"
            divider: false
            SettingsSwitch {
                objectName: "startupShortcut"
                Accessible.name: "Start GlassDesk when I sign in"
                checked: preferences.startupEnabled
                enabled: preferences.startupAvailable
                onToggled: preferences.setStartup(checked)
            }
        }
    }
    SettingsGroup { title: "Overlay shortcuts"; rows: preferences.groups.shortcuts }
    SettingsGroup { title: "Display"; rows: preferences.groups.display }
    SettingsGroup {
        title: "Recovery"
        Layout.bottomMargin: Theme.padding
        SettingRow {
            Layout.fillWidth: true
            label: "Restore glass, colors, and dock dimensions"
            descriptionKey: "resetAppearance"
            SettingsButton {
                objectName: "resetAppearance"
                text: "Reset appearance…"
                onClicked: appearanceReset.open()
            }
        }
        SettingRow {
            Layout.fillWidth: true
            label: "Restore defaults and clear dock pins"
            descriptionKey: "resetAll"
            SettingsButton {
                objectName: "resetAll"
                text: "Reset all…"
                enabled: !preferences.recoveryBusy
                onClicked: allReset.open()
            }
        }
        SettingRow {
            Layout.fillWidth: true
            label: "Show or hide overlays"
            descriptionKey: "toggleOverlays"
            visible: preferences.overlayConnected
            SettingsButton { text: "Toggle overlays"; onClicked: preferences.toggleOverlays() }
        }
        SettingRow {
            Layout.fillWidth: true
            label: "Close the overlay process"
            descriptionKey: "exitOverlays"
            visible: preferences.overlayConnected
            divider: false
            SettingsButton { text: "Exit GlassDesk"; onClicked: exitDialog.open() }
        }
    }

    SettingsGroup {
        title: "Settings file"
        SettingRow {
            Layout.fillWidth: true
            descriptionKey: "exportSettings"
            label: "Export all preferences"
            SettingsButton { text: "Export JSON?"; onClicked: exportFile.open() }
        }
        SettingRow {
            Layout.fillWidth: true
            descriptionKey: "importSettings"
            label: "Import preferences from a file"
            SettingsButton { text: "Import JSON?"; onClicked: importFile.open() }
        }
    }
    FileDialog {
        id: exportFile
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["GlassDesk settings (*.json)"]
        onAccepted: preferences.transferSettings(selectedFile, true)
    }
    FileDialog {
        id: importFile
        nameFilters: ["GlassDesk settings (*.json)"]
        onAccepted: preferences.transferSettings(selectedFile, false)
    }
    ConfirmDialog {
        id: appearanceReset
        objectName: "resetAppearanceDialog"
        title: "Reset appearance?"
        message: "Restore the default glass, colors, and dock dimensions?"
        action: "Reset appearance"
        onAccepted: preferences.resetAppearance()
    }
    ConfirmDialog {
        id: allReset
        objectName: "resetAllDialog"
        title: "Reset all settings?"
        message: "This removes your dock pins, resets the widget layout, and restores all preferences to their defaults."
                 + (preferences.startupProfile ? " It also removes the GlassDesk sign-in task." : "")
        action: "Reset all settings"
        onAccepted: preferences.resetAll()
    }
    ConfirmDialog {
        id: exitDialog
        title: "Exit GlassDesk?"
        message: "This closes the dock, island, and desktop widgets."
        action: "Exit GlassDesk"
        onAccepted: preferences.exitOverlays()
    }
}
