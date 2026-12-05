import QtQuick
import QtQuick.Layouts

PageLayout {
    objectName: "dockPage"
    title: "Dock & Island"

    function openPins(review) {
        if (review)
            manager.review()
        else
            manager.manage()
    }

    SettingsGroup { title: "Dock dimensions"; rows: preferences.groups.dockDimensions }
    SettingsGroup { title: "Dock"; rows: preferences.groups.dock }
    SettingsGroup { title: "Dynamic Island"; rows: preferences.groups.island }
    SettingsGroup {
        title: "Dock pins"
        Layout.bottomMargin: Theme.padding
        SettingRow {
            Layout.fillWidth: true
            label: "%1 pinned".arg(preferences.values.shortcuts.length)
            descriptionKey: "managePins"
            divider: false
            SettingsButton {
                objectName: "managePins"
                text: "Manage pins…"
                onClicked: manager.open()
            }
            SettingsButton {
                objectName: "reviewPins"
                Accessible.description: preferences.descriptions.reviewPins
                text: "Review similar pins…"
                onClicked: manager.review()
            }
        }
    }

    PinManager { id: manager }
}
