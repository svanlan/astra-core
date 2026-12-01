pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

ScreenPage {
    id: screen
    heading: ""
    description: ""
    readonly property var core: VoiceController.core
    readonly property var cameras: core.cameras?.cameras || []
    readonly property int onlineCount: cameras.filter(camera => camera.online).length
    property string focusedCamera: ""
    readonly property int snapshotRefreshSeconds: securityPrefs.snapshotRefreshSeconds
    readonly property int preferredGridColumns: securityPrefs.gridColumns
    Core.Settings {
        id: securityPrefs
        category: "Security"
        property int snapshotRefreshSeconds: 15
        property int gridColumns: 0
    }

    function focusCamera(entity) {
        focusedCamera = entity
        for (let i = 0; i < cameraCards.count; ++i) {
            const card = cameraCards.itemAt(i)
            if (card?.modelData.id !== entity) continue
            const row = card.mapToItem(contentItem.contentItem, 0, 0)
            contentItem.contentY = Math.max(0, Math.min(row.y, contentItem.contentHeight - contentItem.height))
            card.liveButton.forceActiveFocus()
            break
        }
    }

    Component.onCompleted: if (core.refreshCameras) core.refreshCameras()
    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { if (screen.core.connected) screen.core.refreshCameras() }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap
        StatusTag {
            text: !screen.core.connected ? "CORE OFFLINE"
                : screen.cameras.length ? (screen.onlineCount + "/" + screen.cameras.length + " ONLINE")
                : screen.core.cameras?.cameras ? "NO CAMERAS" : "LOADING"
            indicator: !screen.core.connected ? Theme.warning : screen.onlineCount > 0 ? Theme.success : Theme.muted
        }
        TerminalText {
            Layout.fillWidth: true
            text: screen.core.cameras?.error || ""
            visible: !!text
            color: Theme.warning
            micro: true
            elide: Text.ElideRight
        }
        Item { Layout.fillWidth: true; visible: !screen.core.cameras?.error }
        IconControl {
            glyphName: "refresh"
            Accessible.name: "Refresh cameras"
            enabled: screen.core.connected
            onClicked: screen.core.refreshCameras()
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: screen.preferredGridColumns > 0 ? screen.preferredGridColumns : (screen.width >= 960 ? 3 : screen.width >= 560 ? 2 : 1)
        columnSpacing: Theme.gap
        rowSpacing: Theme.gap

        Repeater {
            id: cameraCards
            model: screen.cameras
            delegate: Rectangle {
                id: card
                required property var modelData
                property alias liveButton: cameraButton
                readonly property bool isHome: screen.core.homeCamera === modelData.id
                readonly property bool canStream: screen.core.connected && modelData.online && modelData.stream
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                implicitHeight: tileColumn.implicitHeight
                radius: 6
                clip: true
                color: Theme.rail
                border.width: cameraButton.visualFocus ? 2 : 1
                border.color: cameraButton.visualFocus ? Theme.cyan
                    : cameraButton.down ? Theme.accent
                    : isHome ? Theme.accentEdge : Theme.border

                ColumnLayout {
                    id: tileColumn
                    width: parent.width
                    spacing: 0

                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: width > 0 ? Math.max(130, Math.round(width * 9 / 16)) : 160

                        Rectangle {
                            anchors.fill: parent
                            color: Theme.background
                        }

                        CameraSnapshot {
                            anchors.fill: parent
                            entity: card.modelData.id
                            available: card.modelData.online
                            refreshInterval: screen.snapshotRefreshSeconds * 1000
                        }

                        AbstractButton {
                            id: cameraButton
                            anchors.fill: parent
                            enabled: card.canStream
                            Accessible.name: "Open live view for " + card.modelData.name
                            onClicked: screen.core.cameraRequested(card.modelData.id, card.modelData.name)
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 38
                        color: Theme.panel

                        Rectangle {
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.right: parent.right
                            height: 1
                            color: Theme.border
                            opacity: 0.6
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 6
                            spacing: 8

                            Rectangle {
                                width: 7
                                height: 7
                                radius: 4
                                color: !card.modelData.online ? Theme.muted : card.modelData.stream ? Theme.success : Theme.warning
                            }

                            TerminalText {
                                Layout.fillWidth: true
                                text: card.modelData.name
                                font.family: Theme.display
                                font.weight: Font.Medium
                                font.pixelSize: Theme.caption
                                elide: Text.ElideRight
                            }

                            Glyph {
                                visible: card.modelData.sound === true
                                width: 14
                                height: 14
                                name: "signal"
                                ink: Theme.cyan
                            }

                            AbstractButton {
                                id: homeToggle
                                implicitWidth: 32
                                implicitHeight: 32
                                Accessible.name: (card.isHome ? "Shown on Home Screen: " : "Show on Home Screen: ") + card.modelData.name
                                onClicked: screen.core.homeCamera = card.modelData.id
                                background: Rectangle {
                                    radius: 4
                                    color: card.isHome ? Theme.accentFill : homeToggle.down ? Theme.surface : "transparent"
                                    border.width: homeToggle.visualFocus ? 1 : 0
                                    border.color: Theme.cyan
                                }
                                Glyph {
                                    anchors.centerIn: parent
                                    width: 15
                                    height: 15
                                    name: "home"
                                    ink: card.isHome ? Theme.accent : Theme.muted
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
