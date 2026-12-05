import QtQuick
import QtQuick.Layouts

PageLayout {
    id: page
    objectName: "widgetPage"
    title: "Widget gallery"

    SettingsGroup {
        title: "Workspace"
        rows: preferences.groups.workspace
        SettingRow {
            Layout.fillWidth: true
            label: "Widget positions and sizes"
            descriptionKey: "resetWidgetPositions"
            divider: false
            SettingsButton {
                objectName: "resetWidgetPositions"
                text: "Reset layout"
                onClicked: preferences.resetWidgetPositions()
            }
        }
    }

    SettingsGroup {
        title: "Your widgets"
        Layout.bottomMargin: Theme.padding
        Repeater {
            model: preferences.widgetNames
            SettingRow {
                id: row
                required property string modelData
                required property int index
                Layout.fillWidth: true
                label: modelData
                descriptionKey: "widgetVisibilitySize"
                divider: index < preferences.widgetNames.length - 1
                leading: WidgetMiniature { widget: row.modelData }
                SettingsButton {
                    objectName: "size_" + row.modelData
                    text: "Size…"
                    Accessible.name: row.modelData + " size"
                    onClicked: sizeDialog.choose(row.modelData)
                }
                SettingsSwitch {
                    objectName: "show_" + row.modelData
                    Accessible.name: "Show " + row.modelData
                    checked: preferences.widgets[row.modelData].show
                    onToggled: preferences.showWidget(row.modelData, checked)
                }
            }
        }
    }

    SettingsDialog {
        id: sizeDialog
        objectName: "widgetSizeDialog"
        property string widget: "Clock"
        title: widget + " size"

        function choose(name) {
            widget = name
            const entry = preferences.widgets[name]
            widthField.text = entry.w
            heightField.text = entry.h
            open()
            widthField.forceActiveFocus()
            widthField.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: Theme.gap
            RowLayout {
                spacing: Theme.gap
                SettingsField {
                    id: widthField
                    objectName: "widgetWidth"
                    Layout.fillWidth: true
                    Accessible.name: "Width in DIPs"
                    Accessible.description: preferences.descriptions.widgetWidth
                    validator: IntValidator {
                        bottom: preferences.widgetLimits.width[0]
                        top: preferences.widgetLimits.width[1]
                    }
                }
                SettingsField {
                    id: heightField
                    objectName: "widgetHeight"
                    Layout.fillWidth: true
                    Accessible.name: "Height in DIPs"
                    Accessible.description: preferences.descriptions.widgetHeight
                    validator: IntValidator {
                        bottom: preferences.widgetLimits.height[0]
                        top: preferences.widgetLimits.height[1]
                    }
                }
            }
            Text {
                text: "Width %1–%2 DIPs · Height %3–%4 DIPs"
                    .arg(preferences.widgetLimits.width[0]).arg(preferences.widgetLimits.width[1])
                    .arg(preferences.widgetLimits.height[0]).arg(preferences.widgetLimits.height[1])
                color: Theme.muted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.bodySize
            }
            InfoBar {
                Layout.fillWidth: true
                text: preferences.saveError
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                SettingsButton { text: "Cancel"; onClicked: sizeDialog.reject() }
                SettingsButton {
                    objectName: "saveWidgetSize"
                    text: "Save size"
                    selected: true
                    enabled: widthField.acceptableInput && heightField.acceptableInput
                    onClicked: {
                        if (preferences.sizeWidget(sizeDialog.widget, Number(widthField.text), Number(heightField.text)))
                            sizeDialog.accept()
                    }
                }
            }
        }
    }
}
