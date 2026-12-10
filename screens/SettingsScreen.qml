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
    signal clockDestinationRequested()
    signal relayRequested()
    signal cortexRequested()
    onDisplayFocusChanged: if (displayFocus) selection = 10
    Component.onCompleted: if (displayFocus) selection = 10
    function resetNavigation() { selection = 2 }
    property bool voiceFocus: false
    property int selection: voiceFocus ? 6 : 2
    signal fullscreenRequested
    signal openTerminals
    signal customizeCommand
    readonly property var labels: [
        "General", "Connections", "Appearance", "Home Screen",
        "AI Core", "Media", "Voice / ECHO", "SENTINEL",
        "Accessibility", "About", "Display & Ambient", "Audio Outputs", "Clock", "RELAY", "CORTEX"
    ]
    readonly property var categories: [
        { name: "Appearance", icon: "orbit", pages: [2] },
        { name: "Home Screen", icon: "home", pages: [3] },
        { name: "Display & Ambient", icon: "clock", pages: [10] },
        { name: "Accessibility", icon: "settings", pages: [8] },
        { name: "Voice / ECHO", icon: "voice", pages: [6, 4] },
        { name: "Audio & Media", icon: "audio", pages: [11, 5] },
        { name: "Clock", icon: "clock", pages: [12] },
        { name: "RELAY", icon: "signal", pages: [13] },
        { name: "CORTEX", icon: "devices", pages: [14] },
        { name: "SENTINEL", icon: "camera", pages: [7] },
        { name: "System", icon: "settings", pages: [0, 1, 9] }
    ]
    readonly property var currentCategory: categories.find(group => group.pages.includes(selection)) || categories[0]
    onVoiceFocusChanged: if (voiceFocus) selection = 6

    Core.Settings {
        id: generalPrefs
        category: "General"
        property string startupSection: "command"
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

    // Continuous HORIZON atmospheric backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.bgTop }
            GradientStop { position: 1.0; color: Theme.bgBottom }
        }
    }

    RowLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 18
        Rectangle {
            Layout.preferredWidth: screen.width < 650 ? 155 : 262
            Layout.fillHeight: true
            radius: 18
            color: Qt.rgba(1, 1, 1, 0.025)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10

                // Branded ASTRA SETTINGS header
                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    Layout.bottomMargin: 4
                    spacing: 12
                    AstraOrb { Layout.preferredWidth: 38; Layout.preferredHeight: 38; state: "idle" }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        TerminalText { text: "ASTRA SETTINGS"; font.family: Theme.display; font.pixelSize: 16; font.letterSpacing: 1.8; font.weight: Font.DemiBold }
                        TerminalText { text: "HORIZON CONFIGURATION"; font.pixelSize: 10; font.letterSpacing: 1.2; color: Theme.muted }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth
                    clip: true
                    ColumnLayout {
                        width: parent.availableWidth; spacing: 4
                        Repeater {
                            model: screen.categories
                            delegate: TerminalButton {
                                required property var modelData
                                required property int index
                                objectName: "settingsSection_" + index
                                Layout.fillWidth: true; Layout.minimumWidth: 0
                                text: modelData.name
                                glyphName: modelData.icon
                                alignLeft: true; subtle: true; selected: modelData.pages.includes(screen.selection)
                                onClicked: screen.selection = modelData.pages[0]
                            }
                        }
                    }
                }
            }
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: availableWidth
            contentHeight: settingsBody.implicitHeight + 16
            clip: true
            ColumnLayout {
                id: settingsBody
                width: scroll.availableWidth
                spacing: 14
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        TerminalText {
                            text: screen.labels[screen.selection].toUpperCase()
                            font.family: Theme.display
                            font.pixelSize: 24
                            font.weight: Font.Light
                            font.letterSpacing: 2.4
                        }
                        TerminalText {
                            text: "Configure ASTRA HORIZON behavior, appearance, and terminal preferences."
                            font.pixelSize: 13
                            color: Theme.muted
                        }
                    }
                    Flow {
                        spacing: 6
                        Repeater { model: screen.currentCategory.pages; delegate: TerminalButton {
                            required property int modelData
                            text: screen.labels[modelData]; selected: screen.selection === modelData
                            visible: screen.currentCategory.pages.length > 1
                            onClicked: screen.selection = modelData
                        } }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }
                Loader {
                    id: settingsPage
                    Layout.fillWidth: true
                    sourceComponent: [
                        generalPage, connectionsPage, appearancePage, dashboardPage,
                        aiPage, mediaPage, audioPage, securityPage,
                        accessibilityPage, aboutPage, displayPage, outputsPage, clockSettingsPage, relaySettingsPage, cortexSettingsPage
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
                        readonly property var keys: ["command", "voice", "cameras", "cinema", "downloads", "lighting", "audio", "clock"]
                        model: ["Command", "Assistant", "Security / Cameras", "Cinema", "Downloads", "Lighting", "Audio", "Clock"]
                        currentIndex: Math.max(0, keys.indexOf(generalPrefs.startupSection))
                        Accessible.name: "Startup screen"
                        onActivated: index => generalPrefs.startupSection = keys[index]
                    }
                }
                ToggleRow { Layout.fillWidth: true; text: "Fullscreen"; checked: screen.fullscreen; onToggled: screen.fullscreenRequested() }
                ToggleRow { Layout.fillWidth: true; text: "24-hour clock format"; checked: ClockPreferences.clock24h; onToggled: ClockPreferences.clock24h = checked }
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
                anchors.fill: parent; spacing: 14
                TerminalText { text: "HORIZON THEME"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
                GridLayout {
                    Layout.fillWidth: true
                    columns: screen.width >= 960 ? 4 : 2
                    columnSpacing: 12
                    rowSpacing: 12
                    Repeater {
                        model: [
                            { key: "obsidian", label: "Horizon Obsidian", sub: "Arctic Navy · Glacier Cyan", top: "#091826", mid: "#0C2D42", glow: "#7CE2F7" },
                            { key: "amber", label: "Starship Amber", sub: "Bronze · Blazing Amber", top: "#1C0E05", mid: "#4A2509", glow: "#FFB347" },
                            { key: "midnight", label: "Midnight Minimal", sub: "Void Indigo · Nebula Violet", top: "#0E0720", mid: "#2A1254", glow: "#C084FC" },
                            { key: "daylight", label: "High-Contrast Daylight", sub: "Bright Alabaster · Cobalt", top: "#E2ECF7", mid: "#B8D0EC", glow: "#0052CC" },
                            { key: "emerald", label: "Matrix Phosphor", sub: "Terminal Jade · Emerald", top: "#03140B", mid: "#0B3B22", glow: "#34F5A4" },
                            { key: "crimson", label: "Red Alert", sub: "Tactical Stealth · Crimson", top: "#1C060B", mid: "#4A0F1D", glow: "#FF4D6D" },
                            { key: "synthwave", label: "Outrun 1984", sub: "Retro Plum · Neon Magenta", top: "#15062B", mid: "#3E0E66", glow: "#FF2E97" },
                            { key: "nordic", label: "Arctic Frost", sub: "Glacier Slate · Aurora Mint", top: "#182636", mid: "#2B4560", glow: "#6EE7B7" }
                        ]
                        delegate: Rectangle {
                            id: themeCard
                            required property var modelData
                            readonly property bool active: Theme.preset === modelData.key
                            objectName: "themePreset_" + modelData.key
                            Layout.fillWidth: true
                            Layout.preferredHeight: 132
                            radius: 14
                            clip: true
                            color: Qt.rgba(1, 1, 1, 0.03)
                            border.width: active ? 2 : 1
                            border.color: active ? Theme.cyan : Qt.rgba(1, 1, 1, 0.10)

                            ColumnLayout {
                                anchors.fill: parent
                                spacing: 0

                                // Atmospheric horizon preview strip
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 68
                                    clip: true
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: themeCard.modelData.top }
                                        GradientStop { position: 0.7; color: themeCard.modelData.mid }
                                        GradientStop { position: 1.0; color: "#050911" }
                                    }
                                    // Horizon glow arc
                                    Rectangle {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        anchors.bottom: parent.bottom
                                        anchors.bottomMargin: -18
                                        width: parent.width * 0.7
                                        height: 36
                                        radius: 18
                                        color: themeCard.modelData.glow
                                        opacity: 0.35
                                    }
                                    // Checkmark badge on active theme
                                    Rectangle {
                                        visible: themeCard.active
                                        anchors.top: parent.top
                                        anchors.right: parent.right
                                        anchors.margins: 8
                                        width: 24; height: 24; radius: 12
                                        color: Theme.cyan
                                        Text { anchors.centerIn: parent; text: "✓"; font.pixelSize: 13; font.weight: Font.Bold; color: "#050A12" }
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.margins: 10
                                    spacing: 2
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: themeCard.modelData.label
                                        font.pixelSize: 14
                                        font.weight: Font.DemiBold
                                        color: themeCard.active ? Theme.cyan : Theme.text
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: themeCard.modelData.sub
                                        font.pixelSize: 11
                                        color: Theme.muted
                                        elide: Text.ElideRight
                                    }
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: Theme.preset = themeCard.modelData.key
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: themeCard.modelData.label + (themeCard.active ? " (Selected)" : "")
                        }
                    }
                }
                TerminalText { text: "AMBIENT ART CLOCK ARTWORK"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted; Layout.topMargin: 6 }
                Flow {
                    Layout.fillWidth: true; spacing: 8
                    Repeater {
                        model: Theme.ambientThemes
                        delegate: TerminalButton {
                            required property var modelData
                            objectName: "ambientTheme_" + modelData.key
                            text: modelData.label
                            selected: Theme.ambientTheme === modelData.key
                            onClicked: Theme.ambientTheme = modelData.key
                        }
                    }
                }
                TerminalButton { text: "Preview Ambient Art Clock"; onClicked: screen.clockRequested() }
                ToggleRow { Layout.fillWidth: true; text: "Panel edge details"; checked: AppearanceSettings.decorations; onToggled: AppearanceSettings.decorations = checked }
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
                anchors.fill: parent; spacing: 14
                TerminalText { text: "HORIZON HOME LAYOUT"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
                GridLayout {
                    Layout.fillWidth: true
                    columns: screen.width >= 960 ? 4 : 2
                    columnSpacing: 12
                    rowSpacing: 12
                    Repeater {
                        model: [
                            { key: "intelligence", label: "Intelligence", sub: "ASTRA orb · Media · Rooms", accent: Theme.cyan },
                            { key: "guardian", label: "Guardian", sub: "Live 16:9 camera · RELAY", accent: Theme.accent },
                            { key: "entertainment", label: "Entertainment", sub: "Audio hero · Timers · Rooms", accent: Theme.violet },
                            { key: "surveillance", label: "Surveillance", sub: "2×2 multi-camera grid", accent: Theme.cyan }
                        ]
                        delegate: Rectangle {
                            id: layCard
                            required property var modelData
                            readonly property bool active: Theme.homeLayout === modelData.key
                            objectName: "homeLayout_" + modelData.key
                            Layout.fillWidth: true
                            Layout.preferredHeight: 98
                            radius: 14
                            color: active ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.12) : Qt.rgba(1, 1, 1, 0.03)
                            border.width: active ? 2 : 1
                            border.color: active ? Theme.cyan : Qt.rgba(1, 1, 1, 0.10)

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true
                                    Rectangle { width: 10; height: 10; radius: 5; color: layCard.modelData.accent }
                                    Item { Layout.fillWidth: true }
                                    Rectangle {
                                        visible: layCard.active
                                        width: 22; height: 22; radius: 11; color: Theme.cyan
                                        Text { anchors.centerIn: parent; text: "✓"; font.pixelSize: 12; font.weight: Font.Bold; color: "#050A12" }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                                TerminalText { Layout.fillWidth: true; text: layCard.modelData.label; font.pixelSize: 15; font.weight: Font.DemiBold; color: layCard.active ? Theme.cyan : Theme.text; elide: Text.ElideRight }
                                TerminalText { Layout.fillWidth: true; text: layCard.modelData.sub; font.pixelSize: 11; color: Theme.muted; elide: Text.ElideRight }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: Theme.homeLayout = layCard.modelData.key }
                            Accessible.role: Accessible.Button; Accessible.name: layCard.modelData.label + " Home layout"
                        }
                    }
                }
                TerminalText { text: "Featured Camera (Independent of SENTINEL Armed Camera)"; font.pixelSize: 18 }
                TerminalSelect {
                    Layout.fillWidth: true
                    Accessible.name: "Featured camera"
                    readonly property var cameras: VoiceController.core.cameras?.cameras || []
                    model: ["Auto (First Available)"].concat(cameras.map(camera => camera.name))
                    currentIndex: cameras.findIndex(camera => camera.id === VoiceController.core.homeCamera) + 1
                    Component.onCompleted: if (!cameras.length && VoiceController.core.connected) VoiceController.core.refreshCameras()
                    onActivated: index => VoiceController.core.homeCamera = index ? cameras[index - 1].id : ""
                }
                TerminalText { text: "Home Camera Display Mode"; font.pixelSize: 18 }
                Flow {
                    Layout.fillWidth: true; spacing: 8
                    TerminalButton {
                        text: "Live Video (HLS)"
                        selected: Theme.homeCameraMode === "live"
                        onClicked: Theme.homeCameraMode = "live"
                    }
                    TerminalButton {
                        text: "Snapshot Refresh (Low Power)"
                        selected: Theme.homeCameraMode === "snapshot"
                        onClicked: Theme.homeCameraMode = "snapshot"
                    }
                }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                TerminalText { micro: true; text: "VISIBLE HOUSEHOLD INFORMATION" }
                ToggleRow { Layout.fillWidth: true; text: "Show room lighting controls"; checked: Theme.homeShowRooms; onToggled: Theme.homeShowRooms = checked }
                ToggleRow { Layout.fillWidth: true; text: "Show household briefing / now playing"; checked: Theme.homeShowBriefing; onToggled: Theme.homeShowBriefing = checked }
                ToggleRow { Layout.fillWidth: true; text: "Show pinned favorite shortcuts"; checked: Theme.homeShowFavorites; onToggled: Theme.homeShowFavorites = checked }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                TerminalText { micro: true; text: "HOME SCREEN LIGHTS & ROOMS (UP TO 4)" }
                TerminalText {
                    Layout.fillWidth: true
                    text: "Choose any combination of whole rooms or individual lights to control directly from Home."
                    font.pixelSize: 12; color: Theme.muted; wrapMode: Text.Wrap
                }
                Repeater {
                    model: 4
                    delegate: TerminalSelect {
                        id: homeSlotSelect
                        required property int index
                        Layout.fillWidth: true
                        readonly property var areas: VoiceController.core.home?.areas || []
                        readonly property var choices: {
                            const list = [{ label: "Slot " + (index + 1) + " · Auto", entry: null }]
                            for (const area of areas) {
                                list.push({ label: "Room · " + (area.name || "Unnamed Room"), entry: { type: "area", id: area.id || "__unassigned" } })
                                for (const l of (area.lights || [])) {
                                    if (l.entity_id) {
                                        list.push({ label: "Light · " + (l.name || l.entity_id) + (area.name ? (" (" + area.name + ")") : ""), entry: { type: "light", entity_id: l.entity_id } })
                                    }
                                }
                            }
                            return list
                        }
                        readonly property var pinnedList: {
                            try {
                                const arr = JSON.parse(Theme.homePinnedLightsJson || "[]")
                                return Array.isArray(arr) ? arr : []
                            } catch (e) { return [] }
                        }
                        model: choices.map(c => c.label)
                        currentIndex: {
                            const cur = pinnedList[index]
                            if (cur) {
                                const found = choices.findIndex(c => c.entry && c.entry.type === cur.type && (cur.type === "light" ? c.entry.entity_id === cur.entity_id : c.entry.id === cur.id))
                                if (found >= 0) return found
                            }
                            const legacySlot = [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3][index]
                            if (legacySlot) {
                                const found = choices.findIndex(c => c.entry && c.entry.type === "area" && c.entry.id === legacySlot)
                                if (found >= 0) return found
                            }
                            return 0
                        }
                        Accessible.name: "Home light or room slot " + (index + 1)
                        Component.onCompleted: if (!areas.length && VoiceController.core.connected) VoiceController.core.refreshHome()
                        onActivated: idx => {
                            const next = [pinnedList[0] || null, pinnedList[1] || null, pinnedList[2] || null, pinnedList[3] || null]
                            const picked = choices[idx]?.entry || null
                            next[index] = picked
                            Theme.homePinnedLightsJson = JSON.stringify(next)
                            const legacyVal = (picked && picked.type === "area") ? picked.id : ""
                            if (index === 0) homeWidgetPrefs.slot0 = legacyVal
                            else if (index === 1) homeWidgetPrefs.slot1 = legacyVal
                            else if (index === 2) homeWidgetPrefs.slot2 = legacyVal
                            else homeWidgetPrefs.slot3 = legacyVal
                        }
                    }
                }
                TerminalButton {
                    text: "Reset Home Lights to Auto"
                    subtle: true
                    onClicked: {
                        Theme.homePinnedLightsJson = "[]"
                        homeWidgetPrefs.slot0 = ""; homeWidgetPrefs.slot1 = ""; homeWidgetPrefs.slot2 = ""; homeWidgetPrefs.slot3 = ""
                    }
                }
                TerminalButton { text: "Customize Layout"; onClicked: screen.customizeCommand() }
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
                TerminalText { text: "Camera audio uses the current terminal volume. Volume and system mute stay under your control."; Layout.fillWidth: true; wrapMode: Text.WordWrap; micro: true; color: Theme.muted }
                TerminalText { text: VoiceController.core.cameraMonitoringStatus; micro: true; color: VoiceController.core.cameraMonitoringWarning ? Theme.warning : Theme.muted }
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
    Component {
        id: outputsPage
        Panel {
            implicitHeight: outputs.implicitHeight + 24
            ColumnLayout {
                id: outputs; anchors.fill:parent;spacing:12
                property int volume: VoiceController.core.currentAudioVolume()
                Timer {interval:1000;repeat:true;running:true;onTriggered:if(!systemVolume.pressed)outputs.volume=VoiceController.core.currentAudioVolume()}
                TerminalText {text:"Terminal media volume / "+outputs.volume+"%"}
                TerminalSlider {id:systemVolume;Layout.fillWidth:true;from:0;to:100;stepSize:1;value:outputs.volume;Accessible.name:"User-selected terminal media volume";onMoved:outputs.volume=VoiceController.core.setAudioVolume(value)}
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.muted;text:"Only this user-operated control changes media volume. Clock alerts use Android's alarm notification channel and retain the selected media volume."}
                TerminalText {text:"Speech playback level / "+VoiceController.speechVolume+"%"}
                TerminalSlider {Layout.fillWidth:true;from:0;to:100;stepSize:1;value:VoiceController.speechVolume;Accessible.name:"Speech playback level";onMoved:VoiceController.speechVolume=value}
                TerminalText {text:"Audio output device"}
                TerminalSelect {Layout.fillWidth:true;model:VoiceController.outputOptions;currentIndex:VoiceController.outputIndex;Accessible.name:"Audio output device";onActivated:index=>VoiceController.selectOutput(index)}
            }
        }
    }
    Component {
        id: clockSettingsPage
        Panel {
            implicitHeight: clockControls.implicitHeight+24
            ColumnLayout {
                id:clockControls;anchors.fill:parent;spacing:12
                ToggleRow {Layout.fillWidth:true;text:"24-hour time";checked:ClockPreferences.clock24h;onToggled:ClockPreferences.clock24h=checked}
                ToggleRow {Layout.fillWidth:true;text:"Clock completion alerts";checked:ClockPreferences.alertsEnabled;onToggled:ClockPreferences.alertsEnabled=checked}
                TerminalText {text:"Alarm snooze / "+ClockPreferences.snoozeMinutes+" minutes"}
                TerminalSlider {Layout.fillWidth:true;from:1;to:30;stepSize:1;value:ClockPreferences.snoozeMinutes;Accessible.name:"Alarm snooze minutes";onMoved:ClockPreferences.snoozeMinutes=value}
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;text:VoiceController.core.clockBackgroundStatus();color:Theme.muted}
                TerminalButton {text:"Android alarm / notification permissions";onClicked:VoiceController.core.requestClockPermission()}
                TerminalButton {text:"Open Clock";onClicked:screen.clockDestinationRequested()}
                ToggleRow {
                    Layout.fillWidth:true;text:"Clock widget on Home / COMMAND"
                    checked:DashboardRegistry.ordered(VoiceController.core.terminalId||"local").some(module=>module.key==="clock")
                    onToggled:{let id=VoiceController.core.terminalId||"local";let widgets=DashboardRegistry.ordered(id).map(module=>module.key).filter(key=>key!=="clock");if(checked)widgets.push("clock");DashboardRegistry.update(id,"widgets",widgets)}
                }
            }
        }
    }
    Component {
        id: relaySettingsPage
        Panel {
            implicitHeight: relayControls.implicitHeight+24
            ColumnLayout {
                id:relayControls;anchors.fill:parent;spacing:12
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;text:"Permissions, room assignment and quiet hours are managed in NEXUS → ASTRA Workspace → RELAY.";color:Theme.muted}
                TerminalText {text:"RELAY: "+(VoiceController.relay.state.settings?.enabled?"Enabled":"Disabled")}
                TerminalText {text:"Room: "+(VoiceController.relay.state.settings?.room||"Unassigned")}
                TerminalText {text:"Quiet hours: "+(VoiceController.relay.state.settings?.quiet_enabled?"Enabled":"Disabled")}
                Repeater {model:[{key:"conversation",label:"Conversation handoff"},{key:"content",label:"Displayed content"},{key:"playback",label:"Playback handoff"},{key:"intercom",label:"Push-to-talk intercom"},{key:"announcements",label:"Announcements"},{key:"shared_timers",label:"Shared timers"}];delegate:TerminalText {required property var modelData;text:modelData.label+": "+(VoiceController.relay.state.settings?.[modelData.key]?"Allowed":"Blocked")}}
                Repeater {model:VoiceController.relay.state.peers||[];delegate:TerminalText {required property var modelData;text:modelData.name+" · "+(modelData.online?"Online":"Offline")+(modelData.sentinel?" · SENTINEL active":"")}}
                TerminalButton {text:"Open RELAY";onClicked:screen.relayRequested()}
            }
        }
    }
    Component {
        id: cortexSettingsPage
        Panel {
            implicitHeight: cortexControls.implicitHeight+24
            Component.onCompleted:VoiceController.core.cortexRequest("state")
            ColumnLayout {
                id:cortexControls;anchors.fill:parent;spacing:12
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;text:"Plan permissions and operational authorization are managed in NEXUS → ASTRA Workspace → CORTEX. Task execution never bypasses SENTINEL or changes media volume.";color:Theme.muted}
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;text:"CORTEX: "+(VoiceController.core.cortexState.permissions?.enabled?"Enabled":"Disabled")}
                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;text:VoiceController.core.cortexState.error||("Saved routines: "+(VoiceController.core.cortexState.permissions?.routines?"Allowed":"Blocked")+" · Operational steps: "+(VoiceController.core.cortexState.permissions?.operations?"NEXUS authorization required":"Blocked"))}
                TerminalButton {text:"Open CORTEX tasks";onClicked:screen.cortexRequested()}
            }
        }
    }

}
