import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import GlassDesk.Settings

ScrollView {
    id: page
    objectName: "appearancePage"
    contentWidth: availableWidth
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    component Heading: Text {
        font.family: Theme.fontFamily
        font.pixelSize: Theme.titleSize
        font.weight: Theme.titleWeight
        color: Theme.ink
    }

    component ValueLabel: Text {
        Layout.preferredWidth: Theme.controlHeight
        horizontalAlignment: Text.AlignRight
        font.family: Theme.fontFamily
        font.pixelSize: Theme.bodySize
        color: Theme.muted
    }

    component SliderRow: SettingRow {
        id: row
        required property string key
        descriptionKey: key
        required property int from
        required property int to
        property string unit: ""
        readonly property int value: slider.value
        ValueLabel { text: row.value + row.unit }
        SettingsSlider {
            id: slider
            objectName: row.key
            Accessible.name: row.label
            Accessible.description: row.description
            from: row.from
            to: row.to
            value: Math.max(from, Math.min(to, preferences.values[row.key]))
            onCommitted: amount => {
                if (amount !== Math.max(from, Math.min(to, preferences.values[row.key])))
                    preferences.change(row.key, amount)
            }
        }
    }

    ColumnLayout {
        x: Theme.padding * 2
        width: Math.max(0, page.availableWidth - 4 * Theme.padding)
        spacing: Theme.gap

        Heading {
            text: "Appearance"
            font.pixelSize: Theme.titleSize * 2
            Layout.topMargin: Theme.gap
            Layout.bottomMargin: Theme.unit
        }

        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.controlHeight * 3
            GlassPreview {
                anchors.fill: parent
                recipe: ({
                    glass: design.glass,
                    base: Theme.base,
                    accent: Theme.accent,
                    violet: design.color.chart.gpu,
                    tint: preferences.tint,
                    padding: Theme.padding,
                    frameRadius: Theme.radius,
                    radius: radiusRow.value,
                    material: preferences.values.material,
                    opacity: opacityRow.value / 100,
                    strength: strengthRow.value / 100
                })
            }
            Rectangle {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: Theme.padding * 2
                width: caption.implicitWidth + 2 * Theme.gap
                height: caption.implicitHeight + 2 * Theme.unit
                radius: Theme.radius
                color: Theme.micaScrim
                Column {
                    id: caption
                    anchors.centerIn: parent
                    spacing: Theme.unit
                    Heading { text: "Live appearance" }
                    Text {
                        text: preferences.values.material + "  ·  " + opacityRow.value + "%"
                        color: Theme.ink
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.bodySize
                    }
                }
            }
        }

        Heading { text: "Glass" }
        ControlFrame {
            Layout.fillWidth: true
            glassy: true
            implicitHeight: materials.implicitHeight + 2 * Theme.unit
            ColumnLayout {
                id: materials
                anchors.fill: parent
                anchors.topMargin: Theme.unit
                anchors.bottomMargin: Theme.unit
                spacing: 0
                SettingRow {
                    Layout.fillWidth: true
                    label: "Glass everywhere"
                    descriptionKey: "glassEverywhere"
                    divider: false
                    SegmentedControl {
                        objectName: "glassEverywhere"
                        options: ["Clear", "Liquid", "Original"]
                        value: preferences.values.dock_glass === preferences.values.island_glass
                               && preferences.values.dock_glass === preferences.values.widget_glass
                               ? preferences.values.dock_glass : ""
                        onSelected: choice => preferences.setGlass(choice)
                    }
                }
            }
        }

        Heading { text: "Glass surface" }
        ControlFrame {
            Layout.fillWidth: true
            implicitHeight: surface.implicitHeight + 2 * Theme.unit
            ColumnLayout {
                id: surface
                anchors.fill: parent
                anchors.topMargin: Theme.unit
                anchors.bottomMargin: Theme.unit
                spacing: 0
                SettingRow {
                    Layout.fillWidth: true
                    label: "Backdrop"
                    descriptionKey: "material"
                    SegmentedControl {
                        objectName: "material"
                        options: ["Acrylic", "Blur", "Solid"]
                        value: preferences.values.material
                        onSelected: choice => preferences.change("material", choice)
                    }
                }
                SliderRow {
                    id: opacityRow
                    Layout.fillWidth: true
                    label: "Tint opacity"
                    key: "opacity"
                    from: Math.round(100 * design.glass.tint_opacity.min)
                    to: Math.round(100 * design.glass.tint_opacity.max)
                    unit: "%"
                }
                SliderRow {
                    id: strengthRow
                    Layout.fillWidth: true
                    label: "Tint strength"
                    key: "intensity"
                    from: 40
                    to: 95
                }
                SliderRow {
                    id: radiusRow
                    Layout.fillWidth: true
                    label: "Corner radius"
                    key: "radius"
                    divider: false
                    from: 4
                    to: 40
                    unit: " px"
                }
            }
        }

        Heading { text: "Color & motion" }
        ControlFrame {
            Layout.fillWidth: true
            Layout.bottomMargin: Theme.padding
            implicitHeight: colors.implicitHeight + 2 * Theme.unit
            ColumnLayout {
                id: colors
                anchors.fill: parent
                anchors.topMargin: Theme.unit
                anchors.bottomMargin: Theme.unit
                spacing: 0
                SettingRow {
                    Layout.fillWidth: true
                    label: "Color mode"
                    descriptionKey: "appearance"
                    SegmentedControl {
                        objectName: "appearance"
                        options: ["System", "Dark", "Light"]
                        value: preferences.values.appearance
                        onSelected: choice => preferences.change("appearance", choice)
                    }
                }
                SettingRow {
                    Layout.fillWidth: true
                    label: "Palette"
                    descriptionKey: "theme"
                    SettingsCombo {
                        settingKey: "theme"
                        Accessible.name: "Palette"
                        openAbove: true
                        model: preferences.palettes
                        currentIndex: preferences.palettes.indexOf(preferences.values.theme)
                        onActivated: index => preferences.change("theme", model[index])
                    }
                }
                SettingRow {
                    Layout.fillWidth: true
                    label: "Custom tint"
                    descriptionKey: "tint"
                    SettingsButton {
                        objectName: "chooseTint"
                        text: "Choose color"
                        onClicked: {
                            if (!picker.item)
                                picker.source = "TintDialog.qml"
                            picker.item.choose(preferences.tint)
                        }
                    }
                    Rectangle {
                        width: Theme.iconSize
                        height: width
                        radius: Theme.unit
                        color: preferences.tint
                        border.width: Theme.line
                        border.color: Theme.muted
                    }
                    SettingsSwitch {
                        objectName: "tint"
                        Accessible.name: "Use custom tint"
                        checked: preferences.values.tint !== ""
                        onToggled: preferences.change("tint", checked ? preferences.tint : "")
                    }
                }
                SliderRow {
                    Layout.fillWidth: true
                    label: "Animation speed"
                    key: "animation_speed"
                    divider: false
                    from: 0
                    to: 200
                    unit: "%"
                }
            }
        }
    }

    Loader { id: picker }
}
