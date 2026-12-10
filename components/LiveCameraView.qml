pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

ColumnLayout {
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
    RowLayout {
        visible: !view.hideHeader
        Layout.fillWidth: true
        Layout.margins: view.preview ? 0 : Theme.padding
        TerminalText { text: view.cameraName; Layout.fillWidth: true; elide: Text.ElideRight }
        StatusTag {
            visible: !view.preview || !view.live
            text: view.live ? (player.hasAudio ? "LIVE · AUDIO" : "LIVE") : "CAMERA"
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
                    y: 3
                    width: 14
                    height: 14
                    radius: 7
                    color: monitorToggle.checked ? Theme.accent : Theme.muted
                }
            }
            onToggled: {
                if (checked) {
                    view.core.monitoredCamera = view.entity
                    view.core.cameraMonitoring = true
                } else {
                    view.core.cameraMonitoring = false
                }
            }
        }
        TerminalSelect {
            visible: !view.preview && !view.automaticMonitor && view.choices.length > 1
            model: view.choices.map(camera => camera.name)
            currentIndex: view.choices.findIndex(camera => camera.id === view.entity)
            Accessible.name: "Switch live camera"
            onActivated: index => {
                view.entity = view.choices[index].id
                view.cameraName = view.choices[index].name
                view.start()
            }
        }
        TerminalButton { visible: !view.preview; text: "Close"; onClicked: view.closed() }
    }
    VideoOutput { id: picture; Layout.fillWidth: true; Layout.fillHeight: true }
    RowLayout {
        Layout.fillWidth: true
        Layout.margins: Theme.padding
        visible: !!view.message
        TerminalText { Layout.fillWidth: true; text: view.message; wrapMode: Text.Wrap }
        TerminalButton { text: "Retry"; enabled: view.core.connected; onClicked: view.start() }
    }
}
