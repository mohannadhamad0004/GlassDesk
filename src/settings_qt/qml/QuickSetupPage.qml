import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import GlassDesk.Settings

PageLayout {
    id: page
    objectName: "quickSetupPage"
    title: "Quick setup"
    contentInset: Theme.padding + 2 * Theme.unit
    signal advancedRequested()

    headerAction: SettingsButton {
        objectName: "advancedSettings"
        text: "Advanced settings"
        glyph: "\ue713"
        onClicked: page.advancedRequested()
    }

    DesktopSample {
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(116, Math.min(194, page.height * 0.26))
    }

    component SectionLabel: Text {
        color: Theme.ink
        font.family: Theme.fontFamily
        font.pixelSize: Theme.titleSize
        font.weight: Theme.titleWeight
    }

    SectionLabel { text: "Choose a look" }

    GridLayout {
        Layout.fillWidth: true
        columns: width >= 650 ? 5 : 3
        uniformCellWidths: true
        uniformCellHeights: true
        columnSpacing: Theme.gap
        rowSpacing: Theme.gap

        Repeater {
            model: preferences.quickPresets
            Button {
                id: card
                required property var modelData
                readonly property var look: modelData.values
                readonly property string description: preferences.descriptions[enabled ? modelData.key : "wallpaperLegacy"]
                readonly property bool selected: {
                    const applied = preferences.values
                    if (applied.match_wallpaper || look.match_wallpaper)
                        return Boolean(applied.match_wallpaper) === look.match_wallpaper
                    return Object.keys(look).every(key => key === "match_wallpaper_overrides" || look[key] === applied[key])
                }
                readonly property bool darkSample: look.appearance === "Dark"
                                                   || (look.appearance === "System" && preferences.systemDark)
                readonly property color sampleInk: darkSample ? "#f3f6fa" : "#141a24"
                objectName: "preset_" + modelData.key
                text: modelData.title
                enabled: modelData.available
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                padding: 10
                hoverEnabled: true
                Accessible.name: text
                Accessible.description: description
                Accessible.selectable: true
                Accessible.selected: selected
                onClicked: preferences.applyQuickPreset(modelData.key)
                transform: Translate {
                    y: card.hovered && !card.down ? design.motion.hover_lift : 0
                    Behavior on y {
                        NumberAnimation { duration: Theme.hoverDuration; easing.bezierCurve: Theme.curve }
                    }
                }
                scale: down ? design.motion.press_scale : 1
                Behavior on scale {
                    NumberAnimation { duration: Theme.hoverDuration; easing.bezierCurve: Theme.curve }
                }
                background: ControlFrame {
                    highlighted: card.visualFocus || card.selected
                    color: card.selected ? Qt.alpha(Theme.accent, 0.12) : card.hovered ? Theme.hover : Theme.panel
                    border.color: card.visualFocus ? Theme.focus : card.selected ? Theme.accent : Theme.border
                }
                contentItem: ColumnLayout {
                    spacing: Theme.unit + 2
                    GlassPreview {
                        id: preview
                        Layout.fillWidth: true
                        Layout.preferredHeight: 88
                        recipe: ({
                            glass: design.glass,
                            landscape: card.modelData.key,
                            base: card.darkSample ? Theme.accentInk : "#f3f6fa",
                            accent: card.look.match_wallpaper ? "#82bfad" : Theme.accent,
                            violet: card.look.match_wallpaper ? "#eab782" : design.color.chart.gpu,
                            tint: card.modelData.tints[card.darkSample ? 0 : 1],
                            padding: Theme.unit * 2,
                            frameRadius: Theme.radius,
                            radius: card.look.radius * 0.65,
                            material: card.look.material,
                            opacity: card.look.opacity / 100,
                            strength: card.look.intensity / 100
                        })
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.verticalCenter: parent.verticalCenter
                            text: "09:41"
                            color: card.sampleInk
                            font.family: Theme.fontFamily
                            font.pixelSize: design.type.clock.size * 0.5
                            font.weight: design.type.clock.weight
                        }
                        Rectangle {
                            visible: card.selected
                            width: 21
                            height: width
                            radius: width / 2
                            color: Theme.accent
                            anchors.top: parent.top
                            anchors.right: parent.right
                            anchors.margins: 3
                            FluentIcon {
                                anchors.centerIn: parent
                                text: "\ue73e"
                                font.pixelSize: 12
                                color: Theme.accentInk
                            }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: card.text
                        color: card.enabled ? Theme.ink : Theme.muted
                        font.family: Theme.fontFamily
                        font.pixelSize: 14
                        font.weight: Theme.titleWeight
                        wrapMode: Text.WordWrap
                    }
                    Text {
                        Layout.fillWidth: true
                        text: card.description
                        color: Theme.muted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.bodySize
                        wrapMode: Text.WordWrap
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }

    SettingsGroup {
        title: "Fine-tune your look"
        Layout.topMargin: Theme.gap
        Layout.bottomMargin: Theme.padding

        Repeater {
            model: preferences.quickSliders
            SettingRow {
                id: row
                required property var modelData
                required property int index
                Layout.fillWidth: true
                label: modelData.title
                descriptionKey: modelData.key
                divider: index < preferences.quickSliders.length - 1
                Text {
                    Layout.preferredWidth: Theme.controlHeight * 1.5
                    horizontalAlignment: Text.AlignRight
                    color: Theme.ink
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.bodySize
                    text: slider.value + row.modelData.unit
                }
                SettingsSlider {
                    id: slider
                    Layout.preferredWidth: Math.min(250, page.width * 0.32)
                    objectName: "quick_" + row.modelData.key
                    Accessible.name: row.label
                    Accessible.description: row.description
                    from: row.modelData.minimum
                    to: row.modelData.maximum
                    readonly property int savedValue: {
                        const value = preferences.values[row.modelData.setting]
                        return row.modelData.key === "transparency" ? 100 - value : value
                    }
                    value: Math.max(from, Math.min(to, savedValue))
                    commitWhileDragging: true
                    onCommitted: amount => {
                        if (amount !== savedValue)
                            preferences.changeQuickSlider(row.modelData.key, amount)
                    }
                }
            }
        }
    }
}
