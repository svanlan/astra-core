pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Live Multi-Camera Grid & SENTINEL Command
// Every camera tile renders a live view in a responsive grid with zero overlapping controls.
Item {
    id: screen
    readonly property var core: VoiceController.core
    readonly property var cameras: core.cameras?.cameras || []
    readonly property int onlineCount: cameras.filter(camera => camera.online).length
    property string focusedCamera: ""
    // Optional test-only fixture preview URL (never populated in live production)
    property string fixtureCameraUrl: ""

    Core.Settings {
        id: securityPrefs
        category: "Security"
        property int snapshotRefreshSeconds: 5
        property int gridColumns: 0
    }

    readonly property int gridColumns: securityPrefs.gridColumns > 0
                                     ? securityPrefs.gridColumns
                                     : (cameras.length <= 1 ? 1 : cameras.length <= 4 ? 2 : 3)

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
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        anchors.topMargin: 16
        anchors.bottomMargin: 14
        spacing: 14

        // Top minimalist header strip
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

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
                            : screen.cameras.length ? (screen.onlineCount + " / " + screen.cameras.length + " LIVE")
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
                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.16)
                border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.5)
                RowLayout {
                    id: sentinelRow
                    anchors.centerIn: parent
                    spacing: 6
                    Rectangle { width: 7; height: 7; radius: 4; color: Theme.cyan }
                    TerminalText {
                        text: "SENTINEL ARMED"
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

        // Live Multi-Camera Grid — every camera displays a current live view
        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.cameras.length > 0
            columns: screen.gridColumns
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: screen.cameras
                delegate: Rectangle {
                    id: tile
                    required property var modelData
                    required property int index
                    readonly property bool isOnline: !!modelData.online
                    readonly property bool hasStream: isOnline && !!modelData.stream
                    readonly property bool isArmed: screen.core.cameraMonitoring && screen.core.monitoredCamera === modelData.id
                    readonly property bool isFeatured: screen.core.homeCamera === modelData.id

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 200
                    radius: 18
                    clip: true
                    color: "#05090F"
                    border.width: isArmed ? 2 : 1
                    border.color: isArmed ? Theme.cyan
                                : isOnline ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
                                : Qt.rgba(1, 1, 1, 0.10)

                    // Live HLS video view for every online streaming camera
                    Loader {
                        id: tileLiveLoader
                        anchors.fill: parent
                        active: screen.visible && tile.hasStream && screen.fixtureCameraUrl === ""
                        sourceComponent: LiveCameraView {
                            initialEntity: tile.modelData.id
                            initialName: tile.modelData.name || "Camera"
                            preview: true
                            hideHeader: true
                            previewMuted: true
                        }
                    }

                    // Rapid snapshot fallback if camera has no HLS stream
                    Loader {
                        anchors.fill: parent
                        active: screen.visible && tile.isOnline && !tile.hasStream && screen.fixtureCameraUrl === ""
                        sourceComponent: CameraSnapshot {
                            entity: tile.modelData.id
                            available: true
                            refreshInterval: securityPrefs.snapshotRefreshSeconds * 1000
                        }
                    }

                    // Isolated test fixture preview only
                    Image {
                        anchors.fill: parent
                        visible: screen.fixtureCameraUrl !== ""
                        source: screen.fixtureCameraUrl
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }

                    // Offline placeholder
                    ColumnLayout {
                        anchors.centerIn: parent
                        visible: !tile.isOnline && screen.fixtureCameraUrl === ""
                        spacing: 6
                        Glyph { Layout.alignment: Qt.AlignHCenter; width: 32; height: 32; name: "camera"; ink: Theme.muted }
                        TerminalText { Layout.alignment: Qt.AlignHCenter; text: "Camera offline"; color: Theme.muted; font.pixelSize: 14 }
                    }

                    // Tap video surface to open Fullscreen live view
                    MouseArea {
                        anchors.fill: parent
                        enabled: screen.core.connected && tile.hasStream
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.core.cameraRequested(tile.modelData.id, tile.modelData.name)
                    }

                    // Bottom gradient scrim so controls stay crisp & legible over live footage
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                        height: 68
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "transparent" }
                            GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.90) }
                        }
                    }

                    // Top bar: Camera name + LIVE dot (left), SENTINEL Arm/Disarm pill (right)
                    RowLayout {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        anchors.margins: 10; spacing: 8

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.maximumWidth: tileNameRow.implicitWidth + 22
                            Layout.minimumWidth: 96
                            height: 28; radius: 14
                            color: Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
                            RowLayout {
                                id: tileNameRow
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                spacing: 6
                                Rectangle { width: 7; height: 7; radius: 4; color: tile.isOnline ? Theme.success : Theme.warning }
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: (tile.modelData.name || "Camera").toUpperCase()
                                    font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 0.8
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }

                        // Independent SENTINEL Arm / Disarm toggle
                        Rectangle {
                            height: 28; implicitWidth: tileSentRow.implicitWidth + 18; radius: 14
                            color: tile.isArmed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28) : Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1; border.color: tile.isArmed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.18)
                            RowLayout {
                                id: tileSentRow; anchors.centerIn: parent; spacing: 5
                                Rectangle { width: 6; height: 6; radius: 3; color: tile.isArmed ? Theme.cyan : Theme.muted }
                                TerminalText {
                                    text: tile.isArmed ? "SENTINEL ON" : "SENTINEL"
                                    font.pixelSize: 11; font.weight: Font.DemiBold
                                    color: tile.isArmed ? Theme.cyan : Theme.titanium
                                }
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (tile.isArmed) {
                                        screen.core.cameraMonitoring = false
                                    } else {
                                        screen.core.monitoredCamera = tile.modelData.id
                                        screen.core.cameraMonitoring = true
                                    }
                                }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: (tile.isArmed ? "Disarm SENTINEL on " : "Arm SENTINEL on ") + (tile.modelData.name || "camera")
                        }
                    }

                    // Bottom bar: Audio Mute toggle, Home Pin toggle, Fullscreen button (zero collisions!)
                    RowLayout {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                        anchors.margins: 10; spacing: 8

                        Rectangle {
                            id: tileMutePill
                            readonly property var cam: tileLiveLoader.item
                            visible: !!cam && cam.live
                            height: 30; implicitWidth: tileMuteLbl.implicitWidth + 18; radius: 15
                            color: (cam && !cam.isMuted) ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24) : Qt.rgba(0.02, 0.05, 0.09, 0.82)
                            border.width: 1; border.color: (cam && !cam.isMuted) ? Theme.cyan : Qt.rgba(1, 1, 1, 0.18)
                            TerminalText {
                                id: tileMuteLbl; anchors.centerIn: parent
                                text: !(tileMutePill.cam && tileMutePill.cam.hasAudio) ? "NO AUDIO"
                                    : tileMutePill.cam.isMuted ? "MUTED" : "AUDIO ON"
                                font.pixelSize: 11; font.weight: Font.DemiBold
                                color: (tileMutePill.cam && !tileMutePill.cam.isMuted) ? Theme.cyan : Theme.titanium
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                enabled: !!(tileMutePill.cam && tileMutePill.cam.hasAudio)
                                onClicked: tileMutePill.cam.toggleMute()
                            }
                        }

                        Item { Layout.fillWidth: true }

                        Rectangle {
                            height: 30; implicitWidth: pinLbl.implicitWidth + 18; radius: 15
                            color: tile.isFeatured ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.24) : Qt.rgba(0.02, 0.05, 0.09, 0.82)
                            border.width: 1; border.color: tile.isFeatured ? Theme.champagne : Qt.rgba(1, 1, 1, 0.18)
                            TerminalText {
                                id: pinLbl; anchors.centerIn: parent
                                text: tile.isFeatured ? "HOME CAM" : "PIN HOME"
                                font.pixelSize: 11; font.weight: Font.DemiBold
                                color: tile.isFeatured ? Theme.champagne : Theme.titanium
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: screen.core.homeCamera = tile.modelData.id
                            }
                        }

                        Rectangle {
                            visible: tile.hasStream
                            height: 30; implicitWidth: 84; radius: 15
                            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22)
                            border.width: 1; border.color: Theme.cyan
                            TerminalText { anchors.centerIn: parent; text: "Fullscreen"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.cyan }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: screen.core.cameraRequested(tile.modelData.id, tile.modelData.name)
                            }
                        }
                    }
                }
            }
        }
    }
}
