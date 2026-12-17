import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: page
    required property string title
    property Component headerAction
    property int contentInset: Theme.padding * 2
    default property alias sections: body.data
    contentWidth: availableWidth
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        id: body
        x: page.contentInset
        width: Math.max(0, page.availableWidth - 2 * page.contentInset)
        spacing: Theme.gap

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap
            Layout.bottomMargin: Theme.unit
            Text {
                Layout.fillWidth: true
                text: page.title
                color: Theme.ink
                font.family: Theme.fontFamily
                font.pixelSize: Theme.titleSize * 2
                font.weight: Theme.titleWeight
            }
            Loader {
                visible: page.headerAction !== null
                sourceComponent: page.headerAction
            }
        }
    }
}
