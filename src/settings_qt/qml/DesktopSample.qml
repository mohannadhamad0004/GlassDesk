import QtQuick
import GlassDesk.Settings

GlassPreview {
    id: sample
    objectName: "desktopSample"
    readonly property var values: preferences.values
    readonly property color ink: preferences.dark ? "#ffffff" : "#142035"
    readonly property color glass: Qt.alpha(preferences.tint, values.material === "Solid" ? 1 : values.opacity / 100)
    readonly property real rounding: values.radius * 0.7
    readonly property string landscape: values.match_wallpaper ? "wallpaper"
        : values.material === "Solid" ? "minimal" : values.theme === "Violet" ? "vibrant"
        : values.theme === "Ocean" ? "frosted" : "clear"
    recipe: ({landscape: landscape, frameRadius: 12, backdropOnly: true})

    component Panel: Rectangle {
        color: sample.glass
        radius: Math.min(height / 2, sample.rounding)
        border.width: 1
        border.color: "#65ffffff"
        anchors.horizontalCenter: parent.horizontalCenter
    }
    component Label: Text {
        color: sample.ink
        font.family: Theme.fontFamily
        font.pixelSize: 12
        font.weight: Font.Medium
    }
    Panel {
        anchors.top: parent.top
        anchors.topMargin: sample.values.island_style === "notch" ? 0 : 8
        visible: sample.height >= 140
        width: 138
        height: 25
        radius: 13
        topLeftRadius: sample.values.island_style === "notch" ? 0 : radius
        topRightRadius: topLeftRadius
        Row {
            anchors.centerIn: parent
            spacing: 9
            FluentIcon { text: "\ue8d6"; color: sample.ink; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
            Label { text: "Now playing" }
        }
    }
    Panel {
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: sample.height >= 140 ? -5 : -18
        width: 188
        height: 48
        Row {
            anchors.centerIn: parent
            spacing: 14
            Label { text: "09:41"; font.pixelSize: 30; font.weight: Font.Light }
            Rectangle { height: 26; width: 1; color: Qt.alpha(sample.ink, 0.4); anchors.verticalCenter: parent.verticalCenter }
            Label { text: "Monday\nJune 8"; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    Panel {
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 7
        height: Math.min((sample.height - 64) / 2 + 9, sample.values.dock_thickness * 0.60)
        width: icons.width + 26
        Row {
            id: icons
            anchors.centerIn: parent
            spacing: 10
            Repeater {
                model: ["\ue8b7", "\ue774", "\ue8d6", "\ue8bd", "\ue713"]
                Rectangle {
                    required property int index
                    required property string modelData
                    width: 21
                    height: 21
                    radius: 5
                    color: ["#af6407", "#1863bf", "#b63261", "#117763", "#525f78"][index]
                    FluentIcon { anchors.centerIn: parent; color: "white"; text: modelData; font.pixelSize: 13 }
                }
            }
        }
    }
    Rectangle {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: 12
        width: caption.width + 18
        height: 26
        color: "#c0121929"
        radius: 7
        Label {
            id: caption
            anchors.centerIn: parent
            color: "white"
            text: "Live preview"
        }
    }
}
