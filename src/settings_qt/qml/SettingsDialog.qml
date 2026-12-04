import QtQuick
import QtQuick.Controls.Basic

Dialog {
    id: dialog
    modal: true
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(parent ? parent.width - 2 * Theme.padding : implicitWidth,
                    Theme.controlHeight * 12)
    padding: Theme.padding
    spacing: Theme.gap
    closePolicy: Popup.CloseOnEscape

    header: Text {
        text: dialog.title
        topPadding: Theme.padding
        leftPadding: Theme.padding
        rightPadding: Theme.padding
        font.family: Theme.fontFamily
        font.pixelSize: Theme.titleSize
        font.weight: Theme.titleWeight
        color: Theme.ink
    }
    background: ControlFrame { color: Theme.popup }
    Overlay.modal: Rectangle {
        color: Theme.rgba(design.glass.shadow[1].color)
    }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.popupDuration }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.popupDuration }
    }
}
