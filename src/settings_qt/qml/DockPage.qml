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
    SettingsGroup {
        title: "Dynamic Island"
        rows: preferences.groups.island
        SettingRow {
            Layout.fillWidth: true
            label: "Weather city"
            descriptionKey: "weather_city"
            SettingsField {
                objectName: "weather_city"
                Accessible.name: "Weather city"
                text: preferences.values.weather_city
                maximumLength: 80
                placeholderText: "Enter city"
                onEditingFinished: preferences.change("weather_city", text)
            }
        }
    }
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
