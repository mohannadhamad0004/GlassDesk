import QtQuick
import QtQuick.Layouts

PageLayout {
    id: page
    objectName: "dockPage"
    title: "Dock & Island"

    function openPins(review) {
        if (review)
            manager.review()
        else
            manager.manage()
    }

    DesktopSample {
        controlsOnly: true
        Layout.fillWidth: true
        Layout.preferredHeight: 155
    }
    SettingsGroup { title: "Personalize"; rows: preferences.groups.surfaceLooks }
    SettingsGroup { title: "Dock dimensions"; rows: preferences.groups.dockDimensions }
    SettingsGroup { title: "Dock"; rows: preferences.groups.dock }
    SettingsGroup {
        title: "Dynamic Island"
        rows: preferences.groups.island
        SettingRow {
            Layout.fillWidth: true
            label: "Weather city"
            descriptionKey: "weather_city"
            SettingsButton {
                objectName: "detectCity"
                visible: preferences.canLocate
                enabled: !preferences.locating
                text: preferences.locating ? "Locating\u2026" : "Detect once"
                glyph: "\ue81d"
                Accessible.name: "Detect weather city once using Windows location"
                onClicked: preferences.useLocation()
            }
            SettingsField {
                Layout.preferredWidth: Math.max(120, Math.min(190, page.width * 0.25))
                enabled: !preferences.locating
                objectName: "weather_city"
                Accessible.name: "Weather city"
                text: preferences.values.weather_city
                maximumLength: 80
                placeholderText: "Enter city"
                onEditingFinished: if (text !== preferences.values.weather_city) preferences.change("weather_city", text)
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
