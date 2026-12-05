import QtQuick
import QtQuick.Layouts

PageLayout {
    id: page
    objectName: "searchPage"
    title: "Search & Taskbar"
    Timer {
        interval: 500
        repeat: true
        running: page.visible
        triggeredOnStart: true
        onTriggered: preferences.checkSearchHotkey()
    }

    SettingsGroup {
        title: "Native taskbar"
        rows: preferences.groups.taskbar
        SettingRow {
            Layout.fillWidth: true
            label: "Recovery shortcut: Ctrl+Alt+Shift+G"
            descriptionKey: "restoreTaskbar"
            divider: false
            SettingsButton {
                objectName: "restoreTaskbar"
                text: "Restore taskbar"
                enabled: preferences.taskbarRecovery && !preferences.recoveryBusy
                onClicked: preferences.restoreTaskbar()
            }
        }
    }
    InfoBar {
        objectName: "searchHotkeyInfoBar"
        Layout.fillWidth: true
        text: preferences.searchHotkeyMessage
    }
    SettingsGroup {
        title: "Universal search"
        rows: preferences.groups.search
        Layout.bottomMargin: Theme.padding
    }
}
