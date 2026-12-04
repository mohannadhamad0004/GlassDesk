import QtQuick

Rectangle {
    property bool highlighted: false
    radius: Theme.radius
    color: Theme.panel
    border.color: highlighted ? Theme.focus : Theme.border
    border.width: Theme.line * (highlighted ? 2 : 1)
}
