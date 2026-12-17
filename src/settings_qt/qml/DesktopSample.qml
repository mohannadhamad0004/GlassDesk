import QtQuick
import GlassDesk.Settings

GlassPreview {
    id: sample
    objectName: "desktopSample"
    property bool controlsOnly: false
    readonly property bool studio: values.island_look === "Studio"
    readonly property bool focusMode: values.island_look === "Focus"
    readonly property bool studioDock: values.dock_look === "Studio"
    readonly property string indicator: values.running_mark === "Auto"
        ? (studioDock ? "Line" : "Dot") : values.running_mark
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
        anchors.topMargin: sample.values.island_style === "notch" ? 0 : sample.controlsOnly ? 18 : 8
        visible: sample.height >= 140
        width: !sample.controlsOnly ? 138 : sample.studio ? 264 : sample.focusMode ? 204 : 188
        height: !sample.controlsOnly ? 25 : sample.studio ? 60 : sample.focusMode ? 38 : 50
        radius: sample.controlsOnly && sample.focusMode ? height / 2 : 13
        topLeftRadius: sample.values.island_style === "notch" ? 0 : radius
        topRightRadius: topLeftRadius
        Row {
            visible: !sample.controlsOnly
            anchors.centerIn: parent
            spacing: 9
            FluentIcon { text: "\ue8d6"; color: sample.ink; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
            Label { text: "Now playing" }
        }
        Item {
            visible: sample.controlsOnly
            anchors.fill: parent
            anchors.leftMargin: 13
            anchors.rightMargin: 13
            Rectangle {
                id: cover
                anchors.verticalCenter: parent.verticalCenter
                width: sample.studio ? 35 : 18
                height: width
                radius: 5
                gradient: Gradient {
                    GradientStop { position: 0; color: "#feaa94" }
                    GradientStop { position: 0.5; color: "#9251bf" }
                    GradientStop { position: 1; color: "#352965" }
                }
                opacity: sample.focusMode ? 0 : 1
            }
            FluentIcon {
                anchors.centerIn: cover
                text: "\ue8d6"
                color: sample.focusMode ? sample.ink : "white"
                font.pixelSize: 13
            }
            Column {
                anchors.left: cover.right
                anchors.leftMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Label { text: "Afterglow"; font.weight: Font.DemiBold }
                Label { visible: !sample.focusMode; text: "Luna Vale"; font.pixelSize: 10 }
                Rectangle {
                    visible: sample.studio
                    width: 133; height: 3; radius: 2; color: Qt.alpha(sample.ink, 0.26)
                    Rectangle { width: 49; height: 3; radius: 2; color: sample.ink }
                }
            }
            Row {
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                spacing: 9
                FluentIcon { text: "\ue70d"; color: sample.ink; font.pixelSize: 12 }
                FluentIcon { text: "\ue8bb"; color: sample.ink; font.pixelSize: 12 }
            }
        }
    }
    Panel {
        visible: !sample.controlsOnly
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
        anchors.bottomMargin: sample.controlsOnly ? 14 : 7
        id: dockBar
        color: sample.studioDock && sample.values.material !== "Solid"
            ? Qt.alpha(preferences.tint, Math.min(.65, 1 - sample.values.dock_transparency / 100)) : sample.glass
        radius: sample.values.dock_look === "Focus" ? height / 2 : Math.min(height / 2, sample.rounding)
        height: sample.controlsOnly ? Math.max(46, Math.min(59, sample.values.dock_thickness * .88)) : Math.min((sample.height - 64) / 2 + 9, sample.values.dock_thickness * 0.60)
        width: icons.width + 26
        Row {
            id: icons
            anchors.centerIn: parent
            spacing: sample.controlsOnly ? Math.min(20, sample.values.dock_spacing * .88) : 10
            Repeater {
                model: ["\ue8b7", "\ue774", "\ue8d6", "\ue8bd", "\ue713"]
                Rectangle {
                    required property int index
                    required property string modelData
                    id: appTile
                    readonly property bool running: index === 1 || index === 3
                    width: sample.controlsOnly ? Math.min(38, Math.max(20, sample.values.dock_icon * .88), dockBar.height - 12) : 21
                    height: width
                    radius: 8
                    color: "transparent"
                    Rectangle {
                        anchors.centerIn: parent
                        width: parent.width * (sample.values.dock_look === "Focus" ? .9 : 1)
                        height: width
                        radius: width * .23
                        color: ["#af6407", "#1863bf", "#b63261", "#117763", "#525f78"][appTile.index]
                        FluentIcon { anchors.centerIn: parent; color: "white"; text: appTile.modelData; font.pixelSize: parent.width * .59 }
                    }
                    Rectangle {
                        visible: sample.controlsOnly && appTile.running && sample.indicator !== "Off"
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: parent.height + 1
                        height: 3
                        width: sample.indicator === "Line" ? 13 : height
                        radius: 1.5
                        color: Theme.focus
                    }
                }
            }
        }
    }
    Rectangle {
        visible: !sample.controlsOnly || sample.width >= 540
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
