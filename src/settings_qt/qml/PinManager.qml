import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

SettingsDialog {
    id: manager
    objectName: "pinManager"
    title: "Dock pins"

    function manage() {
        reviewDialog.close()
        preferences.reload()
        open()
    }

    function review() {
        reviewDialog.selectedPaths = []
        preferences.reviewPins()
        reviewDialog.open()
    }

    contentItem: ColumnLayout {
        spacing: Theme.gap
        Flow {
            Layout.fillWidth: true
            spacing: Theme.unit
            SettingsButton {
                objectName: "pinLibrary"
                text: "App library…"
                onClicked: {
                    library.selectedPaths = []
                    query.clear()
                    preferences.loadCatalog()
                    library.open()
                    query.forceActiveFocus()
                }
            }
            SettingsButton { objectName: "pinFile"; text: "Add file…"; onClicked: fileDialog.open() }
            SettingsButton {
                objectName: "pinWebsite"
                text: "Add website…"
                onClicked: {
                    address.clear()
                    website.open()
                    address.forceActiveFocus()
                }
            }
            SettingsButton { text: "Review similar pins…"; onClicked: manager.review() }
            SettingsButton {
                objectName: "createDockStack"
                visible: preferences.stacksSupported
                text: "New stack…"
                onClicked: stackEditor.edit("")
            }
        }
        ListView {
            objectName: "pinList"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, Theme.controlHeight * 6)
            clip: true
            // Hidden pins and cached offscreen rows do not need delegate incubation.
            cacheBuffer: 0
            model: manager.visible ? preferences.dockLayout : []
            ScrollBar.vertical: ScrollBar {}
            delegate: SettingRow {
                id: pin
                required property int index
                required property var modelData
                width: ListView.view.width - Theme.unit * 2
                label: modelData.name
                readonly property bool isStack: modelData.kind === "stack"
                descriptionKey: isStack ? "stackOrder" : "pinOrder"
                leading: Item {
                    implicitWidth: Theme.iconSize
                    implicitHeight: Theme.iconSize

                    Image {
                        id: shellIcon
                        objectName: "pinShellIcon_" + pin.index
                        anchors.fill: parent
                        readonly property int devicePixels: Math.round(width * Screen.devicePixelRatio)
                        readonly property string path: pin.modelData.path
                        source: manager.visible && devicePixels > 0 && path && !preferences.isWebLink(path)
                                ? "image://shellicon/" + encodeURIComponent(path) + "?px=" + devicePixels
                                : ""
                        visible: status === Image.Ready && sourceSize.width > 1
                        Accessible.ignored: true
                    }
                    FluentIcon {
                        objectName: "pinFallbackIcon_" + pin.index
                        anchors.centerIn: parent
                        text: pin.isStack ? "\ue8b7" : "\ue71d"
                        visible: !shellIcon.visible
                    }
                }
                SettingsButton {
                    objectName: "movePinUp_" + pin.index
                    glyph: "\ue74a"
                    Accessible.name: "Move " + pin.label + " up"
                    enabled: pin.index > 0
                    onClicked: preferences.moveDockItem(pin.modelData.id, -1)
                }
                SettingsButton {
                    objectName: "movePinDown_" + pin.index
                    glyph: "\ue74b"
                    Accessible.name: "Move " + pin.label + " down"
                    enabled: pin.index < preferences.dockLayout.length - 1
                    onClicked: preferences.moveDockItem(pin.modelData.id, 1)
                }
                SettingsButton {
                    objectName: "removePin_" + pin.index
                    glyph: "\ue74d"
                    visible: !pin.isStack
                    Accessible.name: "Remove " + pin.label
                    onClicked: preferences.removePin(pin.modelData.path)
                }
                SettingsButton {
                    objectName: "editStack_" + pin.index
                    glyph: "\ue70f"
                    visible: pin.isStack
                    Accessible.name: "Edit " + pin.label
                    onClicked: stackEditor.edit(pin.modelData.stackId)
                }
            }
        }
        Text {
            visible: preferences.dockLayout.length === 0
            text: "No dock pins or stacks yet."
            color: Theme.muted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.bodySize
        }
        InfoBar { Layout.fillWidth: true; text: preferences.saveError }
        SettingsButton {
            text: "Done"
            Layout.alignment: Qt.AlignRight
            onClicked: manager.accept()
        }
    }

    StackEditor { id: stackEditor }

    SettingsDialog {
        id: library
        objectName: "pinLibraryDialog"
        title: "App library"
        property var selectedPaths: []

        contentItem: ColumnLayout {
            spacing: Theme.gap
            SettingsField {
                id: query
                objectName: "appQuery"
                Layout.fillWidth: true
                placeholderText: "Find an app or shortcut"
                Accessible.name: placeholderText
            }
            Text {
                text: preferences.catalogBusy ? "Finding installed apps…"
                      : "%1 apps and shortcuts".arg(preferences.catalogCount)
                color: Theme.muted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.bodySize
            }
            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.controlHeight * 6
                clip: true
                model: library.visible && !preferences.catalogBusy ? preferences.searchCatalog(query.text) : []
                ScrollBar.vertical: ScrollBar {}
                delegate: SettingsButton {
                    required property var modelData
                    required property int index
                    objectName: "catalogApp_" + index
                    width: ListView.view.width - Theme.unit * 2
                    text: modelData.name
                    quiet: true
                    glyph: "\ue71d"
                    selected: library.selectedPaths.includes(modelData.path)
                    Accessible.checkable: true
                    Accessible.checked: selected
                    onClicked: {
                        const path = modelData.path
                        library.selectedPaths = selected ? library.selectedPaths.filter(item => item !== path)
                                                       : library.selectedPaths.concat(path)
                    }
                }
            }
            InfoBar { Layout.fillWidth: true; text: preferences.saveError }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                SettingsButton { text: "Cancel"; onClicked: library.reject() }
                SettingsButton {
                    objectName: "addSelectedApps"
                    text: "Pin selected"
                    selected: true
                    enabled: library.selectedPaths.length > 0
                    onClicked: {
                        if (preferences.addCatalogPins(library.selectedPaths))
                            library.accept()
                    }
                }
            }
        }
    }

    PinFileDialog { id: fileDialog }

    SettingsDialog {
        id: website
        objectName: "pinWebsiteDialog"
        title: "Add website"
        function saveWebsite() {
            if (address.text.trim() && preferences.addWebsite(address.text))
                accept()
        }

        contentItem: ColumnLayout {
            spacing: Theme.gap
            SettingsField {
                id: address
                objectName: "websiteAddress"
                Layout.fillWidth: true
                placeholderText: "https://example.com"
                Accessible.name: "Website address"
                onAccepted: website.saveWebsite()
            }
            InfoBar { Layout.fillWidth: true; text: preferences.saveError }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                SettingsButton { text: "Cancel"; onClicked: website.reject() }
                SettingsButton {
                    objectName: "addWebsite"
                    text: "Pin website"
                    selected: true
                    enabled: address.text.trim().length > 0
                    onClicked: website.saveWebsite()
                }
            }
        }
    }

    SettingsDialog {
        id: reviewDialog
        objectName: "reviewPinsDialog"
        // Review can open before the manager's content has joined the window.
        parent: manager.parent
        title: "Review similar pins"
        property var selectedPaths: []

        contentItem: ColumnLayout {
            spacing: Theme.gap
            Text {
                Layout.fillWidth: true
                text: preferences.reviewBusy ? "Checking application targets…"
                      : preferences.similarPins.length === 0 ? "No pins share an application target."
                      : "Select pins to remove. Shortcuts can open different profiles or arguments."
                wrapMode: Text.Wrap
                color: Theme.ink
                font.family: Theme.fontFamily
                font.pixelSize: Theme.bodySize
            }
            ScrollView {
                id: reviewList
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(groups.implicitHeight, Theme.controlHeight * 6)
                contentWidth: availableWidth
                visible: preferences.similarPins.length > 0
                clip: true
                ColumnLayout {
                    id: groups
                    width: reviewList.availableWidth
                    spacing: Theme.gap
                    Repeater {
                        model: preferences.similarPins
                        ControlFrame {
                            id: target
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: entries.implicitHeight + 2 * Theme.unit
                            ColumnLayout {
                                id: entries
                                anchors.fill: parent
                                anchors.margins: Theme.unit
                                spacing: 0
                                Repeater {
                                    model: target.modelData
                                    SettingRow {
                                        id: entry
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true
                                        label: modelData.name + "\n" + (modelData.path || "Built-in control")
                                        descriptionKey: "reviewPin"
                                        divider: index < target.modelData.length - 1
                                        SettingsSwitch {
                                            objectName: "reviewPin_" + entry.modelData.path
                                            Accessible.name: "Remove " + entry.modelData.name
                                            enabled: entry.modelData.path !== ""
                                            checked: reviewDialog.selectedPaths.includes(entry.modelData.path)
                                            onToggled: {
                                                const path = entry.modelData.path
                                                reviewDialog.selectedPaths = checked
                                                    ? reviewDialog.selectedPaths.concat(path)
                                                    : reviewDialog.selectedPaths.filter(item => item !== path)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            InfoBar { Layout.fillWidth: true; text: preferences.saveError }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                SettingsButton { text: "Close"; onClicked: reviewDialog.reject() }
                SettingsButton {
                    objectName: "confirmPinReview"
                    text: "Remove selected…"
                    selected: true
                    enabled: reviewDialog.selectedPaths.length > 0
                    onClicked: removeDialog.open()
                }
            }
        }

        ConfirmDialog {
            id: removeDialog
            objectName: "removeSimilarPinsDialog"
            title: "Remove selected pins?"
            message: "Remove %1 selected pin(s) from the dock?".arg(reviewDialog.selectedPaths.length)
            action: "Remove pins"
            onAccepted: {
                if (preferences.removeSimilarPins(reviewDialog.selectedPaths))
                    reviewDialog.accept()
            }
        }
    }
}
