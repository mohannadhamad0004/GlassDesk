import QtQuick

Rectangle {
    id: frame
    property bool highlighted: false
    // Larger cards catch light along their top edge, like the overlays.
    property bool glassy: false
    radius: Theme.radius
    color: Theme.panel
    border.color: highlighted ? Theme.focus : Theme.border
    border.width: Theme.line * (highlighted ? 2 : 1)

    Rectangle {
        visible: frame.glassy
        x: frame.radius
        y: 0
        width: Math.max(0, parent.width - 2 * frame.radius)
        height: Theme.line
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.alpha("white", 0) }
            GradientStop { position: 0.3; color: Qt.alpha("white", preferences.dark ? 0.42 : 0.95) }
            GradientStop { position: 1.0; color: Qt.alpha("white", 0) }
        }
    }
}
