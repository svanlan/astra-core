pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra
Item {
    id: screen
    required property bool fullscreen
    required property var displayPrefs
    property bool displayFocus: false
    signal clockRequested()
    onDisplayFocusChanged: if (displayFocus) selection = 10
    Component.onCompleted: if (displayFocus) selection = 10
    function resetNavigation() { selection = 0 }
    property bool voiceFocus: false
    property int selection: voiceFocus ? 4 : 0
    signal fullscreenRequested
    signal openTerminals
    signal customizeCommand
    readonly property var labels: [
        "General", "Connections", "Appearance", "Home Screen",
        "AI Core", "Media", "Audio", "Security",
        "Accessibility", "About", "Display"
    ]
    onVoiceFocusChanged: if (voiceFocus) selection = 4

    Core.Settings {
        id: generalPrefs
        category: "General"
        property string startupSection: "command"
        property bool clock24h: false
        property bool kioskLock: false
    }
    Core.Settings {
        id: appearanceExtras
        category: "AppearanceExtras"
        property bool nightRedShift: false
        property bool compactDensity: false
        property bool highContrastBorders: false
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
    Core.Settings {
        id: homeWidgetPrefs
        category: "HomeWidget"
        property string slot0: ""
        property string slot1: ""
        property string slot2: ""
        property string slot3: ""
    }

    RowLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 10
        Panel {
            Layout.preferredWidth: screen.width < 650 ? 145 : 250
            Layout.fillHeight: true; padding: 6
            ScrollView {
                anchors.fill: parent; contentWidth: availableWidth; clip: true
                ColumnLayout {
                    width: parent.availableWidth; spacing: 4
                    Repeater {
                        model: screen.labels
                        delegate: TerminalButton {
                            required property string modelData
                            required property int index
                            objectName: "settingsSection_" + index
                            Layout.fillWidth: true; Layout.minimumWidth: 0
                            text: modelData
                            glyphName: ["settings","signal","orbit","home","voice","media","audio","camera","settings","devices","settings"][index]
                            alignLeft: true; subtle: true; selected: screen.selection === index
                            onClicked: screen.selection = index
                        }
                    }
                }
            }
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: availableWidth
            contentHeight: settingsBody.implicitHeight
            clip: true
            ColumnLayout {
                id: settingsBody
                width: scroll.availableWidth
                spacing: 10
                TerminalText { text: screen.labels[screen.selection]; font.pixelSize: 24; Layout.bottomMargin: 6 }
                Loader {
                    id: settingsPage
                    Layout.fillWidth: true
                    sourceComponent: [
                        generalPage, connectionsPage, appearancePage, dashboardPage,
                        aiPage, mediaPage, audioPage, securityPage,
                        accessibilityPage, aboutPage, displayPage
                    ][screen.selection]
                }
            }
        }
    }

    Component {
        id: generalPage
        Panel {
            id: genPanel
            property string cacheStatus: ""
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                GridLayout {
                    Layout.fillWidth: true
                    columns: screen.width >= 700 ? 2 : 1
                    columnSpacing: 20; rowSpacing: 16
                    TerminalText { text: "Terminal name" }
                    TerminalField { Layout.fillWidth: true; readOnly: true; text: VoiceController.core.terminalName; Accessible.name: "Current terminal name" }
                    TerminalText { text: "Assigned room" }
                    TerminalField {
                        Layout.fillWidth: true
                        maximumLength: 60
                        Accessible.name: "Assigned room"
                        placeholderText: "Optional room"
                        readonly property string terminal: VoiceController.core.terminalId || "local"
                        text: DashboardRegistry.settings(terminal).room || ""
                        onEditingFinished: DashboardRegistry.update(terminal, "room", text.trim())
                    }
                    TerminalText { text: "Terminal profile" }
                    TerminalField { Layout.fillWidth: true; readOnly: true; text: VoiceController.core.profile; Accessible.name: "Current terminal profile" }
                    TerminalText { text: "Startup screen" }
                    TerminalSelect {
                        Layout.fillWidth: true
                        readonly property var keys: ["command", "voice", "cameras", "cinema", "downloads", "lighting", "audio"]
                        model: ["Command", "Assistant", "Security / Cameras", "Cinema", "Downloads", "Lighting", "Audio"]
                        currentIndex: Math.max(0, keys.indexOf(generalPrefs.startupSection))
                        Accessible.name: "Startup screen"
                        onActivated: index => generalPrefs.startupSection = keys[index]
                    }
                }
                ToggleRow { Layout.fillWidth: true; text: "Fullscreen"; checked: screen.fullscreen; onToggled: screen.fullscreenRequested() }
                ToggleRow { Layout.fillWidth: true; text: "24-hour clock format"; checked: generalPrefs.clock24h; onToggled: generalPrefs.clock24h = checked }
                ToggleRow { Layout.fillWidth: true; text: "Kiosk lock (protect terminal settings)"; checked: generalPrefs.kioskLock; onToggled: generalPrefs.kioskLock = checked }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.small
                    TerminalButton { text: "Edit terminal name or connection"; onClicked: screen.selection = 1 }
                    TerminalButton {
                        text: "Clear local caches"
                        subtle: true
                        onClicked: genPanel.cacheStatus = VoiceController.core.clearLocalCaches()
                    }
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: genPanel.cacheStatus !== ""
                    text: genPanel.cacheStatus
                    color: Theme.cyan
                    wrapMode: Text.Wrap
                }
            }
        }
    }

    Component { id: displayPage; DisplaySettings { prefs: screen.displayPrefs; onStartClock: screen.clockRequested() } }
    Component { id: connectionsPage; CoreSettings {} }
    Component { id: aiPage; AiSettings {} }
    Component { id: audioPage; VoicePreferences {} }

    Component {
        id: appearancePage
        Panel {
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                ToggleRow { Layout.fillWidth: true; text: "Panel edge details"; checked: AppearanceSettings.decorations; onToggled: AppearanceSettings.decorations = checked }
                ToggleRow { Layout.fillWidth: true; text: "Compact card density"; checked: appearanceExtras.compactDensity; onToggled: appearanceExtras.compactDensity = checked }
                ToggleRow { Layout.fillWidth: true; text: "High-contrast panel borders"; checked: appearanceExtras.highContrastBorders; onToggled: appearanceExtras.highContrastBorders = checked }
                ToggleRow { Layout.fillWidth: true; text: "Night-vision red shift (bedside mode)"; checked: appearanceExtras.nightRedShift; onToggled: appearanceExtras.nightRedShift = checked }
                TerminalText { Layout.fillWidth: true; text: "Black / graphite surfaces, amber controls, cyan signals."; wrapMode: Text.Wrap; color: Theme.muted }
            }
        }
    }

    Component {
        id: accessibilityPage
        Panel {
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                ToggleRow { Layout.fillWidth: true; objectName: "reducedMotion"; text: "Reduced motion"; checked: AppearanceSettings.reducedMotion; onToggled: AppearanceSettings.reducedMotion = checked }
                ToggleRow { Layout.fillWidth: true; text: "Larger text and controls"; checked: AppearanceSettings.largeText; onToggled: AppearanceSettings.largeText = checked }
                TerminalText { Layout.fillWidth: true; text: AppearanceSettings.systemReducedMotion ? "System animations are disabled." : "System animations are available."; color: Theme.muted; wrapMode: Text.Wrap }
            }
        }
    }

    Component {
        id: dashboardPage
        Panel {
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                TerminalText { text: "Featured Card" }
                TerminalSelect {
                    Layout.fillWidth: true
                    Accessible.name: "Featured Card"
                    readonly property var modes: ["plex", "camera", "home"]
                    model: ["Plex Continue Watching", "Tapo Camera", "Home Overview"]
                    currentIndex: Math.max(0, modes.indexOf(VoiceController.core.featuredMode))
                    onActivated: index => {
                        VoiceController.core.featuredMode = modes[index]
                        if (index === 1) VoiceController.core.refreshCameras()
                    }
                    Component.onCompleted: if (currentIndex === 1) VoiceController.core.refreshCameras()
                }
                TerminalSelect {
                    Layout.fillWidth: true
                    visible: VoiceController.core.featuredMode === "camera"
                    Accessible.name: "Featured camera"
                    readonly property var cameras: VoiceController.core.cameras?.cameras || []
                    model: ["Choose a camera"].concat(cameras.map(camera => camera.name))
                    currentIndex: cameras.findIndex(camera => camera.id === VoiceController.core.homeCamera) + 1
                    onActivated: index => VoiceController.core.homeCamera = index ? cameras[index - 1].id : ""
                }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                TerminalText { micro: true; text: "HOME WIDGET ROOM SWITCHES (UP TO 4)" }
                Repeater {
                    model: 4
                    delegate: TerminalSelect {
                        required property int index
                        Layout.fillWidth: true
                        readonly property var areas: VoiceController.core.home?.areas || []
                        readonly property string currentSlot: [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3][index]
                        model: ["Switch " + (index + 1) + " · Auto"].concat(areas.map(area => "Switch " + (index + 1) + " · " + area.name))
                        currentIndex: Math.max(0, areas.findIndex(area => (area.id || "__unassigned") === currentSlot) + 1)
                        Accessible.name: "Home widget switch " + (index + 1)
                        Component.onCompleted: if (!areas.length && VoiceController.core.connected) VoiceController.core.refreshHome()
                        onActivated: idx => {
                            const val = idx > 0 ? (areas[idx - 1].id || "__unassigned") : ""
                            if (index === 0) homeWidgetPrefs.slot0 = val
                            else if (index === 1) homeWidgetPrefs.slot1 = val
                            else if (index === 2) homeWidgetPrefs.slot2 = val
                            else homeWidgetPrefs.slot3 = val
                        }
                    }
                }
                TerminalButton { text: "Customize COMMAND"; onClicked: screen.customizeCommand() }
            }
        }
    }

    Component {
        id: securityPage
        Panel {
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                TerminalText { micro: true; text: "SECURITY GRID" }
                TerminalSelect {
                    Layout.fillWidth: true
                    readonly property var intervals: [0, 5, 15, 30, 60]
                    model: ["Snapshot refresh · Off", "Snapshot refresh · 5s", "Snapshot refresh · 15s", "Snapshot refresh · 30s", "Snapshot refresh · 60s"]
                    currentIndex: Math.max(0, intervals.indexOf(securityPrefs.snapshotRefreshSeconds))
                    Accessible.name: "Camera snapshot refresh interval"
                    onActivated: index => securityPrefs.snapshotRefreshSeconds = intervals[index]
                }
                TerminalSelect {
                    Layout.fillWidth: true
                    readonly property var cols: [0, 3, 2, 1]
                    model: ["Grid layout · Auto", "Grid layout · 3 columns", "Grid layout · 2 columns", "Grid layout · 1 column"]
                    currentIndex: Math.max(0, cols.indexOf(securityPrefs.gridColumns))
                    Accessible.name: "Security grid columns"
                    onActivated: index => securityPrefs.gridColumns = cols[index]
                }
                ToggleRow { Layout.fillWidth: true; text: "Mute live audio by default"; checked: securityPrefs.startMuted; onToggled: securityPrefs.startMuted = checked }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                TerminalText { micro: true; text: "SOUND MONITORING" }
                TerminalSelect {
                    id: monitorPicker
                    Layout.fillWidth: true
                    Accessible.name: "Monitored camera"
                    readonly property var cameras: (VoiceController.core.cameras?.cameras || []).filter(camera => camera.sound)
                    model: ["Choose a camera"].concat(cameras.map(camera => camera.name))
                    currentIndex: cameras.findIndex(camera => camera.id === VoiceController.core.monitoredCamera) + 1
                    onActivated: index => VoiceController.core.monitoredCamera = index ? cameras[index - 1].id : ""
                    Component.onCompleted: VoiceController.core.refreshCameras()
                }
                ToggleRow {
                    Layout.fillWidth: true
                    enabled: !!VoiceController.core.monitoredCamera
                    text: "Enable Sound Monitoring"
                    checked: VoiceController.core.cameraMonitoring
                    onToggled: VoiceController.core.cameraMonitoring = checked
                }
                ToggleRow { Layout.fillWidth: true; text: "Wake Clock Mode on sound alert"; checked: securityPrefs.wakeClockOnSound; onToggled: securityPrefs.wakeClockOnSound = checked }
                ToggleRow { Layout.fillWidth: true; text: "Auto-open live view on sound alert"; checked: securityPrefs.autoOpenOnSound; onToggled: securityPrefs.autoOpenOnSound = checked }
                TerminalText { text: VoiceController.core.cameraMonitoringStatus; micro: true; color: Theme.muted }
            }
        }
    }

    Component {
        id: mediaPage
        Panel {
            id: mediaPanel
            readonly property var core: VoiceController.core
            property string plexStatus: "Checking Plex connection…"
            property string maStatus: "Checking Music Assistant…"
            property string cacheMessage: ""
            function refreshPlex() {
                plexStatus = core.connected ? "Checking Plex connection…" : "ASTRA Core offline"
                maStatus = core.connected ? "Checking Music Assistant…" : "ASTRA Core offline"
                if (core.connected) {
                    core.fetchCinema("/v1/media/plex")
                    core.fetchMusicStatus()
                }
            }
            Component.onCompleted: refreshPlex()
            Connections {
                target: mediaPanel.core
                ignoreUnknownSignals: true
                function onConnectionChanged() { mediaPanel.refreshPlex() }
                function onCinemaPageReady(path, data) {
                    if (path !== "/v1/media/plex") return
                    mediaPanel.plexStatus = data.status === "connected" ? "Plex · Connected"
                        : data.message || "Plex connection unavailable"
                }
                function onMusicStatusReady(data) {
                    const count = (data?.players || []).length
                    mediaPanel.maStatus = data?.status === "connected"
                        ? ("Music Assistant · Connected (" + count + " speakers)")
                        : (data?.message || "Music Assistant unavailable")
                }
            }
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { Layout.fillWidth: true; text: mediaPanel.plexStatus + "\n" + mediaPanel.maStatus; wrapMode: Text.Wrap }
                    IconControl { glyphName: "refresh"; Accessible.name: "Refresh media status"; onClicked: mediaPanel.refreshPlex() }
                }
                TerminalText { micro: true; text: "PLAYBACK QUALITY & SUBTITLES" }
                TerminalSelect {
                    Layout.fillWidth: true
                    readonly property var qualities: ["original", "1080p", "720p", "480p"]
                    model: ["Original (Direct Play)", "1080p cap", "720p cap", "480p cap"]
                    currentIndex: Math.max(0, qualities.indexOf(mediaPrefs.quality))
                    Accessible.name: "Plex playback quality"
                    onActivated: index => mediaPrefs.quality = qualities[index]
                }
                TerminalSelect {
                    Layout.fillWidth: true
                    readonly property var subs: ["off", "forced", "always"]
                    model: ["Subtitles · Off", "Subtitles · Forced only", "Subtitles · Always"]
                    currentIndex: Math.max(0, subs.indexOf(mediaPrefs.subtitles))
                    Accessible.name: "Default subtitles"
                    onActivated: index => mediaPrefs.subtitles = subs[index]
                }
                ToggleRow { Layout.fillWidth: true; text: "Auto-play next episode"; checked: mediaPrefs.autoNext; onToggled: mediaPrefs.autoNext = checked }
                ToggleRow { Layout.fillWidth: true; text: "Show persistent Media Dock"; checked: mediaPrefs.showDock; onToggled: mediaPrefs.showDock = checked }
                ToggleRow { Layout.fillWidth: true; text: "Pause playback on camera sound alert"; checked: mediaPrefs.pauseOnAlert; onToggled: mediaPrefs.pauseOnAlert = checked }
                TerminalButton {
                    text: "Clear Cinema & Observatory image cache"
                    subtle: true
                    onClicked: mediaPanel.cacheMessage = mediaPanel.core.clearLocalCaches()
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: mediaPanel.cacheMessage !== ""
                    text: mediaPanel.cacheMessage
                    color: Theme.cyan
                    wrapMode: Text.Wrap
                }
            }
        }
    }

    Component {
        id: aboutPage
        Panel {
            ColumnLayout {
                anchors.fill: parent; spacing: 12
                TerminalText { text: "ASTRA " + (Qt.application.version || "0.8.5") }
                TerminalText { Layout.fillWidth: true; text: "Interface font / Rajdhani · SIL Open Font License 1.1"; wrapMode: Text.Wrap; color: Theme.muted }
                TerminalButton { text: "Font license"; onClicked: Qt.openUrlExternally("https://github.com/google/fonts/blob/main/ofl/rajdhani/OFL.txt") }
                TerminalText { Layout.fillWidth: true; text: "Terminal / " + VoiceController.core.terminalId; technical: true; wrapMode: Text.Wrap }
                TerminalText { Layout.fillWidth: true; text: "Core / " + (VoiceController.core.address || "Not configured") + "  ·  " + VoiceController.core.connectionStatus; wrapMode: Text.Wrap }
                TerminalText {
                    Layout.fillWidth: true
                    micro: true
                    color: Theme.cyan
                    text: "Battery / " + (tabletStatus.batteryPercent >= 0 ? tabletStatus.batteryPercent + "%" + (tabletStatus.charging ? " charging" : "") : "N/A")
                        + "  ·  Thermal / " + tabletStatus.thermalStatus
                }
                TerminalButton { text: "Terminal details"; onClicked: screen.openTerminals() }
                ToggleRow { Layout.fillWidth: true; text: "Show audio diagnostics"; checked: MockState.showDiagnostics; onToggled: MockState.showDiagnostics = checked }
                TerminalText {
                    Layout.fillWidth: true
                    visible: MockState.showDiagnostics
                    text: "Microphone / " + VoiceController.permissionLabel + "\nInput / " + VoiceController.selectedDevice + "\nFormat / " + VoiceController.audioFormat
                    wrapMode: Text.Wrap
                    color: Theme.muted
                }
            }
        }
    }
}
