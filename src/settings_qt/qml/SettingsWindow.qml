import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    objectName: "settingsWindow"
    property bool mica: false
    property bool nativeCaption: false
    property bool nativeMaximized: false
    readonly property bool maximized: nativeCaption ? nativeMaximized : visibility === Window.Maximized
    property int nativeCaptionHover: 0
    property int nativeCaptionPress: 0
    signal nativeMaximizeRequested()
    readonly property int resizeMargin: Theme.unit
    property int pageIndex: -1
    readonly property bool quickSetup: pageIndex === -1
    property var pendingPinReview: null
    readonly property var pages: [
        { key: "appearance", title: "Appearance", icon: "\ue790", source: "AppearancePage.qml" },
        { key: "dock", title: "Dock & Island", icon: "\ue7f4", source: "DockPage.qml" },
        { key: "widgets", title: "Widget gallery", icon: "\ue80a", source: "WidgetPage.qml" },
        { key: "clock", title: "Clock", icon: "\ue823", source: "ClockPage.qml" },
        { key: "startup", title: "Startup & Recovery", icon: "\ue72c", source: "StartupPage.qml" },
        { key: "search", title: "Search & Taskbar", icon: "\ue721", source: "SearchPage.qml", requiresSearch: true },
        { key: "about", title: "About", icon: "\ue946", source: "AboutPage.qml" }
    ]
    width: Theme.controlHeight * 23
    height: Theme.controlHeight * 20
    minimumWidth: Theme.controlHeight * 18
    minimumHeight: Theme.controlHeight * 12
    title: "GlassDesk Settings"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint | Qt.WindowSystemMenuHint
    color: "transparent"
    background: Rectangle { color: window.mica ? Theme.micaChrome : Theme.base }
    font.family: Theme.fontFamily
    font.pixelSize: Theme.bodySize

    function openPage(key) {
        if (key === "quick") {
            pendingPinReview = null
            pageIndex = -1
            return
        }
        const index = pages.findIndex(page => page.key === key)
        if (index < 0 || (pages[index].requiresSearch && !preferences.searchAvailable))
            return
        pendingPinReview = null
        pageIndex = index
    }

    function openPins(review) {
        openPage("dock")
        pendingPinReview = review
        Qt.callLater(openPendingPins)
    }

    function openPendingPins() {
        if (pendingPinReview !== null && pageLoader.item?.objectName === "dockPage") {
            const review = pendingPinReview
            pendingPinReview = null
            pageLoader.item.openPins(review)
        }
    }

    function toggleMaximized() {
        if (nativeCaption)
            nativeMaximizeRequested()
        else if (maximized)
            showNormal()
        else
            showMaximized()
    }

    component CaptionButton: ToolButton {
        id: button
        required property string glyph
        required property int hitCode
        property bool destructive: false
        readonly property bool captionHovered: hovered || window.nativeCaptionHover === hitCode
        readonly property bool pressedHere: down || (captionHovered && window.nativeCaptionPress === hitCode)
        implicitWidth: 46
        implicitHeight: 32
        padding: 0
        hoverEnabled: true
        contentItem: FluentIcon {
            text: button.glyph
            color: button.destructive && (button.captionHovered || button.pressedHere) ? "white" : Theme.ink
            font.pixelSize: 10
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            Rectangle {
                anchors.centerIn: parent
                width: 24
                height: 24
                radius: Theme.radius
                z: -1
                color: window.mica ? Theme.micaTextScrim : "transparent"
            }
            color: button.pressedHere ? (button.destructive ? "#b91d2a" : Qt.alpha(Theme.ink, 0.18))
                   : button.captionHovered ? (button.destructive ? "#c42b1c" : Qt.alpha(Theme.ink, 0.10))
                   : "transparent"
            border.width: button.visualFocus ? Theme.line * 2 : 0
            border.color: Theme.focus
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {
            id: titleBar
            objectName: "titleBar"
            Layout.fillWidth: true
            spacing: 0
            Item {
                id: captionDragArea
                objectName: "captionDragArea"
                Layout.fillWidth: true
                Layout.preferredHeight: minimizeButton.implicitHeight
                Rectangle {
                    anchors.fill: captionLabel
                    anchors.margins: -Theme.unit
                    radius: Theme.radius
                    color: window.mica ? Theme.micaTextScrim : "transparent"
                }
                Row {
                    id: captionLabel
                    anchors.left: parent.left
                    anchors.leftMargin: Theme.padding
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Theme.gap
                    Image {
                        source: "../../assets/glassdesk.png"
                        width: Theme.iconSize + 2
                        height: width
                        sourceSize: Qt.size(64, 64)
                        mipmap: true
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Text {
                        text: window.title
                        anchors.verticalCenter: parent.verticalCenter
                        font: window.font
                        color: Theme.ink
                    }
                }
                TapHandler { onDoubleTapped: window.toggleMaximized() }
                DragHandler {
                    target: null
                    onActiveChanged: if (active) window.startSystemMove()
                }
            }
            CaptionButton {
                id: minimizeButton
                objectName: "captionMinimize"
                hitCode: 8
                glyph: "\ue921"
                Accessible.name: "Minimize"
                onClicked: window.showMinimized()
            }
            CaptionButton {
                objectName: "captionMaximize"
                hitCode: 9
                glyph: window.maximized ? "\ue923" : "\ue922"
                Accessible.name: window.maximized ? "Restore" : "Maximize"
                onClicked: window.toggleMaximized()
            }
            CaptionButton {
                objectName: "captionClose"
                hitCode: 20
                glyph: "\ue8bb"
                destructive: true
                Accessible.name: "Close"
                onClicked: window.close()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            ColumnLayout {
                visible: !window.quickSetup
                Layout.fillWidth: false
                Layout.preferredWidth: Theme.controlHeight * 5 + Theme.padding
                Layout.fillHeight: true
                Layout.topMargin: Theme.padding
                Layout.leftMargin: Theme.padding
                Layout.rightMargin: Theme.gap
                spacing: Theme.unit
                SettingsButton {
                    objectName: "quickSetupNavigation"
                    Layout.fillWidth: true
                    quiet: true
                    scrim: window.mica ? Theme.micaTextScrim : "transparent"
                    text: "Quick setup"
                    glyph: "\ue713"
                    onClicked: window.openPage("quick")
                }
                Repeater {
                    id: advancedPages
                    model: window.pages
                    SettingsButton {
                        required property var modelData
                        required property int index
                        objectName: "page_" + index
                        visible: !modelData.requiresSearch || preferences.searchAvailable
                        Layout.fillWidth: true
                        quiet: true
                        scrim: window.mica ? Theme.micaTextScrim : "transparent"
                        selected: window.pageIndex === index
                        text: modelData.title
                        glyph: modelData.icon
                        Accessible.role: Accessible.PageTab
                        Accessible.selected: selected
                        onClicked: window.openPage(modelData.key)
                    }
                }
                Item { Layout.fillHeight: true }
            }
            Rectangle {
                Layout.fillHeight: true
                Layout.fillWidth: true
                Layout.leftMargin: window.quickSetup ? Math.min(40, (window.width - 720) / 4) : 0
                Layout.rightMargin: window.quickSetup ? Math.min(40, (window.width - 720) / 4) : 0
                color: Theme.panel
                radius: Theme.radius
                border.color: Theme.border
                border.width: Theme.line
                Rectangle {
                    anchors.fill: parent
                    radius: parent.radius
                    z: -1
                    color: window.mica ? Theme.micaTextScrim : "transparent"
                }
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 0
                    InfoBar {
                        objectName: "settingsError"
                        Layout.fillWidth: true
                        Layout.margins: Theme.gap
                        text: preferences.saveError
                    }
                    Loader {
                        id: pageLoader
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        // Dock & Island owns nested dialogs and their delegates.
                        // Finish creating them before this Loader can replace the page.
                        asynchronous: window.pageIndex > 1
                        source: window.quickSetup ? "QuickSetupPage.qml"
                                                  : window.pages[window.pageIndex].source
                        onLoaded: Qt.callLater(window.openPendingPins)
                        Connections {
                            target: window.quickSetup ? pageLoader.item : null
                            function onAdvancedRequested() {
                                window.openPage("appearance")
                                Qt.callLater(() => advancedPages.itemAt(0).forceActiveFocus(Qt.TabFocusReason))
                            }
                        }
                    }
                }
            }
        }
    }

    Repeater {
        model: [Qt.LeftEdge, Qt.TopEdge, Qt.RightEdge, Qt.BottomEdge,
                Qt.LeftEdge | Qt.TopEdge,
                Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool leftEdge: (modelData & Qt.LeftEdge) !== 0
            readonly property bool rightEdge: (modelData & Qt.RightEdge) !== 0
            readonly property bool topEdge: (modelData & Qt.TopEdge) !== 0
            readonly property bool bottomEdge: (modelData & Qt.BottomEdge) !== 0
            readonly property bool corner: (leftEdge || rightEdge) && (topEdge || bottomEdge)
            enabled: !window.maximized
            width: leftEdge || rightEdge ? window.resizeMargin
                   : topEdge ? captionDragArea.width : window.width
            height: topEdge || bottomEdge ? window.resizeMargin
                    : rightEdge ? window.height - titleBar.height : window.height
            x: rightEdge ? window.width - width : 0
            y: bottomEdge ? window.height - height
               : rightEdge ? titleBar.height : 0
            cursorShape: corner ? (leftEdge === topEdge ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor)
                       : leftEdge || rightEdge ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: window.startSystemResize(modelData)
        }
    }
}
