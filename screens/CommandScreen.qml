pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Reinvented 2051 Wall-Mounted Household Intelligence Home
// Four per-terminal configurable compositions:
//   1. "intelligence"  — ASTRA living presence focal stage, inline response, active media/timers, tactile room tiles & agenda
//   2. "guardian"      — Balanced 16:9 featured camera + ASTRA/Time/RELAY/Active activity + tactile room tiles & agenda
//   3. "entertainment" — Artwork-derived Now Playing audio hero, active timer rings, 2x2 warm room lighting & RELAY
//   4. "surveillance"  — 2x2 multi-camera monitoring (1 live primary HLS + 3 low-power snapshots) + RELAY & Clock header
Item {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool watchingHome: true
    property bool suppressed: false
    property var homeAgendaEvents: []
    // Optional test-only fixture preview URL (never populated in live production)
    property string fixtureCameraUrl: ""

    signal navigate(string section)
    signal openRelay
    signal expandRequested
    signal editRequested
    signal openCameraFullscreen(string entity, string name)

    Core.Settings {
        id: homeWidgetPrefs
        category: "HomeWidget"
        property string slot0: ""
        property string slot1: ""
        property string slot2: ""
        property string slot3: ""
    }

    property date now: new Date()
    Timer { interval: 1000; repeat: true; running: screen.visible; onTriggered: screen.now = new Date() }

    readonly property string layoutMode: Theme.homeLayout
    readonly property var areas: core.home?.areas || []
    readonly property var cameras: core.cameras?.cameras || []
    readonly property var activeTimers: (core.timers || []).filter(t => t.state === "running" || t.state === "paused" || t.state === "due")
    readonly property var relayPeers: assistant.relay?.state?.peers || []
    readonly property string relaySummary: {
        const online = relayPeers.filter(p => p.online && p.terminal_id !== core.terminalId)
        if (online.length > 0) return online.map(p => p.name || p.terminal_name || "Terminal").join(", ") + " ready"
        return "Instant room-to-room intercom"
    }
    readonly property bool hasMedia: !!(media.current && media.current.id && media.current.title)
    readonly property string latestResponse: {
        const h = assistant.history || []
        if (h.length > 0) return h[h.length - 1].response || ""
        return ""
    }
    readonly property string astraState: assistant.recording ? "listening"
                                       : assistant.stateLabel === "SPEAKING" ? "speaking"
                                       : assistant.busy ? "thinking"
                                       : !core.connected ? "offline"
                                       : "idle"

    // Pinned rooms respect existing HomeWidget slot0..slot3 preferences, falling back to first 4 areas
    readonly property var visibleAreas: {
        const slots = [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3].filter(s => s)
        if (slots.length > 0 && areas.length > 0) {
            const matched = slots.map(id => areas.find(a => (a.id || "__unassigned") === id)).filter(a => a)
            if (matched.length > 0) return matched.slice(0, 4)
        }
        return areas.slice(0, 4)
    }

    // Featured camera is independent of SENTINEL armed camera (core.monitoredCamera)
    readonly property var featuredCameraObj: {
        if (!cameras.length) return null
        if (core.homeCamera) {
            const match = cameras.find(c => c.id === core.homeCamera)
            if (match) return match
        }
        return cameras[0]
    }
    readonly property string featuredEntity: featuredCameraObj ? (featuredCameraObj.id || "") : ""
    readonly property string featuredName: featuredCameraObj ? (featuredCameraObj.name || "Featured Camera") : "Camera"
    readonly property bool liveStreamAllowed: screen.visible && !screen.suppressed && Theme.homeCameraMode === "live" && featuredEntity !== "" && fixtureCameraUrl === ""

    readonly property var displayedAgenda: {
        if (homeAgendaEvents && homeAgendaEvents.length > 0) return homeAgendaEvents.slice(0, 2)
        return [{ title: "Central Primary · Regular Schedule", start_iso: "Today", source: "school" }]
    }

    function areaOnCount(area) {
        if (!area) return 0
        if (area.on !== undefined) return Number(area.on)
        return Number(area.on_count || 0)
    }
    function areaBrightness(area) {
        const ls = area?.lights || []
        const onLs = ls.filter(l => (l.state === "on" || l.on) && (l.brightness_percent != null || l.brightness != null))
        if (onLs.length > 0) {
            let sum = 0
            for (const l of onLs) sum += l.brightness_percent != null ? Number(l.brightness_percent) : Math.round(Number(l.brightness) * 100 / 255)
            return Math.round(sum / onLs.length)
        }
        return areaOnCount(area) > 0 ? 75 : 0
    }
    function toggleArea(area) {
        if (!area || area.offline) return
        const isOn = areaOnCount(area) > 0
        if (core.changeLights) core.changeLights({ area: area.id }, { action: isOn ? "off" : "on" })
        else if (core.controlLight) core.controlLight({ area: area.id, on: !isOn })
    }
    function formatRemaining(t) {
        const rem = Math.max(0, Math.round(Number(t.remaining || (t.due ? (t.due - Date.now() / 1000) : 0))))
        const m = Math.floor(rem / 60)
        const s = rem % 60
        return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0")
    }
    function timerProgress(t) {
        const total = Math.max(1, Number(t.seconds || 1))
        const rem = Math.max(0, Number(t.remaining || (t.due ? (t.due - Date.now() / 1000) : 0)))
        return Math.max(0.0, Math.min(1.0, rem / total))
    }

    function refreshHomeAgenda() {
        if (!core.address || !core.connected) return
        const xhr = new XMLHttpRequest()
        xhr.open("GET", core.address + "/v1/agenda")
        xhr.onreadystatechange = function() {
            if (xhr.readyState === XMLHttpRequest.DONE && xhr.status === 200) {
                try {
                    const data = JSON.parse(xhr.responseText)
                    if (data && Array.isArray(data.today_events)) screen.homeAgendaEvents = data.today_events
                } catch (e) {}
            }
        }
        xhr.send()
    }

    Component.onCompleted: {
        if (core.watchHome) core.watchHome(true)
        if (core.connected) {
            if (core.refreshHome) core.refreshHome()
            if (core.refreshCameras) core.refreshCameras()
            if (core.refreshClock) core.refreshClock()
            refreshHomeAgenda()
        }
    }
    Component.onDestruction: if (core.watchHome) core.watchHome(false)

    // Continuous 2051 atmospheric aurora backdrop (painted once per resize/mode — Fire HD 10 GPU-safe)
    Canvas {
        anchors.fill: parent
        property string mode: screen.layoutMode
        onModeChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return

            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, "#040810")
            bg.addColorStop(0.5, "#070E1A")
            bg.addColorStop(1.0, "#0B1424")
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            // Primary intelligence / media aura
            const ox = mode === "guardian" ? w * 0.78 : mode === "entertainment" ? w * 0.24 : w * 0.22
            const oy = mode === "guardian" ? h * 0.22 : h * 0.44
            const r = Math.min(w, h) * 0.58
            const aura = ctx.createRadialGradient(ox, oy, 10, ox, oy, r)
            if (mode === "entertainment") {
                aura.addColorStop(0.0, "rgba(180,115,245,0.22)")
                aura.addColorStop(0.5, "rgba(242,185,110,0.08)")
                aura.addColorStop(1.0, "rgba(4,8,16,0.0)")
            } else {
                aura.addColorStop(0.0, "rgba(124,226,247,0.16)")
                aura.addColorStop(0.45, "rgba(168,153,237,0.10)")
                aura.addColorStop(1.0, "rgba(4,8,16,0.0)")
            }
            ctx.fillStyle = aura
            ctx.fillRect(0, 0, w, h)

            // Secondary warm horizon accent bottom-right
            const r2 = Math.min(w, h) * 0.44
            const aura2 = ctx.createRadialGradient(w * 0.85, h * 0.88, 10, w * 0.85, h * 0.88, r2)
            aura2.addColorStop(0.0, "rgba(242,185,110,0.09)")
            aura2.addColorStop(1.0, "rgba(4,8,16,0.0)")
            ctx.fillStyle = aura2
            ctx.fillRect(0, 0, w, h)
        }
    }

    // =========================================================================
    // REUSABLE TACTILE MODULES
    // =========================================================================

    // 1. Tactile Illuminated Room Tile (warm lamp icon halo, brightness %, direct power + fill wash)
    component RoomLightTile: Rectangle {
        id: rTile
        required property var areaData
        readonly property int onCount: screen.areaOnCount(areaData)
        readonly property bool isOn: onCount > 0
        readonly property int level: screen.areaBrightness(areaData)

        radius: 16
        clip: true
        color: isOn ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.09) : Qt.rgba(1, 1, 1, 0.03)
        border.width: 1
        border.color: isOn ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.40) : Qt.rgba(1, 1, 1, 0.08)

        // Warm bottom illumination glow proportional to brightness
        Rectangle {
            visible: rTile.isOn
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: 4
            color: Qt.rgba(1, 1, 1, 0.08)
            Rectangle {
                height: parent.height
                width: parent.width * Math.max(0.15, rTile.level / 100.0)
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Theme.champagne }
                    GradientStop { position: 1.0; color: Theme.cyan }
                }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.leftMargin: 12; anchors.rightMargin: 12
            anchors.topMargin: 10; anchors.bottomMargin: 12
            spacing: 2

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Rectangle {
                    width: 34; height: 34; radius: 17
                    color: rTile.isOn ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.24) : Qt.rgba(1, 1, 1, 0.06)
                    border.width: 1
                    border.color: rTile.isOn ? Theme.champagne : Qt.rgba(1, 1, 1, 0.10)
                    Glyph { anchors.centerIn: parent; width: 17; height: 17; name: "light"; ink: rTile.isOn ? Theme.champagne : Theme.muted }
                }
                Item { Layout.fillWidth: true }
                TerminalText {
                    text: rTile.isOn ? (rTile.level + "%") : "OFF"
                    font.family: Theme.mono
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    color: rTile.isOn ? Theme.champagne : Theme.muted
                }
            }

            Item { Layout.fillHeight: true }

            TerminalText {
                Layout.fillWidth: true
                text: rTile.areaData?.name || "Room"
                font.family: Theme.display
                font.pixelSize: 16
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
            TerminalText {
                Layout.fillWidth: true
                text: rTile.areaData?.offline ? "Offline" : rTile.isOn ? (rTile.onCount + " lit · Tap to toggle") : "Tap to illuminate"
                font.pixelSize: 11
                color: Theme.muted
                elide: Text.ElideRight
            }
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: screen.toggleArea(rTile.areaData)
            onPressAndHold: screen.navigate("lighting")
        }
        Accessible.role: Accessible.Button
        Accessible.name: (rTile.areaData?.name || "Room") + " lighting, " + (rTile.isOn ? (rTile.level + "% on") : "off")
    }

    // 2. Front-and-center RELAY Intercom Pill/Card
    component RelayHeroBar: Rectangle {
        id: rBar
        implicitHeight: 62
        radius: 16
        color: rBarTap.pressed
               ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24)
               : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.11)
        border.width: 1.5
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.52)

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14; anchors.rightMargin: 14
            spacing: 12
            Rectangle {
                width: 36; height: 36; radius: 18; color: Theme.cyan
                Glyph { anchors.centerIn: parent; width: 18; height: 18; name: "signal"; ink: "#050A12" }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 1
                TerminalText { Layout.fillWidth: true; text: "RELAY INTERCOM"; font.family: Theme.display; font.pixelSize: 14; font.weight: Font.DemiBold; font.letterSpacing: 1.4; elide: Text.ElideRight }
                TerminalText { Layout.fillWidth: true; text: screen.relaySummary; font.pixelSize: 12; color: Theme.cyan; elide: Text.ElideRight }
            }
            Rectangle {
                implicitHeight: 30; implicitWidth: 68; radius: 15
                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20)
                border.width: 1; border.color: Theme.cyan
                TerminalText { anchors.centerIn: parent; text: "Talk"; font.pixelSize: 13; font.weight: Font.DemiBold }
            }
        }
        MouseArea { id: rBarTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.openRelay() }
        Accessible.role: Accessible.Button; Accessible.name: "Open RELAY Intercom"
    }

    // 3. Compact Active Now Playing Card (artwork + track + direct playback controls)
    component MiniNowPlayingCard: Rectangle {
        id: npCard
        implicitHeight: 74
        radius: 16
        clip: true
        color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.10)
        border.width: 1
        border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.34)

        RowLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 12

            Rectangle {
                width: 52; height: 52; radius: 10; clip: true; color: "#09101C"
                Image { anchors.fill: parent; source: screen.media.current?.artwork_url || ""; fillMode: Image.PreserveAspectCrop; visible: source !== ""; asynchronous: true }
                Glyph { anchors.centerIn: parent; width: 22; height: 22; name: "audio"; ink: Theme.violet; visible: !(screen.media.current?.artwork_url) }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("audio") }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 2
                TerminalText { Layout.fillWidth: true; text: screen.media.current?.title || ""; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight }
                TerminalText { Layout.fillWidth: true; text: screen.media.current?.source_name || ""; font.pixelSize: 12; color: Theme.muted; elide: Text.ElideRight }
                HorizonProgressBar {
                    Layout.fillWidth: true; Layout.preferredHeight: 3; Layout.topMargin: 2
                    visible: screen.media.duration > 0
                    progress: screen.media.position / Math.max(1, screen.media.duration)
                    startColor: Theme.violet; endColor: Theme.cyan
                }
            }
            RowLayout {
                spacing: 4
                IconControl { glyphName: "previous"; Accessible.name: "Previous track"; onClicked: screen.media.next(-1) }
                Rectangle {
                    width: 38; height: 38; radius: 19; color: Theme.cyan
                    Glyph { anchors.centerIn: parent; width: 17; height: 17; name: screen.media.playing ? "pause" : "play"; ink: "#050A12" }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.media.playing ? screen.media.pause() : screen.media.resume() }
                }
                IconControl { glyphName: "next"; Accessible.name: "Next track"; onClicked: screen.media.next(1) }
            }
        }
    }

    // 4. Compact Active Timer Pill (mini countdown ring + Pause/Cancel right on Home)
    component ActiveTimerTile: Rectangle {
        id: tTile
        required property var timerData
        implicitHeight: 68
        radius: 16
        color: Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.08)
        border.width: 1
        border.color: Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.34)

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12; anchors.rightMargin: 10
            spacing: 12

            // Mini radial countdown badge
            Rectangle {
                width: 46; height: 46; radius: 23
                color: Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.14)
                border.width: 2; border.color: Theme.champagne
                TerminalText {
                    anchors.centerIn: parent
                    text: screen.formatRemaining(tTile.timerData)
                    font.family: Theme.mono; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.text
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 1
                TerminalText { Layout.fillWidth: true; text: tTile.timerData.label || "Timer"; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight }
                TerminalText { text: tTile.timerData.state === "paused" ? "Paused" : "Running · Shared"; font.pixelSize: 11; color: Theme.champagne }
            }
            TerminalButton {
                implicitHeight: 34; leftPadding: 10; rightPadding: 10
                text: tTile.timerData.state === "paused" ? "Resume" : "Pause"
                onClicked: screen.core.clockCommand(tTile.timerData.state === "paused" ? "timer_resume" : "timer_pause", { id: tTile.timerData.id })
            }
            TerminalButton {
                implicitHeight: 34; implicitWidth: 34; leftPadding: 0; rightPadding: 0; subtle: true
                text: "×"
                Accessible.name: "Cancel " + (tTile.timerData.label || "timer")
                onClicked: screen.core.clockCommand("timer_cancel", { id: tTile.timerData.id })
            }
        }
    }

    // 5. Today's Agenda & School Card
    component AgendaHomeCard: Rectangle {
        id: agCard
        implicitHeight: agCol.implicitHeight + 22
        radius: 16
        color: agTap.pressed ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.03)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.09)

        ColumnLayout {
            id: agCol
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                TerminalText { text: "TODAY'S HOUSEHOLD AGENDA"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.violet; Layout.fillWidth: true }
                TerminalText { text: "Full Agenda →"; font.pixelSize: 12; color: Theme.cyan }
            }
            Repeater {
                model: screen.displayedAgenda
                delegate: RowLayout {
                    required property var modelData
                    readonly property bool isSchool: modelData.source === "school"
                    Layout.fillWidth: true; spacing: 10
                    Rectangle { width: 3; height: 28; radius: 2; color: isSchool ? Theme.champagne : Theme.cyan }
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 1
                        TerminalText { Layout.fillWidth: true; text: modelData.title || ""; font.pixelSize: 15; font.weight: Font.Medium; elide: Text.ElideRight }
                        TerminalText { Layout.fillWidth: true; text: [modelData.start_iso || "", modelData.location || (isSchool ? "Central Primary School" : "Calendar")].filter(Boolean).join(" · "); font.pixelSize: 11; color: Theme.muted; elide: Text.ElideRight }
                    }
                }
            }
        }
        MouseArea { id: agTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("agenda") }
        Accessible.role: Accessible.Button; Accessible.name: "Open Today's Agenda"
    }

    // 6. Integrated Home ASTRA Conversation Surface (replaces legacy floating HandsFreeOverlay)
    component IntegratedAstraCard: Rectangle {
        id: aCard
        readonly property bool isActive: screen.assistant.recording || screen.assistant.busy || screen.assistant.stateLabel === "SPEAKING" || screen.assistant.handsFreeInteraction
        visible: isActive
        implicitHeight: aCardCol.implicitHeight + 22
        radius: 16
        color: "#0C1624"
        border.width: 1.5
        border.color: screen.assistant.recording ? Theme.accent : Theme.cyan

        ColumnLayout {
            id: aCardCol
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Rectangle { width: 8; height: 8; radius: 4; color: screen.assistant.recording ? Theme.accent : Theme.cyan }
                TerminalText {
                    Layout.fillWidth: true
                    text: screen.assistant.recording ? "ASTRA · LISTENING"
                        : screen.assistant.stateLabel === "SPEAKING" ? "ASTRA · SPEAKING"
                        : screen.assistant.busy ? "ASTRA · REASONING"
                        : "ASTRA"
                    font.pixelSize: 11; font.letterSpacing: 1.6; font.weight: Font.DemiBold
                    color: screen.assistant.recording ? Theme.accent : Theme.cyan
                }
                TerminalButton {
                    implicitHeight: 28; leftPadding: 10; rightPadding: 10; subtle: true
                    text: "Expand"
                    onClicked: screen.navigate("voice")
                }
                TerminalButton {
                    implicitHeight: 28; leftPadding: 10; rightPadding: 10
                    text: "Stop"
                    onClicked: screen.assistant.cancel()
                }
            }

            Waveform {
                Layout.fillWidth: true
                Layout.preferredHeight: 28
                visible: screen.assistant.recording
                active: screen.assistant.recording
                level: screen.assistant.level
            }

            TerminalText {
                Layout.fillWidth: true
                visible: text !== ""
                text: screen.assistant.recording
                      ? (screen.assistant.recognizedCommand || "Listening…")
                      : screen.assistant.busy
                        ? (screen.assistant.message || "Thinking…")
                        : screen.latestResponse
                font.pixelSize: 14
                color: Theme.text
                wrapMode: Text.Wrap
                maximumLineCount: 4
                elide: Text.ElideRight
            }
        }
    }

    // =========================================================================
    // COMPOSITION 1: INTELLIGENCE-FIRST (ASTRA Living Presence + Active Media/Timers + Warm Room Tiles)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "intelligence"
        anchors.fill: parent
        anchors.leftMargin: 32; anchors.rightMargin: 32; anchors.topMargin: 20; anchors.bottomMargin: 18
        spacing: 30

        // LEFT (45%): Editorial Clock + Centerpiece Living ASTRA Presence + Inline Whisper + RELAY Intercom
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.44
            spacing: 16

            // Tappable Editorial Clock → Clock Studio
            Item {
                Layout.fillWidth: true
                implicitHeight: iClockCol.implicitHeight
                ColumnLayout {
                    id: iClockCol
                    anchors.left: parent.left; anchors.right: parent.right; spacing: 2
                    Text {
                        text: ClockPreferences.formatTime(screen.now, false, true)
                        font.family: Theme.display; font.pixelSize: Math.min(96, Math.max(66, Math.round(screen.width * 0.062)))
                        font.weight: Font.Light; color: iClockTap.pressed ? Theme.cyan : Theme.text
                    }
                    Text {
                        text: Qt.formatDate(screen.now, "dddd · MMMM d").toUpperCase() + "  ·  CLOCK ›"
                        font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 1.8; color: Theme.titanium
                    }
                }
                MouseArea { id: iClockTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("clock") }
                Accessible.role: Accessible.Button; Accessible.name: "Open Clock Studio"
            }

            // Centerpiece Living ASTRA Visualization + Inline Contextual Response
            RowLayout {
                Layout.fillWidth: true
                spacing: 20
                Item {
                    width: 146; height: 146
                    // Subtle concentric ambient orbital halo
                    Rectangle {
                        anchors.centerIn: parent; width: 144; height: 144; radius: 72
                        color: "transparent"; border.width: 1
                        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22)
                        visible: AppearanceSettings.decorations
                    }
                    AstraOrb { anchors.centerIn: parent; state: screen.astraState; implicitWidth: 132; implicitHeight: 132 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                    Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                }
                ColumnLayout {
                    Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 5
                    TerminalText { text: "ASTRA"; font.family: Theme.display; font.pixelSize: 28; font.weight: Font.Light; font.letterSpacing: 4.0 }
                    TerminalText {
                        text: screen.assistant.recording ? "LISTENING..." : screen.assistant.busy ? "REASONING..." : "READY · TAP ORB TO SPEAK"
                        font.pixelSize: 12; font.letterSpacing: 1.4; color: Theme.cyan
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        visible: screen.latestResponse !== ""
                        text: "“" + screen.latestResponse + "”"
                        font.pixelSize: 13; color: Theme.titanium
                        wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
                    }
                }
            }

            Item { Layout.fillHeight: true }

            // Front-and-center RELAY Intercom
            RelayHeroBar { Layout.fillWidth: true }
        }

        // Hairline divider
        Rectangle { Layout.fillHeight: true; Layout.preferredWidth: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        // RIGHT (55%): Dynamic Active Activities (Now Playing / Timers) + 2x2 Tactile Illuminated Room Tiles + Agenda Card
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.52
            spacing: 14

            // Dynamic Active Activities (only occupies space when music or timers are active!)
            MiniNowPlayingCard {
                Layout.fillWidth: true
                visible: screen.hasMedia
            }
            ActiveTimerTile {
                Layout.fillWidth: true
                visible: screen.activeTimers.length > 0
                timerData: screen.activeTimers.length > 0 ? screen.activeTimers[0] : ({})
            }

            // Tactile Illuminated Room Controls (2x2 grid with warm lamp halos)
            ColumnLayout {
                Layout.fillWidth: true
                visible: Theme.homeShowRooms
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { text: "ILLUMINATION & ROOMS"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.muted; Layout.fillWidth: true }
                    TerminalText {
                        text: "Environment →"; font.pixelSize: 12; color: Theme.cyan
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("lighting") }
                    }
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    rowSpacing: 10; columnSpacing: 10
                    Repeater {
                        model: screen.visibleAreas.length > 0 ? screen.visibleAreas.slice(0, 4) : [{ id: "", name: "Lighting offline", on: 0, offline: true }]
                        delegate: RoomLightTile {
                            required property var modelData
                            areaData: modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 96
                        }
                    }
                }
            }

            AgendaHomeCard {
                Layout.fillWidth: true
                visible: Theme.homeShowBriefing
            }

            Item { Layout.fillHeight: true }
        }
    }

    // =========================================================================
    // COMPOSITION 2: GUARDIAN / CAMERA-MONITORING (Balanced 16:9 Camera + ASTRA/RELAY + Warm Room Row + Agenda)
    // =========================================================================
    ColumnLayout {
        visible: screen.layoutMode === "guardian"
        anchors.fill: parent
        anchors.leftMargin: 26; anchors.rightMargin: 26; anchors.topMargin: 14; anchors.bottomMargin: 14
        spacing: 16

        // TOP BAND (fills remaining height ~65%): Featured 16:9 Camera (left) + Time/ASTRA/RELAY/Active Activity (right)
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 22

            // Left 56%: Integrated 16:9 Featured Camera Theater
            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: screen.width * 0.54
                spacing: 8

                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    radius: 18; clip: true; color: "#04080F"
                    border.width: 1
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.34)

                    // Live HLS stream (production)
                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "guardian" && screen.liveStreamAllowed
                        sourceComponent: LiveCameraView {
                            initialEntity: screen.featuredEntity
                            initialName: screen.featuredName
                            preview: true
                            previewMuted: true
                        }
                    }
                    // Low-power Snapshot mode
                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "guardian" && screen.visible && !screen.suppressed
                                && Theme.homeCameraMode === "snapshot" && screen.featuredEntity !== "" && screen.fixtureCameraUrl === ""
                        sourceComponent: CameraSnapshot { entity: screen.featuredEntity; available: true; refreshInterval: 15000 }
                    }
                    // Populated fixture preview (isolated test mode only)
                    Image {
                        anchors.fill: parent
                        visible: screen.fixtureCameraUrl !== ""
                        source: screen.fixtureCameraUrl
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }

                    // Top floating HUD overlay (Camera name + SENTINEL Armed + Fullscreen)
                    RowLayout {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        anchors.margins: 12; spacing: 8
                        Rectangle {
                            height: 28; width: gCamLbl.implicitWidth + 20; radius: 14
                            color: Qt.rgba(0.02, 0.05, 0.09, 0.80); border.color: Qt.rgba(1, 1, 1, 0.16)
                            RowLayout {
                                id: gCamLbl; anchors.centerIn: parent; spacing: 6
                                Rectangle { width: 7; height: 7; radius: 4; color: Theme.success }
                                TerminalText { text: screen.featuredName.toUpperCase() + " · LIVE"; font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.0 }
                            }
                        }
                        Rectangle {
                            visible: screen.featuredEntity !== "" && screen.core.cameraMonitoring && screen.core.monitoredCamera === screen.featuredEntity
                            height: 28; width: gSentLbl.implicitWidth + 18; radius: 14
                            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22); border.color: Theme.cyan
                            TerminalText { id: gSentLbl; anchors.centerIn: parent; text: "SENTINEL ARMED"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.cyan }
                        }
                        Item { Layout.fillWidth: true }
                        Rectangle {
                            visible: screen.featuredEntity !== ""
                            height: 28; width: 92; radius: 14
                            color: Qt.rgba(0.02, 0.05, 0.09, 0.80); border.color: Qt.rgba(1, 1, 1, 0.18)
                            TerminalText { anchors.centerIn: parent; text: "Fullscreen"; font.pixelSize: 12 }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.openCameraFullscreen(screen.featuredEntity, screen.featuredName) }
                        }
                    }
                }

                // Sleek camera-switcher pills directly below camera
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    visible: screen.cameras.length > 1
                    Repeater {
                        model: screen.cameras.slice(0, 4)
                        delegate: Rectangle {
                            id: gChip
                            required property var modelData
                            readonly property bool chosen: modelData.id === screen.featuredEntity
                            Layout.fillWidth: true; height: 34; radius: 17
                            color: chosen ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20) : Qt.rgba(1, 1, 1, 0.04)
                            border.width: 1; border.color: chosen ? Theme.cyan : Qt.rgba(1, 1, 1, 0.10)
                            TerminalText { anchors.centerIn: parent; text: gChip.modelData.name || "Cam"; font.pixelSize: 13; font.weight: gChip.chosen ? Font.DemiBold : Font.Medium; color: gChip.chosen ? Theme.cyan : Theme.titanium; elide: Text.ElideRight }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.core.homeCamera = gChip.modelData.id }
                        }
                    }
                }
            }

            // Right 44%: Time + Living ASTRA Orb + Front-and-Center RELAY Intercom + Dynamic Active Activity
            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: screen.width * 0.42
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true; spacing: 14
                    Item {
                        Layout.fillWidth: true; implicitHeight: gTimeCol.implicitHeight
                        ColumnLayout {
                            id: gTimeCol; anchors.left: parent.left; anchors.right: parent.right; spacing: 1
                            Text {
                                text: ClockPreferences.formatTime(screen.now, false, true)
                                font.family: Theme.display; font.pixelSize: Math.min(72, Math.max(52, screen.width * 0.048))
                                font.weight: Font.Light; color: gTimeTap.pressed ? Theme.cyan : Theme.text
                            }
                            Text {
                                text: Qt.formatDate(screen.now, "ddd · MMM d").toUpperCase() + "  ·  CLOCK ›"
                                font.family: Theme.sans; font.pixelSize: 12; font.letterSpacing: 1.6; color: Theme.titanium
                            }
                        }
                        MouseArea { id: gTimeTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("clock") }
                        Accessible.role: Accessible.Button; Accessible.name: "Open Clock Studio"
                    }
                    Item {
                        width: 86; height: 86
                        AstraOrb { anchors.centerIn: parent; state: screen.astraState; implicitWidth: 82; implicitHeight: 82 }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                        Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                    }
                }

                RelayHeroBar { Layout.fillWidth: true }

                IntegratedAstraCard { Layout.fillWidth: true }

                MiniNowPlayingCard {
                    Layout.fillWidth: true
                    visible: screen.hasMedia && !(screen.assistant.recording || screen.assistant.busy || screen.assistant.stateLabel === "SPEAKING")
                }
                ActiveTimerTile {
                    Layout.fillWidth: true
                    visible: !screen.hasMedia && screen.activeTimers.length > 0
                    timerData: screen.activeTimers.length > 0 ? screen.activeTimers[0] : ({})
                }

                Item { Layout.fillHeight: true }
            }
        }

        // BOTTOM BAND (fixed compact 154px): 3 Warm Illuminated Room Tiles (left) + Today's Agenda Card (right)
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: false
            Layout.preferredHeight: 154
            Layout.maximumHeight: 160
            spacing: 22

            // Left 56%: 3 Side-by-side Tactile Illuminated Room Cards
            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: screen.width * 0.54
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { text: "ROOM ILLUMINATION"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.muted; Layout.fillWidth: true }
                    TerminalText {
                        text: "All Rooms →"; font.pixelSize: 12; color: Theme.cyan
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("lighting") }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
                    Repeater {
                        model: screen.visibleAreas.length > 0 ? screen.visibleAreas.slice(0, 3) : [{ id: "", name: "Lighting offline", on: 0, offline: true }]
                        delegate: RoomLightTile {
                            required property var modelData
                            areaData: modelData
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                        }
                    }
                }
            }

            // Right 44%: Dedicated Today's Agenda & School Card
            AgendaHomeCard {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: screen.width * 0.42
            }
        }
    }

    // =========================================================================
    // COMPOSITION 3: ENTERTAINMENT & ENVIRONMENT (Music/Media Hero + Active Timer Rings + 2x2 Warm Rooms)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "entertainment"
        anchors.fill: parent
        anchors.leftMargin: 28; anchors.rightMargin: 28; anchors.topMargin: 18; anchors.bottomMargin: 16
        spacing: 26

        // LEFT (48%): Full-bleed Artwork-Derived Now Playing Hero + Compact Clock/ASTRA/RELAY Bar
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.46
            spacing: 14

            // Atmospheric Audio/Media Hero Stage
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true
                radius: 22; clip: true
                color: Qt.rgba(1, 1, 1, 0.03)
                border.width: 1
                border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.36)

                Image {
                    anchors.fill: parent
                    source: screen.media.current?.artwork_url || ""
                    fillMode: Image.PreserveAspectCrop
                    opacity: 0.18
                    visible: source !== ""
                    asynchronous: true
                }
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.10, 0.65) }
                        GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.96) }
                    }
                }

                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 22; spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        TerminalText { text: (screen.media.current?.classification || "ENTERTAINMENT").toUpperCase(); font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.cyan; Layout.fillWidth: true }
                        TerminalButton { text: "Open Audio"; subtle: true; implicitHeight: 34; onClicked: screen.navigate("audio") }
                    }

                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 20
                        Rectangle {
                            Layout.preferredWidth: 168; Layout.preferredHeight: 168
                            Layout.alignment: Qt.AlignVCenter
                            radius: 18; clip: true; color: "#070D18"
                            border.width: 1.5; border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.42)
                            Image { anchors.fill: parent; source: screen.media.current?.artwork_url || ""; fillMode: Image.PreserveAspectCrop; visible: source !== ""; asynchronous: true }
                            Glyph { anchors.centerIn: parent; width: 48; height: 48; name: "audio"; ink: Theme.muted; visible: !(screen.media.current?.artwork_url) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter; spacing: 6
                            TerminalText { Layout.fillWidth: true; text: screen.media.current?.title || "Nothing Playing"; font.family: Theme.display; font.pixelSize: 28; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                            TerminalText { Layout.fillWidth: true; text: screen.media.current?.source_name || "Tap Open Audio to browse Music, Loveline & Radio"; font.pixelSize: 14; color: Theme.muted; wrapMode: Text.Wrap; maximumLineCount: 2 }
                        }
                    }

                    // Progress + Unified Playback Controls
                    HorizonProgressBar {
                        Layout.fillWidth: true
                        visible: screen.media.duration > 0
                        progress: screen.media.position / Math.max(1, screen.media.duration)
                        startColor: Theme.cyan; endColor: Theme.violet
                    }

                    RowLayout {
                        Layout.fillWidth: true; spacing: 12
                        IconControl { glyphName: "previous"; Accessible.name: "Previous track"; onClicked: screen.media.next(-1) }
                        Rectangle {
                            width: 50; height: 50; radius: 25; color: Theme.cyan
                            Glyph { anchors.centerIn: parent; width: 22; height: 22; name: screen.media.playing ? "pause" : "play"; ink: "#050A12" }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.media.playing ? screen.media.pause() : screen.media.resume() }
                        }
                        IconControl { glyphName: "next"; Accessible.name: "Next track"; onClicked: screen.media.next(1) }
                        Item { Layout.fillWidth: true }
                        Glyph { width: 16; height: 16; name: "audio"; ink: Theme.muted }
                        TerminalSlider {
                            Layout.preferredWidth: 120; Layout.preferredHeight: 34
                            from: 0; to: 100; stepSize: 1; value: screen.media.volume
                            onMoved: screen.media.volume = Math.round(value)
                        }
                    }
                }
            }

            // Bottom Compact Clock + ASTRA + RELAY Strip
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Rectangle {
                    implicitHeight: 62; implicitWidth: 136; radius: 16
                    color: Qt.rgba(1, 1, 1, 0.035); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
                    ColumnLayout {
                        anchors.centerIn: parent; spacing: 0
                        Text { Layout.alignment: Qt.AlignHCenter; text: ClockPreferences.formatTime(screen.now, false, true); font.family: Theme.display; font.pixelSize: 22; font.weight: Font.DemiBold; color: Theme.text }
                        Text { Layout.alignment: Qt.AlignHCenter; text: "CLOCK ›"; font.family: Theme.sans; font.pixelSize: 10; font.letterSpacing: 1.4; color: Theme.cyan }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("clock") }
                }
                Item {
                    width: 62; height: 62
                    AstraOrb { anchors.centerIn: parent; state: screen.astraState; implicitWidth: 58; implicitHeight: 58 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                }
                RelayHeroBar { Layout.fillWidth: true }
            }
        }

        // RIGHT (52%): Active Timer Countdown Rings + 2x2 Tactile Illuminated Room Controls + Agenda
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.50
            spacing: 14

            // Active Timers (up to 2 side-by-side or stacked when active)
            ColumnLayout {
                Layout.fillWidth: true
                visible: screen.activeTimers.length > 0
                spacing: 8
                TerminalText { text: "ACTIVE TIMERS"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.champagne }
                Repeater {
                    model: screen.activeTimers.slice(0, 2)
                    delegate: ActiveTimerTile {
                        required property var modelData
                        timerData: modelData
                        Layout.fillWidth: true
                    }
                }
            }

            // 2x2 Tactile Illuminated Room Controls
            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { text: "ENVIRONMENT & LIGHTING"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.muted; Layout.fillWidth: true }
                    TerminalText {
                        text: "All Rooms →"; font.pixelSize: 12; color: Theme.cyan
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("lighting") }
                    }
                }
                GridLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    columns: 2; rowSpacing: 10; columnSpacing: 10
                    Repeater {
                        model: screen.visibleAreas.length > 0 ? screen.visibleAreas.slice(0, 4) : [{ id: "", name: "Lighting offline", on: 0, offline: true }]
                        delegate: RoomLightTile {
                            required property var modelData
                            areaData: modelData
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 92
                        }
                    }
                }
            }

            AgendaHomeCard { Layout.fillWidth: true }
        }
    }

    // =========================================================================
    // COMPOSITION 4: SURVEILLANCE VIEW (2x2 Multi-Camera Grid + RELAY + Clock Header)
    // =========================================================================
    ColumnLayout {
        visible: screen.layoutMode === "surveillance"
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.topMargin: 14; anchors.bottomMargin: 14
        spacing: 14

        RowLayout {
            Layout.fillWidth: true; spacing: 16
            AstraOrb {
                compact: true; implicitWidth: 42; implicitHeight: 42; state: screen.astraState
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
            }
            TerminalText { text: "SURVEILLANCE"; font.family: Theme.display; font.pixelSize: 22; font.letterSpacing: 2.2; font.weight: Font.DemiBold }
            TerminalText { text: screen.cameras.length + " cameras · Tap any feed for fullscreen live audio"; font.pixelSize: 14; color: Theme.titanium; Layout.fillWidth: true; elide: Text.ElideRight }
            TerminalButton { text: "RELAY Intercom"; glyphName: "signal"; primary: true; onClicked: screen.openRelay() }
            Text {
                text: ClockPreferences.formatTime(screen.now, false, true)
                font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.text
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("clock") }
                Accessible.role: Accessible.Button; Accessible.name: "Open Clock Studio"
            }
        }

        GridLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            columns: screen.cameras.length <= 1 ? 1 : 2
            rowSpacing: 14; columnSpacing: 14

            Repeater {
                model: screen.cameras.slice(0, 4)
                delegate: Rectangle {
                    id: camCell
                    required property var modelData
                    required property int index
                    readonly property bool isPrimary: modelData.id === screen.featuredEntity || (index === 0 && !screen.featuredEntity)
                    readonly property bool isArmed: screen.core.cameraMonitoring && screen.core.monitoredCamera === modelData.id
                    Layout.fillWidth: true; Layout.fillHeight: true
                    radius: 16; color: "#04070C"; clip: true
                    border.width: 1; border.color: isArmed ? Theme.glacier : "#22B5C5D2"

                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "surveillance" && camCell.isPrimary && screen.liveStreamAllowed
                        sourceComponent: LiveCameraView { initialEntity: camCell.modelData.id; initialName: camCell.modelData.name; preview: true; previewMuted: true }
                    }
                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "surveillance" && screen.visible && !screen.suppressed && (!camCell.isPrimary || Theme.homeCameraMode !== "live")
                        sourceComponent: CameraSnapshot { entity: camCell.modelData.id; available: true; refreshInterval: 15000 }
                    }
                    Rectangle {
                        visible: !camCell.isPrimary || Theme.homeCameraMode !== "live"
                        anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 12
                        height: 30; radius: 15; implicitWidth: cellLbl.implicitWidth + 24
                        color: "#CC060A10"; border.width: 1; border.color: camCell.isArmed ? Theme.glacier : "#33B5C5D2"
                        RowLayout {
                            id: cellLbl; anchors.centerIn: parent; spacing: 8
                            Rectangle { width: 7; height: 7; radius: 4; color: camCell.isPrimary ? Theme.glacier : Theme.champagne }
                            TerminalText { text: (camCell.modelData.name || "Camera") + (camCell.isArmed ? " · SENTINEL" : "") + (camCell.isPrimary && Theme.homeCameraMode === "live" ? " · LIVE" : " · SNAPSHOT"); font.pixelSize: 13; font.weight: Font.DemiBold }
                        }
                    }
                    MouseArea {
                        visible: !camCell.isPrimary || Theme.homeCameraMode !== "live"
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: screen.openCameraFullscreen(camCell.modelData.id, camCell.modelData.name)
                    }
                }
            }
        }
    }
}
