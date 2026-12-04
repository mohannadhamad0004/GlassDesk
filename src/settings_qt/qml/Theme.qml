pragma Singleton

import QtQuick

QtObject {
    function rgba(value) {
        return Qt.rgba(value[0] / 255, value[1] / 255, value[2] / 255, value[3])
    }

    readonly property int unit: design.space.grid
    readonly property int padding: design.space.widget_padding
    readonly property int gap: design.space.widget_gap
    readonly property int radius: design.radius.control
    readonly property int line: design.glass.border.width
    readonly property int controlHeight: design.space.dock_icon
    readonly property int iconSize: design.space.icon_small
    readonly property int bodySize: design.type.body.size
    readonly property int titleSize: design.type.title.size
    readonly property int titleWeight: design.type.title.weight
    readonly property string fontFamily: typeface
    readonly property string iconFamily: iconFace
    readonly property color base: preferences.dark ? design.glass.tint : "white"
    readonly property color ink: preferences.dark ? rgba(design.color.text_primary) : design.glass.tint
    readonly property color muted: preferences.dark ? rgba(design.color.text_secondary)
                                                    : Qt.alpha(ink, design.color.text_secondary[3])
    readonly property color accent: design.color.accent
    readonly property color focus: preferences.dark ? accent : ink
    readonly property color accentInk: design.glass.tint
    readonly property color border: Qt.alpha(ink, design.glass.border.top[3])
    readonly property color panel: Qt.alpha(ink, design.glass.border.bottom[3])
    readonly property color hover: Qt.alpha(ink, design.glass.sheen.top[3])
    readonly property color popup: Qt.tint(base, hover)
    readonly property int hoverDuration: duration(design.motion.hover_ms)
    readonly property int popupDuration: duration(design.motion.open_close_ms)
    readonly property var curve: design.motion.easing.concat([1, 1])

    function duration(ms) {
        const speed = preferences.values.animation_speed
        return speed > 0 ? Math.round(ms * 100 / speed) : 0
    }
}
