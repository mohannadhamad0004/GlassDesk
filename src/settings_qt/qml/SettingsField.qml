import QtQuick
import QtQuick.Controls.Basic

TextField {
    implicitHeight: Theme.controlHeight
    padding: Theme.gap
    font.family: Theme.fontFamily
    font.pixelSize: Theme.bodySize
    color: Theme.ink
    placeholderTextColor: Theme.muted
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentInk
    background: ControlFrame { highlighted: parent.activeFocus }
}
