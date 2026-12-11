pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Live Multi-Camera Grid & SENTINEL Command
// Deduplicates physical cameras so ONLY the 1 working live feed per camera displays,
// with zero overlapping controls and stable stream playback.
Item {
    id: screen
    readonly property var core: VoiceController.core
    readonly property var rawCameras: core.cameras?.cameras || []
    property var cachedCameras: []
    property string lastCameraIdsKey: ""
    readonly property var cameras: cachedCameras

    function computeFilteredCameras() {
        const byName = {}
        function norm(c) {
            let s = String(c.name || c.id || "").toLowerCase()
            s = s.replace(/\b(live\s*view|hd\s*stream|sd\s*stream|main\s*stream|sub\s*stream|stream|camera|bedroom|bed|room)\b/g, "")
            s = s.replace(/[^a-z0-9]+/g, " ").trim()
            return s || c.id || ""
        }
        function isSecondary(c) {
            const id = String(c.id || "").toLowerCase()
            const nm = String(c.name || "").toLowerCase()
            return id.endsWith("_hd_stream") || id.endsWith("_sd_stream") || nm.indexOf("hd stream") >= 0 || nm.indexOf("sd stream") >= 0
        }
        function rank(c) {
            const rtsp = (c.health?.source === "rtsp") ? 0 : 1
            const snd = c.sound ? 0 : 1
            const sec = isSecondary(c) ? 1 : 0
            const id = String(c.id || "")
            const suffix = id.endsWith("_live_view") ? 0 : 1
            return (c.online && c.stream ? 0 : 200) + sec * 50 + rtsp * 10 + snd * 4 + suffix
        }
        for (const c of rawCameras) {
            if (!c || !c.id) continue
            const k = norm(c)
            if (!byName[k] || rank(c) < rank(byName[k])) byName[k] = c
        }
        const all = Object.values(byName)
        const primaryWorking = all.filter(c => c.online && c.stream && !isSecondary(c))
        if (primaryWorking.length > 0) return primaryWorking
        const working = all.filter(c => c.online && c.stream)
        return working.length > 0 ? working : all
    }

    function syncCamerasModel() {
        const next = computeFilteredCameras()
        const key = next.map(c => c.id + ":" + (c.online ? "1" : "0") + ":" + (c.stream ? "1" : "0")).join("|")
        if (key !== lastCameraIdsKey) {
            lastCameraIdsKey = key
            cachedCameras = next
        }
    }
    onRawCamerasChanged: syncCamerasModel()
    readonly property int onlineCount: cameras.filter(camera => camera.online).length
    property string focusedCamera: ""
    property string fixtureCameraUrl: ""

    Core.Settings {
        id: securityPrefs
        category: "Security"
        property int snapshotRefreshSeconds: 5
        property int gridColumns: 0
    }

    readonly property int gridColumns: securityPrefs.gridColumns > 0
                                     ? securityPrefs.gridColumns
                                     : (cameras.length <= 1 ? 1 : 2)

    function focusCamera(entity) {
        focusedCamera = entity
    }

    Component.onCompleted: {
        syncCamerasModel()
        if (core.refreshCameras) core.refreshCameras()
    }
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
                            : screen.cameras.length ? (screen.onlineCount + " LIVE")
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
                    text: !screen.core.connected ? "Core offline — cameras unavailable" : "No working cameras discovered"
                    font.pixelSize: 20
                    color: Theme.muted
                }
            }
        }

        // Live Multi-Camera Grid — 1 working live feed per physical camera, zero overlapping controls
        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.cameras.length > 0
            columns: screen.gridColumns
            rowSpacing: 16
            columnSpacing: 16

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
                    Layout.minimumHeight: 220
                    radius: 18
                    clip: true
                    color: "#04080F"
                    border.width: isArmed ? 2 : 1
                    border.color: isArmed ? Theme.cyan
                                : isOnline ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)
                                : Qt.rgba(1, 1, 1, 0.10)

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 0

                        // Video viewport (clean 16:9 / fill surface — zero buttons covering footage!)
                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true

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

                            Loader {
                                anchors.fill: parent
                                active: screen.visible && tile.isOnline && !tile.hasStream && screen.fixtureCameraUrl === ""
                                sourceComponent: CameraSnapshot {
                                    entity: tile.modelData.id
                                    available: true
                                    refreshInterval: securityPrefs.snapshotRefreshSeconds * 1000
                                }
                            }

                            Image {
                                anchors.fill: parent
                                visible: screen.fixtureCameraUrl !== ""
                                source: screen.fixtureCameraUrl
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                            }

                            // Tap video surface to open Fullscreen live view
                            MouseArea {
                                anchors.fill: parent
                                enabled: screen.core.connected && tile.hasStream
                                cursorShape: Qt.PointingHandCursor
                                onClicked: screen.core.cameraRequested(tile.modelData.id, tile.modelData.name)
                            }

                            // Subtle top-left LIVE camera badge only
                            Rectangle {
                                anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 12
                                height: 28; width: Math.min(parent.width - 24, tileNameRow.implicitWidth + 22); radius: 14
                                color: Qt.rgba(0.02, 0.05, 0.09, 0.84)
                                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
                                RowLayout {
                                    id: tileNameRow
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                    spacing: 6
                                    Rectangle { width: 7; height: 7; radius: 4; color: tile.isOnline ? Theme.success : Theme.warning }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: (tile.modelData.name || "Camera").toUpperCase()
                                        font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 0.9
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }

                        // Dedicated non-overlapping bottom control bar BELOW video (impossible to overlap!)
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 48
                            color: "#08101C"
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12; anchors.rightMargin: 12
                                spacing: 8

                                // Audio Mute / Unmute button
                                Rectangle {
                                    id: tileMutePill
                                    readonly property var cam: tileLiveLoader.item
                                    readonly property bool audioOn: !!cam && !cam.isMuted
                                    visible: tile.hasStream
                                    height: 32; implicitWidth: tileMuteRow.implicitWidth + 16; radius: 16
                                    color: audioOn ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24) : Qt.rgba(1, 1, 1, 0.05)
                                    border.width: 1; border.color: audioOn ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                                    RowLayout {
                                        id: tileMuteRow; anchors.centerIn: parent; spacing: 5
                                        Glyph { width: 13; height: 13; name: "audio"; ink: tileMutePill.audioOn ? Theme.cyan : Theme.muted }
                                        TerminalText {
                                            text: tileMutePill.audioOn ? "Audio" : "Muted"
                                            font.pixelSize: 11; font.weight: Font.DemiBold
                                            color: tileMutePill.audioOn ? Theme.cyan : Theme.titanium
                                        }
                                    }
                                    MouseArea {
                                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        enabled: !!tileMutePill.cam && (!tileMutePill.cam.live || tileMutePill.cam.hasAudio)
                                        onClicked: tileMutePill.cam.toggleMute()
                                    }
                                }

                                // Independent SENTINEL Arm / Disarm button
                                Rectangle {
                                    height: 32; implicitWidth: tileSentRow.implicitWidth + 16; radius: 16
                                    color: tile.isArmed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24) : Qt.rgba(1, 1, 1, 0.05)
                                    border.width: 1; border.color: tile.isArmed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                                    RowLayout {
                                        id: tileSentRow; anchors.centerIn: parent; spacing: 5
                                        Rectangle { width: 6; height: 6; radius: 3; color: tile.isArmed ? Theme.cyan : Theme.muted }
                                        TerminalText {
                                            text: tile.isArmed ? "SENTINEL" : "Arm"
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
                                }

                                Item { Layout.fillWidth: true }

                                // Pin as Home Featured Camera
                                Rectangle {
                                    height: 32; implicitWidth: pinLbl.implicitWidth + 16; radius: 16
                                    color: tile.isFeatured ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.22) : Qt.rgba(1, 1, 1, 0.05)
                                    border.width: 1; border.color: tile.isFeatured ? Theme.champagne : Qt.rgba(1, 1, 1, 0.14)
                                    TerminalText {
                                        id: pinLbl; anchors.centerIn: parent
                                        text: tile.isFeatured ? "Home Cam" : "Pin Home"
                                        font.pixelSize: 11; font.weight: Font.DemiBold
                                        color: tile.isFeatured ? Theme.champagne : Theme.titanium
                                    }
                                    MouseArea {
                                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        onClicked: screen.core.homeCamera = tile.modelData.id
                                    }
                                }

                                // Fullscreen button
                                Rectangle {
                                    visible: tile.hasStream
                                    height: 32; implicitWidth: 82; radius: 16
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
    }
}
