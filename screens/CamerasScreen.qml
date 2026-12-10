pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

Item {
    id: screen
    readonly property var core: VoiceController.core
    readonly property var cameras: core.cameras?.cameras || []
    readonly property int onlineCount: cameras.filter(camera => camera.online).length
    property string focusedCamera: ""
    readonly property var activeCamera: {
        if (focusedCamera) {
            const match = cameras.find(c => c.id === focusedCamera)
            if (match) return match
        }
        if (core.homeCamera) {
            const homeMatch = cameras.find(c => c.id === core.homeCamera)
            if (homeMatch) return homeMatch
        }
        return cameras.length > 0 ? cameras[0] : null
    }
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
    }

    Component.onCompleted: if (core.refreshCameras) core.refreshCameras()
    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { if (screen.core.connected) screen.core.refreshCameras() }
    }

    // Continuous atmospheric backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.background }
            GradientStop { position: 1.0; color: "#040810" }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 28
        anchors.rightMargin: 28
        anchors.topMargin: 18
        anchors.bottomMargin: 14
        spacing: 14

        // Top minimalist header strip
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            TerminalText {
                text: "CAMERAS & SENTINEL"
                font.family: Theme.display
                font.pixelSize: 22
                font.weight: Font.Medium
                font.letterSpacing: 2.2
            }

            Rectangle {
                implicitHeight: 28
                implicitWidth: statusRow.implicitWidth + 20
                radius: 14
                color: !screen.core.connected ? Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.14)
                     : screen.onlineCount > 0 ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.14)
                     : Qt.rgba(1, 1, 1, 0.05)
                border.color: !screen.core.connected ? Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.4)
                            : screen.onlineCount > 0 ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.4)
                            : Qt.rgba(1, 1, 1, 0.12)
                RowLayout {
                    id: statusRow
                    anchors.centerIn: parent
                    spacing: 6
                    Rectangle {
                        width: 7; height: 7; radius: 4
                        color: !screen.core.connected ? Theme.warning : screen.onlineCount > 0 ? Theme.success : Theme.muted
                    }
                    TerminalText {
                        text: !screen.core.connected ? "CORE OFFLINE"
                            : screen.cameras.length ? (screen.onlineCount + " / " + screen.cameras.length + " ONLINE")
                            : screen.core.cameras?.cameras ? "NO CAMERAS" : "CONNECTING"
                        font.pixelSize: 12
                        font.letterSpacing: 1.0
                        color: !screen.core.connected ? Theme.warning : screen.onlineCount > 0 ? Theme.success : Theme.muted
                    }
                }
            }

            Rectangle {
                visible: screen.core.cameraMonitoring
                implicitHeight: 28
                implicitWidth: sentinelRow.implicitWidth + 20
                radius: 14
                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.45)
                RowLayout {
                    id: sentinelRow
                    anchors.centerIn: parent
                    spacing: 6
                    Rectangle { width: 7; height: 7; radius: 4; color: Theme.cyan }
                    TerminalText {
                        text: "SENTINEL ARMED · " + (screen.core.monitoredCamera || "MONITORING")
                        font.pixelSize: 12
                        font.letterSpacing: 0.8
                        color: Theme.cyan
                    }
                }
            }

            TerminalText {
                Layout.fillWidth: true
                text: screen.core.cameras?.error || ""
                visible: !!text
                color: Theme.warning
                font.pixelSize: 13
                elide: Text.ElideRight
            }
            Item { Layout.fillWidth: true; visible: !screen.core.cameras?.error }

            TerminalButton {
                text: "Refresh"
                glyphName: "refresh"
                subtle: true
                enabled: screen.core.connected
                Accessible.name: "Refresh cameras"
                onClicked: screen.core.refreshCameras()
            }
        }

        // Empty / Offline state
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.cameras.length === 0
            ColumnLayout {
                anchors.centerIn: parent
                spacing: 10
                Glyph { Layout.alignment: Qt.AlignHCenter; width: 44; height: 44; name: "camera"; ink: Theme.muted }
                TerminalText {
                    Layout.alignment: Qt.AlignHCenter
                    text: !screen.core.connected ? "Core offline — cameras unavailable" : "No cameras discovered"
                    font.pixelSize: 20
                    color: Theme.muted
                }
            }
        }

        // Footage-first two-column theater
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.cameras.length > 0
            spacing: 22

            // LEFT (65%): Prominent 16:9 featured camera stage
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                spacing: 12

                Rectangle {
                    id: stageFrame
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 18
                    clip: true
                    color: "#05090F"
                    border.width: 1
                    border.color: screen.activeCamera?.online ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.35) : Qt.rgba(1, 1, 1, 0.10)

                    CameraSnapshot {
                        anchors.fill: parent
                        entity: screen.activeCamera?.id || ""
                        available: !!screen.activeCamera?.online
                        refreshInterval: screen.snapshotRefreshSeconds * 1000
                    }

                    // Bottom atmospheric gradient scrim for camera title & actions
                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 92
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "transparent" }
                            GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.90) }
                        }
                    }

                    // Top-left live status badge
                    Rectangle {
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.margins: 16
                        height: 30
                        width: stageBadgeRow.implicitWidth + 20
                        radius: 15
                        color: Qt.rgba(0.03, 0.06, 0.11, 0.80)
                        border.color: Qt.rgba(1, 1, 1, 0.14)
                        RowLayout {
                            id: stageBadgeRow
                            anchors.centerIn: parent
                            spacing: 7
                            Rectangle {
                                width: 8; height: 8; radius: 4
                                color: screen.activeCamera?.online ? Theme.success : Theme.warning
                            }
                            TerminalText {
                                text: (screen.activeCamera?.name || "Camera").toUpperCase()
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                font.letterSpacing: 1.2
                            }
                        }
                    }

                    // Click entire stage to open live fullscreen
                    AbstractButton {
                        anchors.fill: parent
                        enabled: !!(screen.core.connected && screen.activeCamera?.online && screen.activeCamera?.stream)
                        Accessible.name: "Open live view for " + (screen.activeCamera?.name || "camera")
                        onClicked: if (screen.activeCamera) screen.core.cameraRequested(screen.activeCamera.id, screen.activeCamera.name)
                    }

                    // Bottom action bar inside stage
                    RowLayout {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.margins: 16
                        spacing: 10

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            TerminalText {
                                text: screen.activeCamera?.name || ""
                                font.pixelSize: 22
                                font.weight: Font.DemiBold
                            }
                            TerminalText {
                                text: screen.activeCamera?.online
                                    ? (screen.activeCamera?.stream ? "Tap footage for live HLS audio & video" : "Snapshot feed active")
                                    : "Camera offline"
                                font.pixelSize: 13
                                color: Theme.muted
                            }
                        }

                        TerminalButton {
                            text: screen.core.homeCamera === screen.activeCamera?.id ? "Pinned to Home" : "Pin to Home"
                            glyphName: "home"
                            selected: screen.core.homeCamera === screen.activeCamera?.id
                            enabled: !!screen.activeCamera
                            onClicked: if (screen.activeCamera) screen.core.homeCamera = screen.activeCamera.id
                        }

                        TerminalButton {
                            text: "Live Fullscreen"
                            glyphName: "expand"
                            primary: true
                            enabled: !!(screen.core.connected && screen.activeCamera?.online && screen.activeCamera?.stream)
                            onClicked: if (screen.activeCamera) screen.core.cameraRequested(screen.activeCamera.id, screen.activeCamera.name)
                        }
                    }
                }
            }

            // Hairline divider
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                color: Qt.rgba(1, 1, 1, 0.08)
            }

            // RIGHT (35%): Camera feed rail
            ColumnLayout {
                Layout.fillWidth: false
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(360, Math.max(290, screen.width * 0.30))
                Layout.minimumWidth: 280
                Layout.maximumWidth: 380
                spacing: 10

                TerminalText {
                    text: "ALL FEEDS"
                    font.pixelSize: 12
                    font.letterSpacing: 1.8
                    color: Theme.muted
                }

                ListView {
                    id: cameraList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 10
                    model: screen.cameras
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    delegate: Rectangle {
                        id: camRow
                        required property var modelData
                        readonly property bool isSelected: screen.activeCamera?.id === modelData.id
                        readonly property bool isHome: screen.core.homeCamera === modelData.id
                        readonly property bool isSentinel: screen.core.cameraMonitoring && screen.core.monitoredCamera === modelData.id

                        width: cameraList.width
                        height: 88
                        radius: 14
                        color: isSelected ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.12) : Qt.rgba(1, 1, 1, 0.03)
                        border.width: isSelected ? 1.5 : 1
                        border.color: isSelected ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.50) : Qt.rgba(1, 1, 1, 0.07)

                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 12

                            Rectangle {
                                Layout.preferredWidth: 112
                                Layout.fillHeight: true
                                radius: 10
                                clip: true
                                color: "#04080E"
                                CameraSnapshot {
                                    anchors.fill: parent
                                    entity: camRow.modelData.id
                                    available: camRow.modelData.online
                                    refreshInterval: screen.snapshotRefreshSeconds * 1000
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Rectangle {
                                        width: 7; height: 7; radius: 4
                                        color: !camRow.modelData.online ? Theme.muted : camRow.modelData.stream ? Theme.success : Theme.warning
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: camRow.modelData.name
                                        font.pixelSize: 16
                                        font.weight: camRow.isSelected ? Font.DemiBold : Font.Medium
                                        color: camRow.isSelected ? Theme.cyan : Theme.text
                                        elide: Text.ElideRight
                                    }
                                }
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: [
                                        camRow.modelData.online ? "Online" : "Offline",
                                        camRow.isHome ? "Home" : "",
                                        camRow.isSentinel ? "SENTINEL" : ""
                                    ].filter(Boolean).join(" · ")
                                    font.pixelSize: 12
                                    color: camRow.isSentinel ? Theme.cyan : camRow.isHome ? Theme.accent : Theme.muted
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: screen.focusedCamera = camRow.modelData.id
                            onDoubleClicked: if (screen.core.connected && camRow.modelData.online && camRow.modelData.stream) {
                                screen.core.cameraRequested(camRow.modelData.id, camRow.modelData.name)
                            }
                        }
                    }
                }
            }
        }
    }
}
