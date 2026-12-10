pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

// PROJECT HORIZON — Live Security Camera & Full-Screen SENTINEL Theater
// Preserves all existing preview/embedded & SENTINEL functionality; renders full-screen
// security video & SENTINEL takeovers with edge-to-edge footage and translucent HORIZON HUD.
Item {
    id: view
    required property string initialEntity
    required property string initialName
    signal closed
    property bool preview: false
    property bool hideHeader: false
    property bool automaticMonitor: false
    readonly property bool hasAudio: player.hasAudio
    readonly property bool isMuted: cameraAudio.muted
    readonly property bool liveAudio: live && player.hasAudio && !cameraAudio.muted
    readonly property bool soundMonitorActive: view.core.cameraMonitoring && view.core.monitoredCamera === view.entity
    function toggleMute() {
        view.previewMuted = !cameraAudio.muted
        cameraAudio.muted = view.previewMuted
    }
    function toggleMonitor() {
        if (!view.entity) return
        if (view.soundMonitorActive) {
            view.core.cameraMonitoring = false
        } else {
            view.core.monitoredCamera = view.entity
            view.core.cameraMonitoring = true
        }
    }
    property bool ready: false
    property int retryCount: 0
    property double pendingRequest: 0
    property bool previewMuted: true
    property date now: new Date()
    Timer {
        interval: 1000
        repeat: true
        running: view.visible && !view.preview
        onTriggered: view.now = new Date()
    }
    function interrupted(error) {
        message = error
        if (visible && core.connected && !retryDelay.running) {
            retryCount++
            retryDelay.interval = Math.min(2000, 250 * Math.pow(2, Math.min(3, retryCount - 1)))
            retryDelay.start()
        }
    }
    Timer {
        id: retryDelay
        onTriggered: if (view.visible && view.core.connected) view.start(true)
    }
    Timer {
        id: stallWatchdog
        interval: 10000
        running: view.visible && view.core.connected && player.source.toString() !== ""
            && player.playbackState !== MediaPlayer.PlayingState
        onTriggered: view.interrupted("Live feed stalled. Reconnecting…")
    }
    readonly property bool live: player.playbackState === MediaPlayer.PlayingState && !message

    function audioControlContains(item, position) {
        return (audioToggle.visible && audioToggle.contains(audioToggle.mapFromItem(item, position)))
            || (monitorToggle.visible && monitorToggle.contains(monitorToggle.mapFromItem(item, position)))
    }
    function stop() {
        pendingRequest = 0
        retryDelay.stop()
        stallWatchdog.stop()
        cameraAudio.muted = preview
        player.stop()
        player.source = ""
    }
    property string entity: initialEntity
    property string cameraName: initialName
    onInitialEntityChanged: {
        if (initialEntity !== entity) {
            entity = initialEntity
            cameraName = initialName
            if (ready && visible) start()
            else if (!initialEntity) stop()
        }
    }
    onInitialNameChanged: cameraName = initialName
    property string message: ""
    readonly property var core: VoiceController.core
    readonly property var choices: (core.cameras?.cameras || []).filter(camera => camera.online && camera.stream)

    function start(retrying) {
        stop()
        if (retrying !== true) {
            retryCount = 0
            previewMuted = true
        }
        cameraAudio.muted = preview && previewMuted
        if (!visible || !entity) return
        message = retrying === true ? "Reconnecting live stream…" : "Starting live stream…"
        pendingRequest = core.prepareCamera(entity)
        if (!pendingRequest) interrupted("Camera stream unavailable. Reconnecting…")
    }
    Component.onCompleted: { ready = true; start() }
    onVisibleChanged: if (ready) { if (visible) start(); else stop() }
    Connections {
        target: view.core
        function onConnectionChanged() {
            if (!view.visible) return
            if (view.core.connected && !view.live) view.start(true)
            else if (!view.core.connected) {
                view.stop()
                view.message = "ASTRA Core offline. The camera will reconnect when Core returns."
            }
        }
        function onCameraReady(requestId, entity, url) {
            if (!view.visible || requestId !== view.pendingRequest || entity !== view.entity) return
            view.pendingRequest = 0
            if (!url.toString()) { view.interrupted("Camera stream unavailable. Reconnecting…"); return }
            player.source = url
            player.play()
        }
    }
    MediaPlayer {
        id: player
        videoOutput: picture
        audioOutput: AudioOutput { id: cameraAudio }
        onErrorOccurred: if (source.toString()) view.interrupted("Live feed interrupted. Reconnecting…")
        onPlaybackStateChanged: {
            if (playbackState === MediaPlayer.PlayingState) {
                view.retryCount = 0
                retryDelay.stop()
                view.message = ""
            }
        }
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.EndOfMedia) view.interrupted("Live feed ended. Reconnecting…")
        }
    }

    // Deep obsidian stage background behind full-bleed video
    Rectangle {
        anchors.fill: parent
        color: "#03060C"
    }

    // Full-bleed edge-to-edge video surface
    VideoOutput {
        id: picture
        anchors.fill: parent
    }

    // =========================================================================
    // EMBEDDED PREVIEW HEADER (only used if preview === true && !hideHeader)
    // =========================================================================
    RowLayout {
        visible: view.preview && !view.hideHeader
        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 8
        TerminalText { text: view.cameraName; Layout.fillWidth: true; elide: Text.ElideRight }
        StatusTag {
            visible: !view.live
            text: "CAMERA"
        }
        Button {
            id: audioToggle
            visible: view.preview && view.live
            enabled: player.hasAudio
            text: !enabled ? "LIVE · NO AUDIO" : cameraAudio.muted ? "LIVE · MUTED" : "LIVE · AUDIO ON"
            Accessible.name: !enabled ? "Camera audio unavailable" : cameraAudio.muted ? "Unmute camera" : "Mute camera"
            padding: 4
            background: Rectangle {
                radius: 4
                color: audioToggle.down ? Theme.accentFill : "transparent"
                border.color: audioToggle.visualFocus ? Theme.cyan : Theme.controlBorder
            }
            contentItem: StatusTag {
                text: audioToggle.text
                indicator: audioToggle.enabled ? Theme.phosphor : Theme.muted
            }
            onClicked: { view.previewMuted = !cameraAudio.muted; cameraAudio.muted = view.previewMuted }
        }
        Switch {
            id: monitorToggle
            visible: view.preview && view.entity !== ""
            checked: view.soundMonitorActive
            padding: 0
            implicitWidth: 36
            implicitHeight: 20
            Accessible.name: checked ? "Turn off sound monitoring" : "Turn on sound monitoring"
            indicator: Rectangle {
                implicitWidth: 36
                implicitHeight: 20
                radius: 10
                color: monitorToggle.checked ? Theme.accentFill : Theme.rail
                border.width: monitorToggle.visualFocus ? 2 : 1
                border.color: monitorToggle.visualFocus ? Theme.cyan : monitorToggle.checked ? Theme.accent : Theme.controlBorder
                Rectangle {
                    x: monitorToggle.checked ? parent.width - width - 3 : 3
                    y: 3; width: 14; height: 14; radius: 7
                    color: monitorToggle.checked ? Theme.accent : Theme.muted
                }
            }
            onToggled: view.toggleMonitor()
        }
    }

    // =========================================================================
    // FULL-SCREEN HORIZON SECURITY & SENTINEL HUD (!view.preview)
    // =========================================================================
    Item {
        visible: !view.preview
        anchors.fill: parent

        // Subtle SENTINEL perimeter glow border when SENTINEL takes over
        Rectangle {
            visible: view.automaticMonitor
            anchors.fill: parent
            color: "transparent"
            border.width: 3
            border.color: Qt.rgba(Theme.critical.r, Theme.critical.g, Theme.critical.b, 0.65)
        }

        // Refined HUD corner reticles (crimson for SENTINEL takeover, glacier cyan for manual fullscreen)
        readonly property color reticleColor: view.automaticMonitor
                                            ? Qt.rgba(Theme.critical.r, Theme.critical.g, Theme.critical.b, 0.78)
                                            : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 18; width: 22; height: 2; color: parent.reticleColor }
        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 18; width: 2; height: 22; color: parent.reticleColor }
        Rectangle { anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 18; width: 22; height: 2; color: parent.reticleColor }
        Rectangle { anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 18; width: 2; height: 22; color: parent.reticleColor }
        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.margins: 18; width: 22; height: 2; color: parent.reticleColor }
        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.margins: 18; width: 2; height: 22; color: parent.reticleColor }
        Rectangle { anchors.bottom: parent.bottom; anchors.right: parent.right; anchors.margins: 18; width: 22; height: 2; color: parent.reticleColor }
        Rectangle { anchors.bottom: parent.bottom; anchors.right: parent.right; anchors.margins: 18; width: 2; height: 22; color: parent.reticleColor }

        // Top translucent atmospheric gradient scrim
        Rectangle {
            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
            height: 102
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.88) }
                GradientStop { position: 0.65; color: Qt.rgba(0.02, 0.04, 0.08, 0.45) }
                GradientStop { position: 1.0; color: "transparent" }
            }
        }

        // Top HORIZON Floating HUD Bar
        RowLayout {
            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
            anchors.leftMargin: 28; anchors.rightMargin: 28; anchors.topMargin: 22
            spacing: 12

            // SENTINEL Alert or LIVE Status Pill
            Rectangle {
                height: 36; implicitWidth: fsBadgeRow.implicitWidth + 24; radius: 18
                color: view.automaticMonitor
                       ? Qt.rgba(Theme.critical.r, Theme.critical.g, Theme.critical.b, 0.28)
                       : Qt.rgba(0.02, 0.05, 0.10, 0.82)
                border.width: 1.5
                border.color: view.automaticMonitor ? Theme.critical
                            : view.live ? Theme.success : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    id: fsBadgeRow; anchors.centerIn: parent; spacing: 8
                    Rectangle {
                        width: 9; height: 9; radius: 5
                        color: view.automaticMonitor ? Theme.critical : view.live ? Theme.success : Theme.warning
                        SequentialAnimation on opacity {
                            running: Theme.motion && view.visible && !view.preview
                            loops: Animation.Infinite
                            NumberAnimation { from: 1.0; to: 0.35; duration: view.automaticMonitor ? 550 : 1200; easing.type: Easing.InOutSine }
                            NumberAnimation { from: 0.35; to: 1.0; duration: view.automaticMonitor ? 550 : 1200; easing.type: Easing.InOutSine }
                        }
                    }
                    TerminalText {
                        text: view.automaticMonitor
                              ? "SENTINEL ALERT"
                              : view.live ? (player.hasAudio ? "LIVE · AUDIO" : "LIVE") : "CONNECTING"
                        font.family: Theme.display
                        font.pixelSize: 13; font.weight: Font.Bold; font.letterSpacing: 1.6
                        color: view.automaticMonitor ? "#FF8A95" : view.live ? Theme.success : Theme.champagne
                    }
                }
            }

            // Camera Name + Live Time
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 0
                TerminalText {
                    Layout.fillWidth: true
                    text: view.cameraName.toUpperCase()
                    font.family: Theme.display
                    font.pixelSize: 22; font.weight: Font.DemiBold; font.letterSpacing: 2.0
                    elide: Text.ElideRight
                }
                TerminalText {
                    text: ClockPreferences.formatTime(view.now, true, true) + (view.automaticMonitor ? "  ·  SOUND ACTIVITY DETECTED" : "  ·  SECURITY FEED")
                    font.family: Theme.mono
                    font.pixelSize: 11; font.letterSpacing: 1.0
                    color: view.automaticMonitor ? Theme.champagne : Theme.titanium
                }
            }

            // Fullscreen Audio Mute / Unmute Pill (manual fullscreen)
            Rectangle {
                visible: !view.automaticMonitor && view.live
                height: 38; implicitWidth: fsMuteRow.implicitWidth + 22; radius: 19
                color: !cameraAudio.muted
                       ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24)
                       : Qt.rgba(0.02, 0.05, 0.10, 0.82)
                border.width: 1
                border.color: !cameraAudio.muted ? Theme.cyan : Qt.rgba(1, 1, 1, 0.22)
                RowLayout {
                    id: fsMuteRow; anchors.centerIn: parent; spacing: 6
                    Glyph { width: 15; height: 15; name: "audio"; ink: !cameraAudio.muted ? Theme.cyan : Theme.muted }
                    TerminalText {
                        text: !player.hasAudio ? "NO AUDIO" : cameraAudio.muted ? "MUTED" : "AUDIO ON"
                        font.pixelSize: 12; font.weight: Font.DemiBold
                        color: !cameraAudio.muted ? Theme.cyan : Theme.titanium
                    }
                }
                MouseArea {
                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                    enabled: player.hasAudio
                    onClicked: cameraAudio.muted = !cameraAudio.muted
                }
                Accessible.role: Accessible.Button
                Accessible.name: cameraAudio.muted ? "Unmute camera" : "Mute camera"
            }

            // Camera Switcher (manual fullscreen with multiple cameras)
            TerminalSelect {
                visible: !view.automaticMonitor && view.choices.length > 1
                Layout.preferredWidth: 190
                model: view.choices.map(camera => camera.name)
                currentIndex: view.choices.findIndex(camera => camera.id === view.entity)
                Accessible.name: "Switch live camera"
                onActivated: index => {
                    view.entity = view.choices[index].id
                    view.cameraName = view.choices[index].name
                    view.start()
                }
            }

            // Close Button (manual fullscreen)
            Rectangle {
                visible: !view.automaticMonitor
                height: 38; implicitWidth: 96; radius: 19
                color: fsCloseTap.pressed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28) : Qt.rgba(0.02, 0.05, 0.10, 0.84)
                border.width: 1.5; border.color: Qt.rgba(1, 1, 1, 0.26)
                TerminalText { anchors.centerIn: parent; text: "Close"; font.family: Theme.display; font.pixelSize: 14; font.weight: Font.DemiBold }
                MouseArea { id: fsCloseTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: view.closed() }
                Accessible.role: Accessible.Button; Accessible.name: "Close fullscreen camera"
            }

            // SENTINEL Takeover Dismiss Hint Pill
            Rectangle {
                visible: view.automaticMonitor
                height: 36; implicitWidth: dismissHint.implicitWidth + 24; radius: 18
                color: Qt.rgba(0.02, 0.05, 0.10, 0.80)
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.22)
                TerminalText {
                    id: dismissHint; anchors.centerIn: parent
                    text: "Tap screen to dismiss"
                    font.pixelSize: 12; font.weight: Font.Medium; color: Theme.titanium
                }
            }
        }
    }

    // Floating translucent status / reconnect toast (bottom center — both preview & fullscreen)
    Rectangle {
        visible: !!view.message
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: view.preview ? 10 : 28
        height: 44
        implicitWidth: Math.min(parent.width - 32, msgRow.implicitWidth + 28)
        radius: 22
        color: Qt.rgba(0.03, 0.06, 0.12, 0.88)
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.40)

        RowLayout {
            id: msgRow
            anchors.centerIn: parent
            spacing: 12
            TerminalText {
                text: view.message
                font.pixelSize: view.preview ? 12 : 14
                color: Theme.text
                elide: Text.ElideRight
            }
            TerminalButton {
                text: "Retry"
                implicitHeight: 30
                subtle: true
                enabled: view.core.connected
                onClicked: view.start()
            }
        }
    }
}
