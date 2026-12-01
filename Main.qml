pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtCore as Core
import QtQuick.Controls.Basic
import Astra

ApplicationWindow {
    id: window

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
        commandPage, voicePage, mediaPage, audioPage, cinemaPage, downloadsPage, lightingPage, camerasPage, devicesPage, settingsPage, adultPage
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
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (window.automaticCamera && Qt.application.state !== Qt.ApplicationActive)
                window.closePreview()
        }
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
            if (cinemaLoader.item?.playbackOpen) cinemaLoader.item.closePlayback()
            if (mediaPrefs.pauseOnAlert) VoiceController.media.pause()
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
        VoiceController.core.watchHome(globalSearch.visible || commandEditor.visible || window.sectionKey === "lighting"
            || (window.sectionKey === "command" && !!window.currentPage?.watchingHome))
    }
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
        if (automaticCamera) {
            VoiceController.core.setMonitorVolume(false)
            automaticCamera = false
        }
        const restoreFocus = previewKind === "observatory" ? observationFocus : null
        previewKind = ""
        if (restoreFocus) Qt.callLater(() => restoreFocus.forceActiveFocus())
        if (!previewWasFullscreen)
            showNormal()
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
        function onStatusChanged() { window.contentItem.Accessible.announce(VoiceController.stateLabel, Accessible.Polite) }
    }
    Connections {
        target: VoiceController.core
        function onConnectionChanged() { window.contentItem.Accessible.announce(VoiceController.core.connectionStatus, Accessible.Polite) }
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 5
        spacing: 8
        enabled: window.previewKind === "" && !window.mediaExpanded
        visible: enabled && !window.clockMode
        ConsoleHeader {
            Layout.fillWidth: true
            core: VoiceController.core
            brandWidth: window.width < 720 ? 78 : Math.max(190,Math.min(275,window.width*0.2))
            section: (navigation.group?.label || window.sections[window.sectionIndex].label).toUpperCase()
            onSearchRequested: window.openSearch()
            onSettingsRequested: { window.displaySettingsFocus=false; if (window.sectionKey !== "settings") window.route("settings") }
            onDisplayRequested: {
                if (window.sectionKey !== "settings") window.route("settings")
                window.displaySettingsFocus = true
                if (window.currentPage) window.currentPage.selection = 10
            }
            onAssistantRequested: compactAi.open()
            onHomeRequested: window.route("command")
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            NavigationRail {
                Layout.fillHeight: true
                Layout.preferredWidth: window.width < 720 ? 72 : Math.max(190,Math.min(275,window.width*0.2))
                compact: window.width < 720
                currentIndex: navigation.groupIndex
                sections: navigation.groups
                onNavigate: index => {
                    const destination = navigation.groups[index]?.routes[0]
                    if (destination) window.route(destination)
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 6
                RowLayout {
                    visible: navigation.secondary.length > 1 && window.sectionKey !== "cinema"
                    spacing: Theme.small
                    Repeater {
                        model: navigation.secondary
                        delegate: TerminalButton {
                            required property var modelData
                            text: modelData.label
                            glyphName: modelData.icon
                            selected: window.sectionKey === modelData.key
                            onClicked: if (!selected) window.route(modelData.key)
                        }
                    }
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
        }
    }

    Loader {
        anchors.fill: parent
        active: window.previewKind !== ""
        sourceComponent: window.previewKind === "observatory" ? observationPage : window.previewKind === "camera" ? cameraPreview : previewPage
    }

    Loader {
        anchors.fill: parent
        active: window.mediaExpanded
        sourceComponent: Component { UnifiedPlayer { media: VoiceController.media; core: VoiceController.core; onClosed: window.mediaExpanded = false } }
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
    Rectangle {
        anchors.fill: parent
        z: 90
        visible: window.clockMode
        color: "black"
        property int shift: 0
        id: clockSurface
        Timer { interval: 180000; repeat: true; running: clockSurface.visible && display.retention
            onTriggered: clockSurface.shift = (clockSurface.shift + 1) % 8 }
        Column {
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: display.retention ? [0, 8, 11, 8, 0, -8, -11, -8][clockSurface.shift] : 0
            anchors.verticalCenterOffset: display.retention ? [0, 6, 0, -6, -9, -6, 0, 6][clockSurface.shift] : 0
            spacing: Theme.small
            width: Math.max(1, clockSurface.width - 50)
            property real tone: display.extraDim ? 0.44 : 0.78
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "A S T R A"
                font.family: Theme.display; font.pixelSize: 20; color: Theme.muted; opacity: parent.tone * 0.72 }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: tabletStatus.timeText
                font.family: Theme.display; font.pixelSize: Math.min(clockSurface.width * 0.20, clockSurface.height * 0.34)
                fontSizeMode: Text.Fit; minimumPixelSize: 42; color: Theme.text; opacity: parent.tone }
            Text { anchors.horizontalCenter: parent.horizontalCenter; visible: display.clockShowDate; text: tabletStatus.dateText
                font.family: Theme.sans; font.pixelSize: 28; color: Theme.muted; opacity: parent.tone }
            Text { anchors.horizontalCenter: parent.horizontalCenter; visible: display.showBattery && tabletStatus.batteryPercent >= 0
                text: (tabletStatus.charging ? "⚡ " : "") + tabletStatus.batteryPercent + "%"
                Accessible.name: qsTr("Battery %1 percent, %2").arg(tabletStatus.batteryPercent)
                    .arg(tabletStatus.charging ? qsTr("charging") : qsTr("not charging"))
                font.family: Theme.sans; font.pixelSize: 19; color: Theme.muted; opacity: parent.tone }
        }
        AbstractButton {
            anchors.fill: parent
            Accessible.name: "Exit Clock Mode"
            onClicked: window.leaveClock()
        }
    }
    Shortcut { sequence: "Escape"; enabled: window.clockMode; onActivated: window.leaveClock() }
    CaptureOverlay { assistant: VoiceController }
    HandsFreeOverlay { onRecommendationsRequested: compactAi.open() }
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
        title: "Timer due"
        property var dueTimers: VoiceController.core.timers ? VoiceController.core.timers.filter(timer => timer.state === "due") : []
        onDueTimersChanged: { if(dueTimers.length > 0) open(); else close() }
        standardButtons: Dialog.Ok
        TerminalText { width: Math.min(window.width-100,450); text: timerAlert.dueTimers.map(timer => timer.label).join("\n"); wrapMode: Text.Wrap }
        onAccepted: timerAlert.dueTimers.forEach(timer => VoiceController.core.refreshTimers(timer.id))
    }

    Component { id: commandPage; CommandScreen { onEditRequested: commandEditor.open(); onNavigate: section => window.route(section); onExpandRequested: window.mediaExpanded = true } }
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
    Component { id: lightingPage; LightingScreen {} }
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
            LiveCameraView {
                anchors.fill: parent
                initialEntity: window.liveCameraEntity
                initialName: window.liveCameraName
                automaticMonitor: window.automaticCamera
                onLiveAudioChanged: if (automaticMonitor) VoiceController.core.setMonitorVolume(liveAudio)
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
