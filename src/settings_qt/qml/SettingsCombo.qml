pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic

ComboBox {
    id: control
    required property string settingKey
    property bool openAbove: false
    objectName: settingKey
    displayText: currentIndex < 0 ? "" : preferences.optionLabel(settingKey, currentText)
    implicitWidth: Theme.controlHeight * 4
    implicitHeight: Theme.controlHeight
    leftPadding: Theme.gap
    rightPadding: Theme.gap * 2 + Theme.iconSize
    hoverEnabled: true
    font.family: Theme.fontFamily
    font.pixelSize: Theme.bodySize

    contentItem: Text {
        text: control.displayText
        font: control.font
        color: Theme.ink
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: FluentIcon {
        x: control.width - width - Theme.gap
        y: (control.height - height) / 2
        text: "\ue70d"
    }
    background: ControlFrame {
        highlighted: control.visualFocus
        color: control.hovered ? Theme.hover : Theme.panel
    }
    delegate: ItemDelegate {
        id: option
        required property var modelData
        required property int index
        width: ListView.view.width
        height: Theme.controlHeight
        leftPadding: Theme.gap
        highlighted: control.highlightedIndex === index
        text: preferences.optionLabel(control.settingKey, modelData)
        font: control.font
        contentItem: Text {
            text: option.text
            color: Theme.ink
            font: option.font
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: Theme.radius
            color: option.highlighted || option.hovered ? Theme.hover : "transparent"
            Rectangle {
                visible: control.currentIndex === option.index
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                height: Theme.iconSize
                width: Theme.unit
                radius: width / 2
                color: Theme.focus
            }
        }
    }
    popup: Popup {
        id: menu
        objectName: control.objectName + "Popup"
        popupType: Popup.Item
        y: control.openAbove ? -height - Theme.unit : control.height + Theme.unit
        width: control.width
        padding: Theme.unit
        margins: Theme.unit
        height: Math.min(options.contentHeight + 2 * padding, control.Window.height - 2 * margins)
        contentItem: ListView {
            id: options
            clip: true
            model: menu.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
            ScrollIndicator.vertical: ScrollIndicator {}
        }
        background: ControlFrame { color: Theme.popup }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.popupDuration } }
        exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.popupDuration } }
    }
}
