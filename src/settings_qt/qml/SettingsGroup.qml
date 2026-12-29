import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: group
    required property string title
    property var rows: []
    default property alias controls: extras.data
    Layout.fillWidth: true
    spacing: Theme.unit

    Text {
        text: group.title
        color: Theme.ink
        font.family: Theme.fontFamily
        font.pixelSize: Theme.titleSize
        font.weight: Theme.titleWeight
        Layout.bottomMargin: Theme.unit
    }

    ControlFrame {
        Layout.fillWidth: true
        glassy: true
        // Reserve a full corner diameter while the row delegates are loading.
        implicitHeight: Math.max(2 * radius, body.implicitHeight + 2 * Theme.unit)
        ColumnLayout {
            id: body
            anchors.fill: parent
            anchors.topMargin: Theme.unit
            anchors.bottomMargin: Theme.unit
            spacing: 0

            Repeater {
                model: group.rows
                SettingRow {
                    id: row
                    required property var modelData
                    required property int index
                    readonly property string key: modelData.key
                    Layout.fillWidth: true
                    label: modelData.label
                    descriptionKey: key
                    divider: index < group.rows.length - 1 || extras.visible
                    Loader {
                        sourceComponent: row.modelData.kind === "toggle" ? toggle
                                       : row.modelData.kind === "choice" ? choice
                                       : row.modelData.kind === "segmented" ? segmented : slider
                    }
                    Component {
                        id: toggle
                        SettingsSwitch {
                            objectName: row.key
                            Accessible.name: row.label
                            Accessible.description: row.description
                            checked: preferences.values[row.key]
                            onToggled: preferences.change(row.key, checked)
                        }
                    }
                    Component {
                        id: choice
                        SettingsCombo {
                            settingKey: row.key
                            Accessible.name: row.label
                            Accessible.description: row.description
                            model: row.key === "monitor" ? preferences.monitors
                                 : row.key === "taskbar_mode" && !preferences.systemProfile
                                   ? row.modelData.options.slice(0, 1) : row.modelData.options
                            currentIndex: model.indexOf(preferences.values[row.key])
                            onActivated: index => preferences.change(row.key, model[index])
                        }
                    }
                    Component {
                        id: segmented
                        SegmentedControl {
                            objectName: row.key
                            Accessible.name: row.label
                            Accessible.description: row.description
                            options: row.modelData.options
                            value: preferences.values[row.key]
                            onSelected: option => preferences.change(row.key, option)
                        }
                    }
                    Component {
                        id: slider
                        RowLayout {
                            spacing: Theme.unit * 2
                            Text {
                                text: range.value + " " + (row.modelData.unit || "px")
                                color: Theme.muted
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.bodySize
                            }
                            SettingsSlider {
                                id: range
                                objectName: row.key
                                Accessible.name: row.label
                                Accessible.description: row.description
                                from: row.modelData.minimum
                                to: row.modelData.maximum
                                value: preferences.values[row.key]
                                onCommitted: amount => preferences.change(row.key, amount)
                            }
                        }
                    }
                }
            }
            ColumnLayout {
                id: extras
                Layout.fillWidth: true
                visible: children.length > 0
                spacing: 0
            }
        }
    }
}
