pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtCore as Core
import QtQuick.Controls.Basic
import Astra

ApplicationWindow {
    id: window

    readonly property string audioEndpointRoom: Qt.platform.os === "android"
        ? (DashboardRegistry.settings(VoiceController.core.terminalId).room || "") : ""
    readonly property int roomMicState: VoiceController.handsFree.enabled && VoiceController.handsFree.active
        && !automaticCamera && !VoiceController.relay.active && Qt.application.state === Qt.ApplicationActive
        ? (VoiceController.handsFree.echoCancellation ? 2 : 1) : 0
    function advertiseAudio() {
        VoiceController.core.setAudioEndpointRoom(audioEndpointRoom, roomMicState > 0, roomMicState === 2)
    }
    onAudioEndpointRoomChanged: advertiseAudio()
    onRoomMicStateChanged: advertiseAudio()

    width: 1280
    height: 800
    minimumWidth: Qt.platform.os === "android" ? 0 : 540
    minimumHeight: Qt.platform.os === "android" ? 0 : 390
    visibility: Qt.platform.os === "android" ? Window.FullScreen : Window.Windowed
    title: "ASTRA"
    color: Theme.background
    font.family: Theme.sans
    font.pixelSize: Theme.body
    palette.window: Theme.panel
    palette.windowText: Theme.text
    palette.text: Theme.text
    palette.base: Theme.rail
    palette.button: Theme.surface
    palette.buttonText: Theme.text
    palette.highlight: Theme.cyan
    palette.highlightedText: Theme.background

    Core.Settings {
        id: display
        category: "Display"
        property bool adaptive: true
        property int normalBrightness: 65
        property bool awake: true
        property int minutes: 30
        property int clockBrightness: 5
        property bool extraDim: false
        property bool retention: true
        property bool lowBattery: true
        property bool showBattery: true
        property int lowBatteryThreshold: 15
        property bool nightSchedule: false
        property int nightStartHour: 22
        property int nightEndHour: 7
        property bool clockShowDate: true
    }
    Core.Settings {
        id: generalPrefs
        category: "General"
        property string startupSection: "command"
        property bool clock24h: false
        property bool kioskLock: false
    }
    Core.Settings {
        id: mediaPrefs
        category: "Media"
        property string quality: "original"
        property bool autoNext: true
        property string subtitles: "off"
        property bool showDock: true
        property bool pauseOnAlert: true
    }
    Core.Settings {
        id: securityPrefs
        category: "Security"
        property int snapshotRefreshSeconds: 15
        property bool startMuted: false
        property int gridColumns: 0
        property bool wakeClockOnSound: true
        property bool autoOpenOnSound: true
    }
    property bool clockMode: false
    property bool displaySettingsFocus: false
    property bool parentSettingsOverride: false
    readonly property bool kidsActive: VoiceController.core.kidsMode === true && !parentSettingsOverride
    readonly property bool voiceActive: VoiceController.recording || VoiceController.busy
    readonly property bool displayBlocked: voiceActive || automaticCamera || previewKind !== "" || mediaExpanded
        || VoiceController.media.playing || !!cinemaLoader.item?.playbackOpen
        || compactAi.visible || globalSearch.visible || commandEditor.visible
    readonly property bool batteryLow: display.lowBattery && !tabletStatus.charging
        && tabletStatus.batteryPercent >= 0 && tabletStatus.batteryPercent <= display.lowBatteryThreshold
    readonly property bool batteryCritical: !tabletStatus.charging
        && tabletStatus.batteryPercent >= 0 && tabletStatus.batteryPercent <= 5
    readonly property int currentHour: new Date().getHours()
    readonly property bool inNightHours: display.nightSchedule && (display.nightStartHour > display.nightEndHour
        ? (currentHour >= display.nightStartHour || currentHour < display.nightEndHour)
        : (currentHour >= display.nightStartHour && currentHour < display.nightEndHour))
    readonly property real brightnessCap: tabletStatus.thermalStatus >= 3 ? 0.18 : batteryLow ? 0.25 : inNightHours ? 0.35 : 1
    readonly property real displayBrightness: clockMode ? Math.min(display.clockBrightness / 100, brightnessCap)
        : display.adaptive && brightnessCap === 1 ? -1 : Math.min(display.normalBrightness / 100, brightnessCap)
    readonly property bool displayAwake: (clockMode || display.awake) && tabletStatus.thermalStatus < 4 && !batteryCritical
    function updateDisplay() { tabletStatus.configureDisplay(displayBrightness, displayAwake) }
    function enterClock() { if (!displayBlocked && Qt.application.state === Qt.ApplicationActive) clockMode = true }
    function leaveClock() { clockMode = false; if (clockIdle.running) clockIdle.restart() }
    onDisplayBrightnessChanged: updateDisplay()
    onDisplayAwakeChanged: updateDisplay()
    onVoiceActiveChanged: if (voiceActive) leaveClock()
    Component.onCompleted: {
        updateDisplay()
        if (generalPrefs.startupSection && generalPrefs.startupSection !== "command")
            window.route(generalPrefs.startupSection)
    }
    Connections {
        target: tabletStatus
        function onUserActivity() { if (clockIdle.running) clockIdle.restart() }
    }
    Timer {
        id: clockIdle
        interval: Math.max(1, display.minutes) * 60000
        running: display.minutes > 0 && !window.displayBlocked && !window.clockMode
            && Qt.application.state === Qt.ApplicationActive
        onTriggered: window.enterClock()
    }

    NavigationState { id: navigation; adultEnabled: VoiceController.core.adultBrowserEnabled === true }
    readonly property var sections: navigation.sections
    readonly property list<Component> pages: [
        commandPage, voicePage, mediaPage, audioPage, cinemaPage, downloadsPage, lightingPage, camerasPage, devicesPage, settingsPage, adultPage, agendaPage, clockPage
    ]
    property alias sectionIndex: navigation.currentIndex
    readonly property string sectionKey: sections[sectionIndex].key
    
    property string assistantCategory: "All sources"
    property bool voiceSettings: false
    property bool previewWasFullscreen: false
    property string previewKind: ""
    property bool mediaExpanded: false
    property var observation: ({})
    property var observationFocus: null
    property string liveCameraEntity: ""
    readonly property var currentPage: sectionKey === "cinema" ? cinemaLoader.item : pageLoader.item
    property string liveCameraName: ""
    property bool automaticCamera: false
    onAutomaticCameraChanged: {
        VoiceController.relay.presence(automaticCamera, VoiceController.busy || VoiceController.recording || VoiceController.relay.active, window.sectionKey)
        VoiceController.core.syncClockAlerts(automaticCamera || VoiceController.relay.active, ClockPreferences.alertsEnabled)
        timerAlert.reconcile()
    }
    Binding { target: VoiceController; property: "monitoringPriority"; value: window.automaticCamera }
    property var sentinelSnapshot: null
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (window.automaticCamera && Qt.application.state !== Qt.ApplicationActive)
                window.closePreview()
        }
    }
    function openChannels(command) {
        if (window.kidsActive) return
        if (window.sectionKey !== "cinema") window.route("cinema")
        Qt.callLater(() => {
            if (!window.kidsActive && window.sectionKey === "cinema")
                cinemaLoader.item?.channelCommand(command)
        })
    }
    function openCinemaRecommendation(item, play, id) {
        if (!item?.id) return
        compactAi.close()
        if (window.sectionKey !== "cinema") window.route("cinema")
        Qt.callLater(() => {
            const cinema = cinemaLoader.item
            if (!cinema || window.sectionKey !== "cinema") {
                if (id) VoiceController.completeCinemaAction(id, "failed")
                return
            }
            if (play) cinema.playRecommendation(item, id || "")
            else {
                cinema.open(item, false)
                if (id) VoiceController.completeCinemaAction(id, "opened")
            }
        })
    }
    Connections {
        target: VoiceController
        function onChannelsRequested(command) { window.openChannels(command) }
        function onCinemaRequested(item, play, id) { window.openCinemaRecommendation(item, play, id) }
        function onDisplayCommand(action, value) {
            if (action === "clock") window.enterClock()
            else if (action === "normal") window.leaveClock()
            else {
                display.adaptive = false
                display.normalBrightness = Math.max(1, Math.min(100, action === "set" ? value : display.normalBrightness + value))
            }
        }
        function onStatusChanged() {
            cinemaLoader.item?.setVoiceActive(VoiceController.recording || VoiceController.busy)
        }
    }
    Connections {
        target: VoiceController.core
        ignoreUnknownSignals: true
        function onCinemaResumeRequested(item) {
            window.route("cinema")
            Qt.callLater(() => { if (window.sectionKey === "cinema") window.currentPage?.resumeItem(item) })
        }
        function onCameraSoundDetected(entity) {
            if (securityPrefs.wakeClockOnSound) window.leaveClock()
            if (window.automaticCamera && window.liveCameraEntity === entity) {
                automaticCameraTimeout.restart()
                return
            }
            if (!securityPrefs.autoOpenOnSound || window.automaticCamera) return
            const camera = (VoiceController.core.cameras?.cameras || []).find(row => row.id === entity)
            try {
                if (!window.sentinelSnapshot) {
                    let cinemaSnap = null
                    if (cinemaLoader.item?.playbackOpen)
                        cinemaSnap = cinemaLoader.item.suspendForSentinel()
                    const mediaSnap = VoiceController.media.captureSentinelState()
                    if (mediaPrefs.pauseOnAlert)
                        VoiceController.media.suspendForSentinel()
                    window.sentinelSnapshot = {
                        sectionKey: window.sectionKey,
                        mediaExpanded: window.mediaExpanded,
                        cinema: cinemaSnap,
                        media: mediaSnap
                    }
                }
            } catch (err) {
                // Entertainment capture must never delay or block SENTINEL monitoring activation.
            }
            compactAi.close()
            globalSearch.close()
            commandEditor.close()
            window.mediaExpanded = false
            if (window.previewKind !== "") window.closePreview()
            window.automaticCamera = true
            window.liveCameraEntity = entity
            window.liveCameraName = camera?.name || "Sound monitoring"
            window.openPreview("camera")
            automaticCameraTimeout.restart()
        }
        function onCameraMonitoringChanged() {
            if (window.automaticCamera && (!VoiceController.core.cameraMonitoring ||
                    window.liveCameraEntity !== VoiceController.core.monitoredCamera))
                window.closePreview()
        }
        function onCameraRequested(entity, name) {
            window.leaveClock()
            if (cinemaLoader.item?.playbackOpen) cinemaLoader.item.closePlayback()
            window.liveCameraEntity = entity
            window.liveCameraName = name
            window.openPreview("camera")
        }
        function onRemoteSettingsReceived(settings, revision) {
            const applied = window.applyRemoteSettingsMap(settings)
            VoiceController.core.reportTerminalState(window.collectTerminalState(), revision)
            return applied
        }
        function onRemoteCommandReceived(id, command, args) {
            window.executeRemoteCommand(id, command, args || {})
        }
        function onConversationReady(turn) {
            const spoken = String(turn?.transcript || turn?.prompt || "")
            if (spoken && (/kids\s*mode|standard\s*mode|^play\s+/i.test(spoken))) {
                VoiceController.core.checkJuniorVoiceCommand(spoken)
            }
            if (turn?.tool?.name === "cortex" && !window.automaticCamera) {
                window.cortexId = String(turn.tool.plan_id)
                VoiceController.core.cortexRequest("state", window.cortexId)
                cortexPanel.open()
            }
            if (turn && turn.visual_response && !window.automaticCamera) {
                window.leaveClock()
                visualOverlay.show(turn.visual_response)
            }
        }
        function onJuniorChanged() {
            if (!VoiceController.core.kidsMode) window.parentSettingsOverride = false
        }
        function onJuniorVoiceHandled(message) {
            if (kidsModeShell.visible) kidsModeShell.voiceBanner = message
            if (message && VoiceController.speakResponse) VoiceController.speakResponse(message)
        }
        function onJuniorStoryPlayRequested(story) {
            if (VoiceController.core.kidsMode) {
                window.parentSettingsOverride = false
                kidsModeShell.openStoryInBedtime(story)
            }
        }
    }

    function collectTerminalState() {
        const diag = VoiceController.core.deviceDiagnostics()
        diag.section = window.sectionKey
        diag.clock_mode = window.clockMode
        diag.display = {
            adaptive: display.adaptive,
            normalBrightness: display.normalBrightness,
            awake: display.awake,
            minutes: display.minutes,
            clockBrightness: display.clockBrightness,
            extraDim: display.extraDim,
            nightSchedule: display.nightSchedule,
            clockShowDate: display.clockShowDate,
            showBattery: display.showBattery
        }
        diag.general = {
            startupSection: generalPrefs.startupSection,
            clock24h: generalPrefs.clock24h,
            kioskLock: generalPrefs.kioskLock
        }
        diag.clock = { clock24h: ClockPreferences.clock24h, alertsEnabled: ClockPreferences.alertsEnabled, snoozeMinutes: ClockPreferences.snoozeMinutes, background: VoiceController.core.clockBackgroundStatus() }
        diag.echo = {
            conversationTimeout: VoiceController.conversationTimeout,
            handsFreeEnabled: VoiceController.handsFree.enabled,
            microphoneMode: VoiceController.handsFree.microphoneMode,
            bargeInEnabled: VoiceController.bargeInEnabled,
            acousticEchoCancellation: VoiceController.handsFree.active && VoiceController.handsFree.echoCancellation,
            phase: VoiceController.stateLabel,
            microphoneStatus: VoiceController.handsFree.status
        }
        diag.appearance = {
            reducedMotion: AppearanceSettings.reducedMotion,
            largeText: AppearanceSettings.largeText,
            decorations: AppearanceSettings.decorations
        }
        diag.media = {
            quality: mediaPrefs.quality,
            autoNext: mediaPrefs.autoNext,
            subtitles: mediaPrefs.subtitles,
            showDock: mediaPrefs.showDock,
            pauseOnAlert: mediaPrefs.pauseOnAlert,
            playing: VoiceController.media.playing,
            current: VoiceController.media.current
        }
        diag.security = {
            snapshotRefreshSeconds: securityPrefs.snapshotRefreshSeconds,
            startMuted: securityPrefs.startMuted,
            wakeClockOnSound: securityPrefs.wakeClockOnSound,
            autoOpenOnSound: securityPrefs.autoOpenOnSound,
            sentinelArmed: VoiceController.core.cameraMonitoring,
            sentinelActive: window.automaticCamera,
            sentinelAudioActive: window.automaticCamera && fullscreenPreview.item?.liveAudio === true,
            sentinelCamera: VoiceController.core.monitoredCamera,
            sentinelStatus: VoiceController.core.cameraMonitoringStatus
        }
        diag.horizon_home = {
            layout: Theme.homeLayout,
            cameraMode: Theme.homeCameraMode,
            featuredCamera: VoiceController.core.homeCamera,
            showRooms: Theme.homeShowRooms,
            showBriefing: Theme.homeShowBriefing,
            showFavorites: Theme.homeShowFavorites,
            favorites: Theme.homeFavorites,
            themePreset: Theme.preset,
            ambientTheme: Theme.ambientTheme
        }
        diag.operating_mode = VoiceController.core.kidsMode ? "kids" : "standard"
        diag.battery_percent = tabletStatus.batteryPercent
        diag.charging = tabletStatus.charging
        diag.thermal_status = tabletStatus.thermalStatus
        return diag
    }

    function applyRemoteSettingsMap(s) {
        const applied = {}
        if (!s) return applied
        if (s.normalBrightness !== undefined) { display.adaptive = false; display.normalBrightness = Math.max(1, Math.min(100, Number(s.normalBrightness))); applied.normalBrightness = display.normalBrightness }
        if (s.adaptive !== undefined) { display.adaptive = Boolean(s.adaptive); applied.adaptive = display.adaptive }
        if (s.awake !== undefined) { display.awake = Boolean(s.awake); applied.awake = display.awake }
        if (s.minutes !== undefined) { display.minutes = Math.max(0, Math.min(240, Number(s.minutes))); applied.minutes = display.minutes }
        if (s.clockBrightness !== undefined) { display.clockBrightness = Math.max(1, Math.min(100, Number(s.clockBrightness))); applied.clockBrightness = display.clockBrightness }
        if (s.extraDim !== undefined) { display.extraDim = Boolean(s.extraDim); applied.extraDim = display.extraDim }
        if (s.nightSchedule !== undefined) { display.nightSchedule = Boolean(s.nightSchedule); applied.nightSchedule = display.nightSchedule }
        if (s.clockShowDate !== undefined) { display.clockShowDate = Boolean(s.clockShowDate); applied.clockShowDate = display.clockShowDate }
        if (s.showBattery !== undefined) { display.showBattery = Boolean(s.showBattery); applied.showBattery = display.showBattery }
        if (s.startupSection !== undefined) { generalPrefs.startupSection = String(s.startupSection); applied.startupSection = generalPrefs.startupSection }
        if (s.homeLayout !== undefined && ["guardian", "intelligence", "surveillance"].includes(String(s.homeLayout))) { Theme.homeLayout = String(s.homeLayout); applied.homeLayout = Theme.homeLayout }
        if (s.homeCameraMode !== undefined && ["live", "snapshot"].includes(String(s.homeCameraMode))) { Theme.homeCameraMode = String(s.homeCameraMode); applied.homeCameraMode = Theme.homeCameraMode }
        if (s.homeCamera !== undefined) { VoiceController.core.homeCamera = String(s.homeCamera); applied.homeCamera = VoiceController.core.homeCamera }
        if (s.homeShowRooms !== undefined) { Theme.homeShowRooms = Boolean(s.homeShowRooms); applied.homeShowRooms = Theme.homeShowRooms }
        if (s.homeShowBriefing !== undefined) { Theme.homeShowBriefing = Boolean(s.homeShowBriefing); applied.homeShowBriefing = Theme.homeShowBriefing }
        if (s.homeShowFavorites !== undefined) { Theme.homeShowFavorites = Boolean(s.homeShowFavorites); applied.homeShowFavorites = Theme.homeShowFavorites }
        if (s.homeFavorites !== undefined) { Theme.homeFavorites = String(s.homeFavorites); applied.homeFavorites = Theme.homeFavorites }
        if (s.themePreset !== undefined) { Theme.preset = String(s.themePreset); applied.themePreset = Theme.preset }
        if (s.ambientTheme !== undefined) { Theme.ambientTheme = String(s.ambientTheme); applied.ambientTheme = Theme.ambientTheme }
        if (s.clock24h !== undefined) { ClockPreferences.clock24h = Boolean(s.clock24h); applied.clock24h = ClockPreferences.clock24h }
        if (s.clockAlertsEnabled !== undefined) { ClockPreferences.alertsEnabled = Boolean(s.clockAlertsEnabled); applied.clockAlertsEnabled = ClockPreferences.alertsEnabled }
        if (s.clockSnoozeMinutes !== undefined) { ClockPreferences.snoozeMinutes = Math.max(1, Math.min(30, Number(s.clockSnoozeMinutes))); applied.clockSnoozeMinutes = ClockPreferences.snoozeMinutes }
        if (s.kioskLock !== undefined) { generalPrefs.kioskLock = Boolean(s.kioskLock); applied.kioskLock = generalPrefs.kioskLock }
        if (s.reducedMotion !== undefined) { AppearanceSettings.reducedMotion = Boolean(s.reducedMotion); applied.reducedMotion = AppearanceSettings.reducedMotion }
        if (s.largeText !== undefined) { AppearanceSettings.largeText = Boolean(s.largeText); applied.largeText = AppearanceSettings.largeText }
        if (s.decorations !== undefined) { AppearanceSettings.decorations = Boolean(s.decorations); applied.decorations = AppearanceSettings.decorations }
        if (s.quality !== undefined) { mediaPrefs.quality = String(s.quality); applied.quality = mediaPrefs.quality }
        if (s.autoNext !== undefined) { mediaPrefs.autoNext = Boolean(s.autoNext); applied.autoNext = mediaPrefs.autoNext }
        if (s.showDock !== undefined) { mediaPrefs.showDock = Boolean(s.showDock); applied.showDock = mediaPrefs.showDock }
        if (s.pauseOnAlert !== undefined) { mediaPrefs.pauseOnAlert = Boolean(s.pauseOnAlert); applied.pauseOnAlert = mediaPrefs.pauseOnAlert }
        if (s.snapshotRefreshSeconds !== undefined) { securityPrefs.snapshotRefreshSeconds = Math.max(5, Math.min(120, Number(s.snapshotRefreshSeconds))); applied.snapshotRefreshSeconds = securityPrefs.snapshotRefreshSeconds }
        if (s.startMuted !== undefined) { securityPrefs.startMuted = Boolean(s.startMuted); applied.startMuted = securityPrefs.startMuted }
        if (s.volume !== undefined) { applied.volume = VoiceController.core.setAudioVolume(Number(s.volume)) }
        if (s.conversationTimeout !== undefined) { VoiceController.conversationTimeout = Number(s.conversationTimeout); applied.conversationTimeout = VoiceController.conversationTimeout }
        if (s.bargeInEnabled !== undefined) { VoiceController.bargeInEnabled = Boolean(s.bargeInEnabled); applied.bargeInEnabled = VoiceController.bargeInEnabled }
        if (s.voiceMicrophoneMode !== undefined) { VoiceController.handsFree.microphoneMode = Number(s.voiceMicrophoneMode); applied.voiceMicrophoneMode = VoiceController.handsFree.microphoneMode }
        if (s.handsFreeEnabled !== undefined) { VoiceController.handsFree.enabled = Boolean(s.handsFreeEnabled); applied.handsFreeEnabled = VoiceController.handsFree.enabled }
        if (s.voice !== undefined) { VoiceController.core.chooseVoice(String(s.voice)); applied.voice = VoiceController.core.selectedVoice }
        updateDisplay()
        return applied
    }

    property string relayAnnouncementPending: ""
    property string cortexId: ""
    Timer {
        interval: 1000; repeat: true
        running: VoiceController.core.connected && (cortexPanel.opened || ["running","awaiting_admin","awaiting_confirmation"].includes(VoiceController.core.cortexState.plan?.status))
        onTriggered: VoiceController.core.cortexRequest("state", window.cortexId)
    }
    Connections {
        target: VoiceController.core
        function onCortexChanged() {
            const plan = VoiceController.core.cortexState.plan
            if (plan?.id) window.cortexId = plan.id
            if (plan?.status === "cancelled" || plan?.status === "interrupted") VoiceController.cancelCortexAction()
            if (plan?.pending_turn && plan.status === "running" && !VoiceController.core.cortexBusy && !VoiceController.core.cortexState.error && !window.automaticCamera) VoiceController.acceptCortexTurn(plan.pending_turn)
        }
    }
    CortexPanel {
        id: cortexPanel
        parent: Overlay.overlay
        sentinel: window.automaticCamera
        onViewResult: visual => { cortexPanel.close(); visualOverlay.show(visual) }
    }
    property var relayPlaybackPending: null
    function applyRelay(data) {
        const id = data.id
        if (window.automaticCamera) { VoiceController.relay.control(id, "failed"); return }
        try {
            if (data.kind === "conversation") {
                window.leaveClock()
                window.route("voice")
                VoiceController.continueConversation()
                VoiceController.relay.control(id, "completed")
            } else if (data.kind === "content") {
                window.leaveClock()
                visualOverlay.show(data.payload.visual)
                VoiceController.relay.control(id, "completed")
            } else if (data.kind === "announcement") {
                if (VoiceController.busy || VoiceController.recording || VoiceController.relay.active) { VoiceController.relay.control(id, "failed"); return }
                relayAnnouncementPending = id
                const duck = data.duck_music === true
                if (!VoiceController.speakResponse(data.text, duck)) {
                    relayAnnouncementPending = ""
                    VoiceController.relay.control(id, "failed")
                } else if (duck && relayAnnouncementPending === id) {
                    VoiceController.relay.control(id, "speaking")
                }
            } else if (data.kind === "playback") {
                VoiceController.pauseForHandoff()
                const payload = data.payload
                if (payload.engine === "plex") {
                    window.route("cinema")
                    Qt.callLater(() => cinemaLoader.item?.resumeItem(Object.assign({}, payload.item, {position: payload.position})))
                } else VoiceController.media.play(Object.assign({}, payload.item, {engine: "music", stream_url: ""}))
                relayPlaybackPending = {id, engine: payload.engine, item: payload.item, position: payload.position, tries: 0}
                relayPlaybackCheck.start()
            }
        } catch (error) { VoiceController.relay.control(id, "failed") }
    }
    Timer {
        id: relayPlaybackCheck
        interval: 150; repeat: true
        onTriggered: {
            const pending = window.relayPlaybackPending
            if (!pending) { stop(); return }
            if (window.automaticCamera || ++pending.tries > 100) {
                if (pending.engine === "plex") cinemaLoader.item?.closePlayback()
                else VoiceController.media.stop()
                VoiceController.relay.control(pending.id, "failed"); window.relayPlaybackPending = null; stop(); return
            }
            const ready = pending.engine === "plex"
                ? cinemaLoader.item?.isPlaying && String(cinemaLoader.item.playbackId) === String(pending.item.id) && cinemaLoader.item.resumePosition === 0
                : VoiceController.media.playing && String(VoiceController.media.current.id) === String(pending.item.id)
            if (!ready) return
            if (pending.engine === "music" && pending.position > 0) {
                if (!VoiceController.media.seekable) return
                if (!pending.seekIssued) { VoiceController.media.seek(pending.position); pending.seekIssued = true; return }
                if (Math.abs(VoiceController.media.position - pending.position) > 3000) return
            }
            VoiceController.relay.control(pending.id, "completed")
            window.relayPlaybackPending = null; stop()
        }
    }
    Timer {
        interval: 1000; repeat: true; running: VoiceController.core.connected
        onTriggered: VoiceController.relay.presence(window.automaticCamera, VoiceController.busy || VoiceController.recording || VoiceController.relay.active,
            visualOverlay.open ? "Display available" : cinemaLoader.item?.playbackOpen ? "Plex selected" : (window.sectionKey === "audio" || VoiceController.media.playing) && VoiceController.media.current.engine === "music" ? "Music selected" : window.sectionKey)
    }
    Connections {
        target: VoiceController.relay
        function onDelivery(data) { window.applyRelay(data) }
        function onChanged() { cinemaLoader.item?.setVoiceActive(VoiceController.relay.active || window.voiceActive); VoiceController.core.syncClockAlerts(window.automaticCamera || VoiceController.relay.active, ClockPreferences.alertsEnabled); timerAlert.reconcile() }
    }
    RelayPanel {
        id: relayPanel
        parent: Overlay.overlay
        sentinel: window.automaticCamera
        onAcceptRequest: id => {
            VoiceController.cancel()
            VoiceController.relay.control(id, "accept")
        }
        onOpenKidsMessage: kidsMessagePopup.openComposeToJensen()
    }

    function executeRemoteCommand(id, command, args) {
        try {
            if (command === "set_operating_mode") {
                const targetMode = String(args.mode || "standard").toLowerCase() === "kids" ? "kids" : "standard"
                const payload = args.junior ? args.junior : ({ mode: targetMode })
                VoiceController.core.applyJuniorPayload(payload)
                VoiceController.core.refreshJuniorState()
                window.parentSettingsOverride = false
                window.leaveClock()
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Operating mode set to " + targetMode, st)
                return
            }
            if (command === "clock_settings") {
                const clockOnly = {}
                for (const key of ["clock24h", "clockAlertsEnabled", "clockSnoozeMinutes"]) if (args[key] !== undefined) clockOnly[key] = args[key]
                const applied = window.applyRemoteSettingsMap(clockOnly)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Clock preferences applied.", applied)
                VoiceController.core.reportTerminalState(window.collectTerminalState())
                return
            }
            if (command === "kids_message") {
                window.leaveClock()
                kidsMessagePopup.showKidMessage(args || {})
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Displayed Jensen's message on terminal.", {})
                return
            }
            if (command === "kids_dad_reply") {
                if (window.kidsActive) {
                    window.leaveClock()
                    kidsMessagePopup.showDadReply(args || {})
                }
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Displayed Dad's voice reply.", {})
                return
            }
            if (command === "relay_apply") {
                VoiceController.relay.fetch(String(args.id))
                VoiceController.core.ackRemoteCommand(id, "succeeded", "RELAY delivery requested; completion is tracked separately.", {})
                return
            }
            if (command === "relay_stop") {
                VoiceController.cancel()
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Conversation handed off.", {})
                return
            }
            if (command === "relay_prepare") {
                if (window.automaticCamera) throw new Error("SENTINEL has priority")
                let payload = null
                if (args.kind === "content") {
                    if (!visualOverlay.open) throw new Error("No supported visual response is displayed")
                    payload = {visual: visualOverlay.payload}
                } else {
                    if (cinemaLoader.item?.playbackOpen && cinemaLoader.item?.playingEntry?.source !== "youtube") {
                        VoiceController.pauseForHandoff()
                        const snap = cinemaLoader.item.suspendForSentinel()
                        payload = {engine: "plex", paused: !cinemaLoader.item.isPlaying, position: snap.position,
                            item: {id: String(snap.entry.id), title: snap.entry.title || snap.entry.name || "Plex"}}
                    } else {
                        const current = VoiceController.media.current
                        if (current.engine !== "music" || current.live || (VoiceController.media.position > 0 && !VoiceController.media.seekable)) throw new Error("Only seekable on-demand music and Plex support playback handoff")
                        VoiceController.pauseForHandoff()
                        payload = {engine: "music", paused: !VoiceController.media.playing, position: VoiceController.media.position,
                            item: {id: String(current.id), title: current.title || "Music", source_name: current.source_name || ""}}
                    }
                }
                VoiceController.relay.prepared(String(args.id), payload)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "RELAY source prepared; playback remains paused until destination verification.", {})
                return
            }
            if (command === "navigate") {
                const raw = String(args.route || args.destination || "command").toLowerCase()
                const aliases = {
                    home: "command", command: "command",
                    "home-control": "lighting", lighting: "lighting", lights: "lighting",
                    cinema: "cinema", plex: "cinema",
                    music: "audio", audio: "audio",
                    cameras: "cameras", security: "cameras",
                    downloads: "downloads",
                    observatory: "media", media: "media",
                    assistant: "voice", voice: "voice",
                    terminals: "devices", devices: "devices",
                    settings: "settings", adult: "adult", agenda: "agenda", calendar: "agenda"
                }
                const target = aliases[raw] || ""
                if (!target) {
                    VoiceController.core.ackRemoteCommand(id, "failed", "Unsupported navigation destination: " + raw, {})
                    return
                }
                if (target === "adult" && !navigation.adultEnabled) {
                    VoiceController.core.ackRemoteCommand(id, "failed", "Adult destination is disabled by policy on this terminal.", {})
                    return
                }
                window.leaveClock()
                if (window.previewKind !== "") window.closePreview()
                window.route(target)
                Qt.callLater(() => {
                    const ok = window.sectionKey === target
                    const st = window.collectTerminalState()
                    VoiceController.core.reportTerminalState(st)
                    VoiceController.core.ackRemoteCommand(id, ok ? "succeeded" : "failed",
                        ok ? ("Navigated to " + target) : ("Navigation did not reach " + target), st)
                })
                return
            }
            if (command === "refresh_config") {
                VoiceController.core.fetchRemoteSettings()
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Configuration refreshed.", st)
                return
            }
            if (command === "apply_settings") {
                const applied = window.applyRemoteSettingsMap(args.settings || args)
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Applied settings.", { applied: applied, state: st })
                return
            }
            if (command === "set_volume") {
                const lvl = Number(args.level ?? args.volume ?? 50)
                const actual = VoiceController.core.setAudioVolume(lvl)
                const ok = actual >= 0
                VoiceController.core.ackRemoteCommand(id, ok ? "succeeded" : "failed",
                    ok ? ("Audio volume set to " + actual + "%") : "AudioManager unavailable on this platform.",
                    { volume: actual })
                return
            }
            if (command === "set_mute") {
                const muted = Boolean(args.muted)
                const ok = VoiceController.core.setAudioMuted(muted)
                VoiceController.core.ackRemoteCommand(id, ok ? "succeeded" : "failed",
                    ok ? (muted ? "Audio muted" : "Audio unmuted") : "Mute control unsupported on this platform.",
                    { muted: muted, volume: VoiceController.core.currentAudioVolume() })
                return
            }
            if (command === "set_brightness") {
                if (args.adaptive === true) {
                    display.adaptive = true
                } else {
                    display.adaptive = false
                    display.normalBrightness = Math.max(1, Math.min(100, Number(args.level ?? args.brightness ?? 65)))
                }
                updateDisplay()
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded",
                    display.adaptive ? "Adaptive brightness enabled" : ("Brightness set to " + display.normalBrightness + "%"),
                    { adaptive: display.adaptive, normalBrightness: display.normalBrightness })
                return
            }
            if (command === "set_orientation") {
                VoiceController.core.ackRemoteCommand(id, "failed",
                    "Fire OS / Android manifest locks ASTRA to landscape orientation; dynamic rotation is not supported.",
                    { orientation: "landscape_locked" })
                return
            }
            if (command === "get_state" || command === "get_diagnostics" || command === "get_logs" || command === "sentinel_state") {
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Terminal state & diagnostics reported.", st)
                return
            }
            if (command === "ota_install") {
                const jobId = String(args.job_id || "")
                const ticket = String(args.ticket || "")
                const sha = String(args.sha256 || "")
                const buildNum = String(args.build || "")
                if (jobId && ticket && typeof tabletStatus !== "undefined" && tabletStatus.installOtaApk) {
                    const url = VoiceController.core.address + "/v1/ota/download/" + encodeURIComponent(jobId) + "?ticket=" + encodeURIComponent(ticket)
                    tabletStatus.installOtaApk(url, sha)
                    VoiceController.core.ackRemoteCommand(id, "succeeded", "Downloading ASTRA Build " + buildNum + " over Wi-Fi.", { job_id: jobId, build: buildNum })
                } else {
                    VoiceController.core.ackRemoteCommand(id, "failed", "OTA download parameters unavailable on this terminal.", {})
                }
                return
            }
            if (command === "sentinel_config") {
                if (args.camera !== undefined) VoiceController.core.monitoredCamera = String(args.camera)
                if (args.armed !== undefined) VoiceController.core.cameraMonitoring = Boolean(args.armed)
                const st = window.collectTerminalState()
                VoiceController.core.reportTerminalState(st)
                VoiceController.core.ackRemoteCommand(id, "succeeded", "SENTINEL configuration updated.", st.security)
                return
            }
            if (command === "media_control") {
                const act = String(args.action || "").toLowerCase()
                if (act === "play") VoiceController.media.play()
                else if (act === "pause") VoiceController.media.pause()
                else if (act === "stop") VoiceController.media.stop()
                else {
                    VoiceController.core.ackRemoteCommand(id, "failed", "Unsupported media_control action: " + act, {})
                    return
                }
                VoiceController.core.ackRemoteCommand(id, "succeeded", "Media control executed: " + act,
                    { playing: VoiceController.media.playing, current: VoiceController.media.current })
                return
            }
            if (command === "capture_screenshot") {
                if (Qt.application.state !== Qt.ApplicationActive) {
                    VoiceController.core.ackRemoteCommand(id, "failed", "Cannot capture screenshot while ASTRA is backgrounded.", {})
                    return
                }
                const ok = window.contentItem.grabToImage(function(res) {
                    VoiceController.core.ackRemoteCommand(id, "succeeded",
                        "Captured authorized UI frame (" + window.width + "x" + window.height + ", section=" + window.sectionKey + ")",
                        { section: window.sectionKey, width: window.width, height: window.height, captured: true })
                }, Qt.size(640, 400))
                if (!ok) VoiceController.core.ackRemoteCommand(id, "failed", "Qt grabToImage could not start.", {})
                return
            }
            if (command === "restart_app") {
                VoiceController.core.ackRemoteCommand(id, "acknowledged", "Restarting ASTRA application…", { build_code: 90 })
                const ok = VoiceController.core.restartApplication()
                if (!ok) VoiceController.core.ackRemoteCommand(id, "failed", "App restart is only supported on Android.", {})
                return
            }
            VoiceController.core.ackRemoteCommand(id, "failed", "Unsupported remote command: " + command, {})
        } catch (err) {
            if (command === "relay_prepare") VoiceController.relay.control(String(args.id), "failed")
            VoiceController.core.ackRemoteCommand(id, "failed", "Execution error: " + String(err), {})
        }
    }

    function resetTab() {
        const item = window.currentPage
        if (item && item.resetNavigation) item.resetNavigation()
    }
    function route(key: string): void {
        if (key === "adult" && !navigation.adultEnabled) return
        voiceSettings = false
        if (!navigation.openKey(key) && key === window.sectionKey) resetTab()
    }
    function openSearch() {
        globalSearch.returnFocus = window.activeFocusItem
        globalSearch.open()
    }
    function syncOverlayHome() {
        VoiceController.core.watchHome(window.kidsActive || globalSearch.visible || commandEditor.visible || window.sectionKey === "lighting"
            || (window.sectionKey === "command" && !!window.currentPage?.watchingHome))
    }
    onKidsActiveChanged: Qt.callLater(window.syncOverlayHome)
    function openSearchResult(result) {
        if (result.route !== window.sectionKey) window.route(result.route)
        Qt.callLater(() => {
            const page = window.currentPage
            if (window.sectionKey !== result.route || !page) return
            if (result.page !== undefined) page.selection = result.page
            if (result.camera) page.focusCamera(result.camera)
            if (result.room) {
                page.openRoom(result.room)
                if (result.light) page.openLight(result.light, null)
            }
            if (result.route === "cinema") page.focusSearch()
        })
    }
    function goBack(): void {
        if (mediaExpanded || previewKind !== "") { closePreview(); return }
        if (window.sectionKey === "lighting" && window.currentPage?.detailOpen) { window.currentPage.backToRooms(); return }
        if (window.sectionKey === "cinema" && window.currentPage?.playbackOpen && !window.currentPage.playbackFloating) { window.currentPage.closePlayback(); return }
        if (window.sectionKey === "cinema" && window.currentPage?.channelsOpen) { window.currentPage.channelsOpen = false; return }
        if (window.sectionKey === "cinema" && window.currentPage?.trail.length > 1) { window.currentPage.back(); return }
        navigation.back()
        voiceSettings = false
    }

    function toggleFullscreen(): void {
        if (visibility === Window.FullScreen)
            showNormal()
        else
            showFullScreen()
    }

    function openPreview(kind: string): void {
        if (VoiceController.media.current.engine === "youtube") VoiceController.media.pause()
        previewWasFullscreen = visibility === Window.FullScreen
        previewKind = kind
        if (!previewWasFullscreen)
            showFullScreen()
    }

    Timer {
        id: automaticCameraTimeout
        interval: 60000
        onTriggered: if (window.automaticCamera) window.closePreview()
    }

    function closePreview(): void {
        if (mediaExpanded) { mediaExpanded = false; return }
        automaticCameraTimeout.stop()
        const wasAutomatic = automaticCamera
        if (automaticCamera) {
            automaticCamera = false
        }
        const restoreFocus = previewKind === "observatory" ? observationFocus : null
        previewKind = ""
        if (restoreFocus) Qt.callLater(() => restoreFocus.forceActiveFocus())
        if (!previewWasFullscreen)
            showNormal()
        if (wasAutomatic && window.sentinelSnapshot) {
            const snap = window.sentinelSnapshot
            window.sentinelSnapshot = null
            Qt.callLater(() => {
                try {
                    if (snap.sectionKey && snap.sectionKey !== window.sectionKey)
                        window.route(snap.sectionKey)
                    if (snap.mediaExpanded)
                        window.mediaExpanded = true
                    if (snap.cinema && cinemaLoader.item)
                        cinemaLoader.item.restoreFromSentinel(snap.cinema)
                    if (snap.media)
                        VoiceController.media.restoreFromSentinel(snap.media)
                } catch (err) {
                    // Never allow entertainment restoration failures to affect SENTINEL.
                }
            })
        }
    }

    Shortcut {
        sequence: "Ctrl+K"
        enabled: window.previewKind === "" && !window.mediaExpanded && !(cinemaLoader.item?.playbackOpen && !cinemaLoader.item.playbackFloating)
        onActivated: window.openSearch()
    }
    Shortcut {
        sequence: "F11"
        enabled: window.previewKind === "" && !window.mediaExpanded
        onActivated: window.toggleFullscreen()
    }
    Shortcut {
        sequence: "Escape"
        enabled: !window.clockMode && (window.mediaExpanded || window.previewKind !== "" || window.visibility === Window.FullScreen)
        onActivated: window.previewKind === "" && !window.mediaExpanded ? window.showNormal() : window.closePreview()
    }
    Shortcut {
        sequence: "Back"
        enabled: window.clockMode || window.mediaExpanded || window.previewKind !== "" || window.sectionKey !== "command"
        onActivated: window.clockMode ? window.leaveClock() : window.goBack()
    }

    Connections {
        target: VoiceController
        function onObservatoryRequested(category, id) {
            window.assistantCategory = category === "All Sources" ? "All sources" : category
            compactAi.close()
            window.route("media")
            Qt.callLater(() => VoiceController.completeNavigation(id, window.sectionKey === "media"))
        }
        function onResponseSpeechFinished(success) {
            if (window.relayAnnouncementPending) {
                const id = window.relayAnnouncementPending
                window.relayAnnouncementPending = ""
                VoiceController.relay.control(id, success ? "completed" : "failed")
            }
        }
        function onStatusChanged() { window.contentItem.Accessible.announce(VoiceController.stateLabel, Accessible.Polite) }
    }
    Connections {
        target: VoiceController.core
        function onConnectionChanged() {
            window.contentItem.Accessible.announce(VoiceController.core.connectionStatus, Accessible.Polite)
            if (VoiceController.core.connected) VoiceController.core.refreshJuniorState()
        }
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 0
        spacing: 0
        enabled: window.previewKind === "" && !window.mediaExpanded && !window.kidsActive
        visible: enabled && !window.clockMode

        ActivityStrip {
            Layout.fillWidth: true
            onHomeScreen: window.sectionKey === "command"
            sentinelArmed: VoiceController.core.cameraMonitoring === true
            sentinelAlert: window.automaticCamera
            sentinelWarning: VoiceController.core.cameraMonitoringWarning === true
            sentinelStatus: VoiceController.core.cameraMonitoringStatus || ""
            relayActive: VoiceController.relay.active
            activeTimer: (VoiceController.core.timers || []).length > 0 ? VoiceController.core.timers[0] : null
            serverNow: Date.now() / 1000 + (VoiceController.core.clockState?.client_offset || 0)
            nowPlayingTitle: VoiceController.media.current?.title || ""
            cortexActive: window.cortexId !== ""
            onOpenClock: window.route("clock")
            onOpenSentinel: window.route("cameras")
            onOpenEntertainment: window.route(VoiceController.media.current?.engine === "music" ? "audio" : "cinema")
            onOpenRelay: { window.leaveClock(); relayPanel.open() }
            onOpenCortex: { window.leaveClock(); VoiceController.core.cortexRequest("state", window.cortexId); cortexPanel.open() }
            onOpenSearch: window.openSearch()
            onOpenSettings: window.route("settings")
            onOpenAstra: window.route("voice")
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 10
            spacing: 8

            // Clean 1-touch sub-switcher for multi-view destinations (Environment & Entertainment)
            RowLayout {
                visible: window.sectionKey === "lighting" || window.sectionKey === "cameras"
                      || window.sectionKey === "cinema" || window.sectionKey === "audio"
                spacing: 8

                TerminalButton {
                    visible: window.sectionKey === "lighting" || window.sectionKey === "cameras"
                    text: "Rooms & Lights"
                    glyphName: "light"
                    selected: window.sectionKey === "lighting"
                    onClicked: window.route("lighting")
                }
                TerminalButton {
                    visible: window.sectionKey === "lighting" || window.sectionKey === "cameras"
                    text: "Cameras & SENTINEL"
                    glyphName: "camera"
                    selected: window.sectionKey === "cameras"
                    onClicked: window.route("cameras")
                }
                TerminalButton {
                    visible: window.sectionKey === "cinema" || window.sectionKey === "audio"
                    text: "Cinema & Video"
                    glyphName: "media"
                    selected: window.sectionKey === "cinema" && !cinemaLoader.item?.channelsOpen
                    onClicked: {
                        if (cinemaLoader.item) cinemaLoader.item.channelsOpen = false
                        window.route("cinema")
                    }
                }
                TerminalButton {
                    visible: window.sectionKey === "cinema" || window.sectionKey === "audio"
                    text: "Channels"
                    selected: window.sectionKey === "cinema" && !!cinemaLoader.item?.channelsOpen
                    onClicked: window.openChannels("tv")
                }
                TerminalButton {
                    visible: window.sectionKey === "cinema" || window.sectionKey === "audio"
                    text: "Music & Radio"
                    glyphName: "audio"
                    selected: window.sectionKey === "audio"
                    onClicked: window.route("audio")
                }
                Item { Layout.fillWidth: true }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                id: pageLoader
                visible: window.sectionKey !== "cinema"
                active: visible
                sourceComponent: window.pages[window.sectionIndex]
                opacity: status === Loader.Ready ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.transition } }
                onLoaded: if (item) item.forceActiveFocus()
            }
            Loader {
                id: cinemaLoader
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: window.sectionKey === "cinema"
                active: false
                sourceComponent: cinemaPage
                onVisibleChanged: {
                    if (visible) {
                        active = true
                        if (item) item.forceActiveFocus()
                    }
                }
                Component.onCompleted: if (visible) active = true
                onLoaded: if (item) item.forceActiveFocus()
            }
            MediaDock {
                Layout.fillWidth: true
                media: VoiceController.media
                core: VoiceController.core
                visible: mediaPrefs.showDock && window.sectionKey !== "command" && Object.keys(VoiceController.media.current).length > 0 && !window.mediaExpanded && window.previewKind === ""
                onExpandRequested: window.mediaExpanded=true
            }
        }

        HorizonDock {
            Layout.fillWidth: true
            activeSection: window.sectionKey
            applicationsOpen: applicationsHub.opened
            dimmed: relayPanel.opened
            astraState: window.automaticCamera ? "alert"
                      : VoiceController.recording ? "listening"
                      : VoiceController.speaking ? "speaking"
                      : VoiceController.busy ? "reasoning"
                      : "idle"
            onNavigate: key => {
                applicationsHub.close()
                window.route(key)
            }
            onToggleApplications: {
                if (applicationsHub.opened) applicationsHub.close()
                else applicationsHub.open()
            }
        }
    }

    KidsModeShell {
        id: kidsModeShell
        anchors.fill: parent
        z: 40
        visible: window.kidsActive && !window.automaticCamera && window.previewKind === "" && !window.mediaExpanded && !window.clockMode
        overlayBlocking: relayPanel.opened || cortexPanel.opened || window.automaticCamera || window.clockMode || window.previewKind !== "" || window.mediaExpanded
        core: VoiceController.core
        voice: VoiceController
        onParentSettingsUnlocked: {
            window.parentSettingsOverride = true
            window.route("settings")
        }
        onOpenIntercomRequested: targetName => {
            window.leaveClock()
            const peers = VoiceController.relay.state?.peers || []
            const want = String(targetName || "").toLowerCase()
            const found = peers.find(p => String(p.name || "").toLowerCase() === want || String(p.id || "").toLowerCase() === want)
            if (found) relayPanel.selectedPeerId = String(found.id)
            relayPanel.open()
        }
        onOpenPlexItemRequested: item => {
            // Plex movies & TV shows now play natively inside ASTRA-KIDS (KidsWatchScreen)
            // so the tablet never exits Kids Mode into standard ASTRA.
        }
    }

    // Floating return pill when a parent unlocked Settings/Watch from Kids Mode
    Rectangle {
        visible: VoiceController.core.kidsMode === true && window.parentSettingsOverride && !window.automaticCamera
        z: 45
        anchors.top: parent.top; anchors.topMargin: 52
        anchors.right: parent.right; anchors.rightMargin: 16
        implicitWidth: 210; implicitHeight: 40; radius: 20
        color: "#4F46E5"; border.width: 1.5; border.color: "#A5B4FC"
        Text { anchors.centerIn: parent; text: "← Return to ASTRA-KIDS"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
        MouseArea { anchors.fill: parent; onClicked: window.parentSettingsOverride = false }
    }

    ApplicationsHub {
        id: applicationsHub
        adultEnabled: navigation.adultEnabled
        onOpenRoute: key => window.route(key)
        onOpenRelay: { window.leaveClock(); relayPanel.open() }
        onOpenCortex: { window.leaveClock(); VoiceController.core.cortexRequest("state", window.cortexId); cortexPanel.open() }
        onOpenKidsMessage: { window.leaveClock(); kidsMessagePopup.openComposeToJensen() }
    }

    KidsMessagePopup {
        id: kidsMessagePopup
        z: 75
        core: VoiceController.core
    }

    Connections {
        target: VoiceController.core
        ignoreUnknownSignals: true
        function onKidsPendingDadMessage(msg) {
            if (window.kidsActive && !kidsMessagePopup.opened) {
                kidsMessagePopup.showDadReply(msg)
            }
        }
    }

    Timer {
        interval: 12000; repeat: true; triggeredOnStart: true
        running: window.kidsActive && VoiceController.core.connected
        onTriggered: VoiceController.core.checkKidsPendingDadMessages()
    }

    Loader {
        id: fullscreenPreview
        objectName: "fullscreenPreview"
        anchors.fill: parent
        // Monitoring must cover contextual responses and the inactivity clock.
        z: window.automaticCamera ? 95 : 0
        active: window.previewKind !== ""
        sourceComponent: window.previewKind === "observatory" ? observationPage : window.previewKind === "camera" ? cameraPreview : previewPage
    }

    Loader {
        anchors.fill: parent
        active: window.mediaExpanded
        sourceComponent: Component { UnifiedPlayer { media: VoiceController.media; core: VoiceController.core; onClosed: window.mediaExpanded = false } }
    }

    Binding {
        target: VoiceController.core
        property: "cameraWarningMuted"
        value: window.previewKind === "camera"
    }

    GlobalSearch {
        id: globalSearch
        core: VoiceController.core
        routes: navigation
        onVisibleChanged: Qt.callLater(window.syncOverlayHome)
        onResultChosen: result => window.openSearchResult(result)
    }
    CommandEditor {
        id: commandEditor
        core: VoiceController.core
        routes: navigation
        onVisibleChanged: Qt.callLater(window.syncOverlayHome)
    }
    AmbientClock {
        id: clockSurface
        anchors.fill: parent
        z: 90
        visible: window.clockMode
        themeKey: Theme.ambientTheme
        clock24h: ClockPreferences.clock24h
        showDate: display.clockShowDate
        retention: display.retention
        nightDim: window.inNightHours || display.extraDim
        sentinelArmed: VoiceController.core.cameraMonitoring === true
        activeTimer: (VoiceController.core.timers || []).length > 0 ? VoiceController.core.timers[0] : null
        serverNow: Date.now() / 1000 + (VoiceController.core.clockState?.client_offset || 0)
        batteryPercent: typeof tabletStatus !== "undefined" ? tabletStatus.batteryPercent : -1
        charging: typeof tabletStatus !== "undefined" ? tabletStatus.charging : false
        showBattery: display.showBattery
        onExitRequested: window.leaveClock()
    }
    Shortcut { sequence: "Escape"; enabled: window.clockMode; onActivated: window.leaveClock() }
    CaptureOverlay { assistant: VoiceController }
    // Legacy floating transparent HandsFreeOverlay removed from normal interaction;
    // Home integrates ASTRA inline beneath RELAY and other screens use the Top Bar ASTRA strip.
    TerminalDialog {
        id: compactAi
        objectName: "compactAi"
        anchors.centerIn: Overlay.overlay
        width: Math.min(window.width-24,1000)
        height: Math.min(window.height-24,700)
        modal: true
        title: "AI CORE"
        standardButtons: Dialog.Close
        VoiceScreen { onCinemaRequested: (item, play) => window.openCinemaRecommendation(item, play, ""); anchors.fill: parent; onOpenVoiceSettings: {compactAi.close();window.route("settings");window.voiceSettings=true} }
    }
    TerminalDialog {
        id: timerAlert
        anchors.centerIn: Overlay.overlay
        modal: false
        title: "Clock alert"
        property var dueTimers: VoiceController.core.timers ? VoiceController.core.timers.filter(timer => timer.state === "due") : []
        property var dueAlarms: (VoiceController.core.clockState.alarms || []).filter(alarm => alarm.due_event > 0)
        function reconcile() { if((dueTimers.length || dueAlarms.length) && !window.automaticCamera && !VoiceController.relay.active && ClockPreferences.alertsEnabled) open(); else close() }
        onDueTimersChanged: reconcile()
        onDueAlarmsChanged: reconcile()
        Timer {
            id: dueAlertChime
            interval: 2200
            repeat: true
            triggeredOnStart: true
            running: timerAlert.opened && ClockPreferences.alertsEnabled && !window.automaticCamera && !VoiceController.relay.active
            onTriggered: if (typeof tabletStatus !== "undefined" && tabletStatus.playTimerAlert) tabletStatus.playTimerAlert()
        }
        standardButtons: Dialog.Ok
        ColumnLayout {
            TerminalText { Layout.maximumWidth: Math.min(window.width-100,450); text: timerAlert.dueTimers.concat(timerAlert.dueAlarms).map(item => item.label).join("\n"); wrapMode: Text.Wrap }
            TerminalButton { text: "Snooze alarms " + ClockPreferences.snoozeMinutes + " min"; visible: timerAlert.dueAlarms.length > 0; onClicked: { timerAlert.dueAlarms.forEach(alarm => VoiceController.core.clockCommand("alarm_snooze", {id:alarm.id,occurrence:alarm.due_event,seconds:ClockPreferences.snoozeMinutes*60})); timerAlert.close() } }
        }
        onAccepted: { timerAlert.dueTimers.forEach(timer => VoiceController.core.refreshTimers(timer.id)); timerAlert.dueAlarms.forEach(alarm => VoiceController.core.clockCommand("alarm_dismiss",{id:alarm.id,occurrence:alarm.due_event})) }
    }

    Binding { target: generalPrefs; property: "clock24h"; value: ClockPreferences.clock24h }
    Connections {
        target: VoiceController.core
        function onClockChanged() { if (!VoiceController.core.clockBusy) VoiceController.core.syncClockAlerts(window.automaticCamera || VoiceController.relay.active, ClockPreferences.alertsEnabled) }
    }
    Connections {
        target: ClockPreferences
        function onAlertsEnabledChanged() { VoiceController.core.syncClockAlerts(window.automaticCamera || VoiceController.relay.active, ClockPreferences.alertsEnabled); timerAlert.reconcile() }
    }
    Component {
        id: commandPage
        CommandScreen {
            suppressed: window.previewKind !== "" || window.clockMode || window.automaticCamera || window.mediaExpanded
            onEditRequested: commandEditor.open()
            onNavigate: section => window.route(section)
            onOpenRelay: { window.leaveClock(); relayPanel.open() }
            onExpandRequested: window.mediaExpanded = true
            onOpenCameraFullscreen: (entity, name) => VoiceController.core.cameraRequested(entity, name)
        }
    }
    Component {
        id: mediaPage
        Item {
            id: mediaSection
            property bool liveMode: false
            function resetNavigation() { liveMode = false; window.assistantCategory = "All sources" }
            Loader { anchors.fill: parent; sourceComponent: mediaSection.liveMode ? liveComponent : imageComponent }
            Component {
                id: imageComponent
                MediaScreen {
                    initialCategory: window.assistantCategory
                    onLiveRequested: mediaSection.liveMode = true
                    onObservationRequested: item => {
                        window.observationFocus = window.activeFocusItem
                        window.observation = item
                        window.openPreview("observatory")
                    }
                }
            }
            Component {
                id: liveComponent
                LiveObservatoryScreen { onBackRequested: mediaSection.liveMode = false; onExpandRequested: window.mediaExpanded = true }
            }
        }
    }
    Component {
        id: observationPage
        ObservationViewer { observation: window.observation; onClosed: window.closePreview() }
    }
    Component { id: camerasPage; CamerasScreen {} }
    Component { id: lightingPage; LightingScreen { onCustomizeRequested: commandEditor.open() } }
    Component { id: audioPage; AudioScreen { onExpandRequested: window.mediaExpanded = true } }
    Component {
        id: voicePage
        VoiceScreen {
            onCinemaRequested: (item, play) => window.openCinemaRecommendation(item, play, "")
            onOpenVoiceSettings: {
                window.route("settings")
                window.voiceSettings = true
            }
        }
    }
    Component { id: adultPage; AdultBrowserScreen { onQuickHideRequested: window.route("command") } }
    Component { id: agendaPage; AgendaScreen {} }
    Component { id: clockPage; ClockScreen {} }
    Binding {
        target: VoiceController.core
        property: "visualContext"
        value: window.automaticCamera || window.previewKind === "camera" ? "" :
            JSON.stringify({screen: window.sectionKey, visual: visualOverlay.open ? visualOverlay.payload : null,
                            observation: window.previewKind === "observatory" ? window.observation : null}).slice(0,2000)
    }
    VisualResponseOverlay {
        id: visualOverlay
        objectName: "visualResponseOverlay"
        anchors.fill: parent
        visible: open && !window.automaticCamera
    }
    Component { id: cinemaPage; CinemaScreen { onAudioRequested: window.route("audio") } }
    Component { id: downloadsPage; DownloadsScreen {} }
    Component { id: devicesPage; DevicesScreen {} }
    Component {
        id: settingsPage
        SettingsScreen {
            onCustomizeCommand: commandEditor.open()
            fullscreen: window.visibility === Window.FullScreen
            voiceFocus: window.voiceSettings
            displayFocus: window.displaySettingsFocus
            displayPrefs: display
            onClockRequested: window.enterClock()
            onFullscreenRequested: window.toggleFullscreen()
            onOpenTerminals: window.route("devices")
            onClockDestinationRequested: window.route("clock")
            onRelayRequested: relayPanel.open()
            onCortexRequested: { VoiceController.core.cortexRequest("state", window.cortexId); cortexPanel.open() }
        }
    }

    Component {
        id: previewPage
        ColumnLayout {
            spacing: Theme.gap
            id: preview
            readonly property bool camera: window.previewKind === "camera"

            RowLayout {
                Layout.fillWidth: true
                Layout.margins: Theme.padding
                Layout.bottomMargin: 0
                TerminalText {
                    Layout.fillWidth: true
                    font.pixelSize: 18
                    elide: Text.ElideRight
                    text: preview.camera ? MockState.cameras[MockState.selectedCamera] : MockState.media.current.title
                }
                StatusTag { text: "SIMULATED"; indicator: Theme.accent }
                TerminalButton {
                    text: "Close preview"
                    onClicked: window.closePreview()
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: Theme.padding
                Layout.rightMargin: Theme.padding
                Layout.bottomMargin: Theme.padding
                sourceComponent: preview.camera ? cameraPreview : mediaPreview
            }
        }
    }
    Component {
        id: cameraPreview
        Item {
            readonly property bool liveAudio: liveCamera.liveAudio
            LiveCameraView {
                id: liveCamera
                anchors.fill: parent
                initialEntity: window.liveCameraEntity
                initialName: window.liveCameraName
                automaticMonitor: window.automaticCamera
                onClosed: window.closePreview()
            }
            MouseArea {
                anchors.fill: parent
                z: 10
                enabled: window.automaticCamera
                visible: enabled
                onClicked: window.closePreview()
            }
        }
    }
    Component {
        id: mediaPreview
        ColumnLayout {
            spacing: 6
            Artwork { Layout.fillWidth: true; Layout.fillHeight: true; entry: MockState.media.current }
            Transport { Layout.fillWidth: true; deck: MockState.media }
        }
    }
}
