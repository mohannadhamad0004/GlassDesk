import QtQuick
import QtQuick.Layouts

PageLayout {
    objectName: "aboutPage"
    title: "About"

    RowLayout {
        Layout.fillWidth: true
        Layout.bottomMargin: Theme.gap
        spacing: Theme.padding
        Image {
            source: "../../assets/glassdesk.png"
            sourceSize: Qt.size(192, 192)
            Layout.preferredWidth: 72
            Layout.preferredHeight: 72
            mipmap: true
            Accessible.ignored: true
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.unit
            Text {
                text: "GlassDesk"
                color: Theme.ink
                font.family: Theme.fontFamily
                font.pixelSize: Theme.titleSize * 1.5
                font.weight: Theme.titleWeight
            }
            Text {
                objectName: "aboutVersion"
                text: "Version " + preferences.version
                color: Theme.muted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.bodySize
            }
        }
    }

    SettingsGroup {
        title: "Updates"
        SettingRow {
            Layout.fillWidth: true
            label: preferences.updateMessage || "Check for a newer version"
            descriptionKey: "checkUpdates"
            SettingsButton {
                objectName: "checkUpdates"
                text: preferences.updateBusy ? "Checking…" : "Check now"
                enabled: !preferences.updateBusy
                onClicked: preferences.checkUpdates()
            }
        }
        SettingRow {
            Layout.fillWidth: true
            label: "GlassDesk on GitHub"
            descriptionKey: "projectPage"
            divider: false
            SettingsButton {
                objectName: "projectPage"
                text: "Open page"
                onClicked: preferences.openProjectPage()
            }
        }
    }

    SettingsGroup {
        title: "Good to know"
        Layout.bottomMargin: Theme.padding
        Repeater {
            model: [
                { keys: "Ctrl + Alt + Shift + G", use: "Bring the Windows taskbar back" },
                { keys: preferences.optionLabel("overlay_hotkey", preferences.values.overlay_hotkey), use: "Show or hide GlassDesk" },
                { keys: preferences.optionLabel("search_hotkey", preferences.values.search_hotkey), use: "Search apps, files and settings, or type a sum such as 12*8" }
            ]
            RowLayout {
                required property var modelData
                Layout.fillWidth: true
                Layout.margins: Theme.gap
                Layout.leftMargin: Theme.padding
                Layout.rightMargin: Theme.padding
                spacing: Theme.gap
                Text {
                    Layout.fillWidth: true
                    text: modelData.use
                    color: Theme.ink
                    wrapMode: Text.WordWrap
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.bodySize
                }
                Text {
                    text: modelData.keys
                    color: Theme.muted
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.bodySize
                }
            }
        }
    }
}
