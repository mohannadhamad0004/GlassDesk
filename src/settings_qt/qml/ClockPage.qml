import QtQuick
import QtQuick.Layouts

PageLayout {
    objectName: "clockPage"
    title: "Clock"

    SettingsGroup {
        title: "Time & calendar"
        rows: preferences.groups.clock
        Layout.bottomMargin: Theme.padding
    }
}
