import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: page
    required property string title
    default property alias sections: body.data
    contentWidth: availableWidth
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        id: body
        x: Theme.padding * 2
        width: Math.max(0, page.availableWidth - 4 * Theme.padding)
        spacing: Theme.gap

        Text {
            text: page.title
            color: Theme.ink
            font.family: Theme.fontFamily
            font.pixelSize: Theme.titleSize * 2
            font.weight: Theme.titleWeight
            Layout.topMargin: Theme.gap
            Layout.bottomMargin: Theme.unit
        }
    }
}
