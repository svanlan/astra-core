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
    readonly property var rawCameras: core.cameras?.cameras || []
    readonly property var cameras: {
        // Deduplicate by normalized camera name & exclude broken/secondary _hd_stream/_sd_stream feeds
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

    // Pinned Home lights & rooms: supports user-selected individual lights AND rooms via Theme.homePinnedLightsJson,
    // falling back to legacy HomeWidget slot0..slot3 and finally the first 4 rooms.
    readonly property var visibleLightItems: {
        let pinned = []
        try { pinned = JSON.parse(Theme.homePinnedLightsJson || "[]") } catch (e) { pinned = [] }
        const items = []
        if (Array.isArray(pinned) && pinned.length > 0 && areas.length > 0) {
            for (const p of pinned) {
                if (!p) continue
                if (p.type === "light" && p.entity_id) {
                    for (const a of areas) {
                        const found = (a.lights || []).find(l => l.entity_id === p.entity_id)
                        if (found) {
                            const isOn = found.state === "on" || !!found.on
                            const lvl = found.brightness_percent != null ? Number(found.brightness_percent)
                                      : found.brightness != null ? Math.round(Number(found.brightness) * 100 / 255)
                                      : (isOn ? 100 : 0)
                            items.push({
                                kind: "light",
                                key: found.entity_id,
                                entity_id: found.entity_id,
                                name: found.name || found.entity_id,
                                subtitle: a.name || "Light",
                                on: isOn ? 1 : 0,
                                level: lvl,
                                offline: found.available === false
                            })
                            break
                        }
                    }
                } else if (p.id !== undefined) {
                    const a = areas.find(ar => (ar.id || "__unassigned") === p.id)
                    if (a) items.push({ kind: "area", key: a.id || "__unassigned", area: a, name: a.name || "Room", on: areaOnCount(a), level: areaBrightness(a), offline: !!a.offline })
                }
            }
            if (items.length > 0) return items.slice(0, 4)
        }
        const slots = [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3].filter(s => s)
        if (slots.length > 0 && areas.length > 0) {
            const matched = slots.map(id => areas.find(a => (a.id || "__unassigned") === id)).filter(a => a)
            if (matched.length > 0) return matched.slice(0, 4).map(a => ({ kind: "area", key: a.id || "__unassigned", area: a, name: a.name || "Room", on: areaOnCount(a), level: areaBrightness(a), offline: !!a.offline }))
        }
        return areas.slice(0, 4).map(a => ({ kind: "area", key: a.id || "__unassigned", area: a, name: a.name || "Room", on: areaOnCount(a), level: areaBrightness(a), offline: !!a.offline }))
    }
    readonly property var visibleAreas: visibleLightItems
    property string togglingKey: ""
    Timer { id: toggleClearTimer; interval: 2200; onTriggered: screen.togglingKey = "" }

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
    function toggleLightItem(item) {
        if (!item || item.offline || !core.connected) return
        const isOn = Number(item.on || 0) > 0
        const action = isOn ? "off" : "on"
        togglingKey = item.key || ""
        toggleClearTimer.restart()
        if (item.kind === "light" && item.entity_id) {
            if (core.changeLights) core.changeLights({ entities: [item.entity_id] }, { action: action })
            return
        }
        const area = item.area || item
        if (!area) return
        let target = null
        if (area.id) {
            target = { area: area.id }
        } else {
            const ids = (area.lights || []).filter(l => l.available !== false && l.entity_id).map(l => l.entity_id)
            if (ids.length > 0) target = { entities: ids }
        }
        if (target && core.changeLights) core.changeLights(target, { action: action })
    }
    function toggleArea(area) { toggleLightItem(area) }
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

    // Refresh cameras, home lighting, clock, and agenda automatically as soon as Core connects on cold startup
    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onConnectionChanged() {
            if (screen.core.connected) {
                if (screen.core.watchHome) screen.core.watchHome(true)
                if (screen.core.refreshHome) screen.core.refreshHome()
                if (screen.core.refreshCameras) screen.core.refreshCameras()
                if (screen.core.refreshClock) screen.core.refreshClock()
                screen.refreshHomeAgenda()
            }
        }
    }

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

    // 1. Tactile Illuminated Room / Light Tile (warm lamp icon halo, brightness %, working HA toggle)
    component RoomLightTile: Rectangle {
        id: rTile
        required property var areaData
        readonly property int onCount: Number(areaData?.on || 0)
        readonly property bool isOn: onCount > 0
        readonly property int level: areaData?.level !== undefined ? Number(areaData.level) : screen.areaBrightness(areaData?.area || areaData)
        readonly property bool isSwitching: screen.togglingKey !== "" && screen.togglingKey === (areaData?.key || "")

        radius: 16
        clip: true
        color: isOn ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.11) : Qt.rgba(1, 1, 1, 0.03)
        border.width: isSwitching ? 1.5 : 1
        border.color: isSwitching ? Theme.cyan
                    : isOn ? Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.44)
                    : Qt.rgba(1, 1, 1, 0.08)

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
                    text: rTile.isSwitching ? "···" : (rTile.isOn ? (rTile.level + "%") : "OFF")
                    font.family: Theme.mono
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    color: rTile.isSwitching ? Theme.cyan : rTile.isOn ? Theme.champagne : Theme.muted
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
                text: rTile.areaData?.offline ? "Offline"
                    : rTile.isSwitching ? "Updating…"
                    : rTile.areaData?.kind === "light" ? (rTile.areaData.subtitle || (rTile.isOn ? "On" : "Off"))
                    : rTile.isOn ? (rTile.onCount + " lit") : "Off"
                font.pixelSize: 11
                color: rTile.isSwitching ? Theme.cyan : Theme.muted
                elide: Text.ElideRight
            }
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: screen.toggleLightItem(rTile.areaData)
            onPressAndHold: screen.navigate("lighting")
        }
        Accessible.role: Accessible.Button
        Accessible.name: (rTile.areaData?.name || "Room") + " lighting, " + (rTile.isOn ? (rTile.level + "% on") : "off")
    }

    // 2. Front-and-center RELAY Intercom Card (taller with large breathing circular red-glow push button, no text on button)
    component RelayHeroBar: Rectangle {
        id: rBar
        implicitHeight: 82
        Layout.preferredHeight: 82
        Layout.minimumHeight: 82
        radius: 18
        clip: false
        color: rBarTap.pressed
               ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20)
               : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.09)
        border.width: 1.5
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.48)

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16; anchors.rightMargin: 16
            spacing: 14
            Rectangle {
                width: 40; height: 40; radius: 20
                color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.18)
                border.width: 1; border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                Glyph { anchors.centerIn: parent; width: 19; height: 19; name: "signal"; ink: Theme.cyan }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 2
                TerminalText { Layout.fillWidth: true; text: "RELAY INTERCOM"; font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold; font.letterSpacing: 1.8; elide: Text.ElideRight }
                TerminalText { Layout.fillWidth: true; text: screen.relaySummary; font.pixelSize: 13; color: Theme.cyan; elide: Text.ElideRight }
            }

            // Large circular breathing button with soft red shadow halo (no text label on button)
            Item {
                Layout.preferredWidth: 64; Layout.preferredHeight: 64
                Layout.alignment: Qt.AlignVCenter

                // Outer breathing crimson shadow halo
                Rectangle {
                    id: redAura
                    anchors.centerIn: parent
                    width: 66; height: 66; radius: 33
                    color: Qt.rgba(0.95, 0.22, 0.30, 0.30)
                    SequentialAnimation on scale {
                        running: Theme.motion && rBar.visible && !rBarTap.pressed
                        loops: Animation.Infinite
                        NumberAnimation { from: 0.94; to: 1.18; duration: 2200; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.18; to: 0.94; duration: 2200; easing.type: Easing.InOutSine }
                    }
                    SequentialAnimation on opacity {
                        running: Theme.motion && rBar.visible && !rBarTap.pressed
                        loops: Animation.Infinite
                        NumberAnimation { from: 0.35; to: 0.85; duration: 2200; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 0.85; to: 0.35; duration: 2200; easing.type: Easing.InOutSine }
                    }
                }

                // Inner breathing intercom circle
                Rectangle {
                    anchors.centerIn: parent
                    width: 56; height: 56; radius: 28
                    color: rBarTap.pressed ? "#E13B4B" : "#1C1420"
                    border.width: 2
                    border.color: rBarTap.pressed ? Theme.text : "#F04A5A"
                    scale: rBarTap.pressed ? 0.94 : 1.0
                    Behavior on scale { NumberAnimation { duration: 100 } }
                    Glyph {
                        anchors.centerIn: parent
                        width: 24; height: 24
                        name: "voice"
                        ink: rBarTap.pressed ? "#050A12" : "#FF6B7A"
                    }
                }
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

    // 6. Persistent Living ASTRA Intelligence Widget on Home (fixed-height containers — zero text wobble)
    component IntegratedAstraCard: Rectangle {
        id: aCard
        readonly property bool isActive: screen.assistant.recording || screen.assistant.busy || screen.assistant.stateLabel === "SPEAKING" || screen.assistant.handsFreeInteraction
        readonly property string orbMode: screen.astraState === "thinking" ? "reasoning" : screen.astraState
        implicitHeight: 114
        Layout.preferredHeight: 114
        Layout.minimumHeight: 114
        Layout.maximumHeight: 114
        radius: 18
        clip: true
        gradient: Gradient {
            GradientStop { position: 0.0; color: aCard.isActive ? "#0E1D31" : "#0A1422" }
            GradientStop { position: 1.0; color: "#070E19" }
        }
        border.width: aCard.isActive ? 1.5 : 1
        border.color: screen.assistant.recording ? Theme.champagne
                    : aCard.isActive ? Theme.cyan
                    : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.32)

        // Subtle atmospheric corner glow behind the orb
        Rectangle {
            width: 140; height: 140; radius: 70
            x: -24; y: (parent.height - height) / 2
            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, aCard.isActive ? 0.16 : 0.08)
        }

        // Whole card is tappable to talk/stop; press-and-hold opens full ASTRA view
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                if (screen.assistant.recording || screen.assistant.busy) screen.assistant.cancel()
                else if (screen.assistant.pushToTalk) screen.assistant.pushToTalk()
                else screen.navigate("voice")
            }
            onPressAndHold: screen.navigate("voice")
        }
        Accessible.role: Accessible.Button
        Accessible.name: aCard.isActive ? "Stop ASTRA" : "Talk to ASTRA"

        RowLayout {
            id: aCardCol
            anchors.fill: parent
            anchors.leftMargin: 16; anchors.rightMargin: 16
            anchors.topMargin: 12; anchors.bottomMargin: 12
            spacing: 26

            // Left: Persistent Animated Neural/Orbital ASTRA Core
            Item {
                Layout.preferredWidth: 84; Layout.preferredHeight: 84
                Layout.minimumWidth: 84; Layout.maximumWidth: 84
                Layout.alignment: Qt.AlignVCenter
                AstraOrb {
                    anchors.centerIn: parent
                    width: 82; height: 82
                    stateName: aCard.orbMode
                    level: screen.assistant.level || 0
                }
            }

            // Right: Fixed-height containers for Status, Equalizer/Waveform, and Response (zero bounce!)
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0
                Layout.fillHeight: true
                Layout.leftMargin: 8
                spacing: 4

                // Container 1: Fixed-height status header (18px)
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 18; Layout.minimumHeight: 18; Layout.maximumHeight: 18
                    RowLayout {
                        anchors.fill: parent; spacing: 8
                        Rectangle {
                            width: 7; height: 7; radius: 4
                            color: screen.assistant.recording ? Theme.champagne
                                 : aCard.isActive ? Theme.cyan
                                 : screen.core.connected ? Theme.success : Theme.warning
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: screen.assistant.recording ? "ASTRA · LISTENING"
                                : screen.assistant.stateLabel === "SPEAKING" ? "ASTRA · SPEAKING"
                                : screen.assistant.busy ? "ASTRA · REASONING"
                                : screen.core.connected ? "ASTRA · INTELLIGENCE READY" : "ASTRA · CORE OFFLINE"
                            font.family: Theme.display
                            font.pixelSize: 12; font.letterSpacing: 1.8; font.weight: Font.DemiBold
                            color: screen.assistant.recording ? Theme.champagne : Theme.cyan
                            elide: Text.ElideRight
                        }
                    }
                }

                // Container 2: Fixed-height equalizer / waveform stage (24px, clipped — never affects sibling layout)
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 24; Layout.minimumHeight: 24; Layout.maximumHeight: 24
                    clip: true

                    Waveform {
                        anchors.fill: parent
                        visible: screen.assistant.recording
                        active: screen.assistant.recording
                        level: screen.assistant.level
                    }

                    Item {
                        anchors.fill: parent
                        visible: !screen.assistant.recording
                        Repeater {
                            model: 12
                            delegate: Rectangle {
                                id: hBar
                                required property int index
                                x: 8 + index * 8
                                width: 3
                                radius: 1.5
                                anchors.verticalCenter: parent.verticalCenter
                                color: aCard.isActive ? Theme.cyan : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.50)
                                height: 6
                                SequentialAnimation on height {
                                    running: Theme.motion && aCard.visible && !screen.assistant.recording && screen.core.connected
                                    loops: Animation.Infinite
                                    NumberAnimation {
                                        to: aCard.isActive ? (12 + ((hBar.index * 5) % 10)) : (6 + ((hBar.index * 3) % 10))
                                        duration: (aCard.isActive ? 260 : 920) + (hBar.index % 4) * (aCard.isActive ? 85 : 210)
                                        easing.type: Easing.InOutSine
                                    }
                                    NumberAnimation {
                                        to: aCard.isActive ? 4 : 3
                                        duration: (aCard.isActive ? 260 : 920) + (hBar.index % 3) * (aCard.isActive ? 80 : 200)
                                        easing.type: Easing.InOutSine
                                    }
                                }
                            }
                        }
                    }
                }

                // Container 3: Fixed-height response / prompt area (38px — never shifts)
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38; Layout.minimumHeight: 38; Layout.maximumHeight: 38
                    clip: true
                    TerminalText {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        text: screen.assistant.recording
                              ? (screen.assistant.recognizedCommand || "Listening — speak naturally…")
                              : screen.assistant.busy
                                ? (screen.assistant.message || "Reasoning…")
                                : screen.latestResponse !== ""
                                  ? ("“" + screen.latestResponse + "”")
                                  : "Tap to speak with ASTRA."
                        font.pixelSize: 13
                        color: aCard.isActive ? Theme.text : Theme.titanium
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }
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
                    AstraOrb {
                        anchors.centerIn: parent
                        width: 138; height: 138
                        stateName: screen.astraState === "thinking" ? "reasoning" : screen.astraState
                        level: screen.assistant.level || 0
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (screen.assistant.recording || screen.assistant.busy) screen.assistant.cancel()
                            else if (screen.assistant.pushToTalk) screen.assistant.pushToTalk()
                            else screen.navigate("voice")
                        }
                    }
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

                    // Live HLS stream (production — hideHeader prevents overlapping controls with Guardian HUD)
                    Loader {
                        id: guardianLiveLoader
                        anchors.fill: parent
                        active: screen.layoutMode === "guardian" && screen.liveStreamAllowed
                        sourceComponent: LiveCameraView {
                            initialEntity: screen.featuredEntity
                            initialName: screen.featuredName
                            preview: true
                            hideHeader: true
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

                    // Single clean, non-overlapping top HUD bar (Name+LIVE left; Audio, SENTINEL, Fullscreen spaced right)
                    RowLayout {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        anchors.margins: 10; spacing: 8

                        // Camera Name + LIVE badge (shrinks/elides cleanly before ever colliding with right controls)
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.maximumWidth: gCamLbl.implicitWidth + 24
                            Layout.minimumWidth: 100
                            height: 30; radius: 15
                            color: Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
                            RowLayout {
                                id: gCamLbl
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                spacing: 6
                                Rectangle { width: 7; height: 7; radius: 4; color: Theme.success }
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: screen.featuredName.toUpperCase()
                                    font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 0.9
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }

                        // Always-visible Volume / Mute button on Home live camera feed
                        Rectangle {
                            id: gMuteBtn
                            readonly property var camView: guardianLiveLoader.item
                            readonly property bool audioOn: !!camView && !camView.isMuted
                            visible: screen.featuredEntity !== "" && Theme.homeCameraMode === "live"
                            height: 30; implicitWidth: gMuteRow.implicitWidth + 18; radius: 15
                            color: audioOn
                                   ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
                                   : Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1
                            border.color: audioOn ? Theme.cyan : Qt.rgba(1, 1, 1, 0.22)
                            RowLayout {
                                id: gMuteRow; anchors.centerIn: parent; spacing: 5
                                Glyph {
                                    width: 13; height: 13
                                    name: "audio"
                                    ink: gMuteBtn.audioOn ? Theme.cyan : Theme.muted
                                }
                                TerminalText {
                                    text: (gMuteBtn.camView && gMuteBtn.camView.live && !gMuteBtn.camView.hasAudio)
                                          ? "NO AUDIO"
                                          : gMuteBtn.audioOn ? "AUDIO ON" : "MUTED"
                                    font.pixelSize: 11; font.weight: Font.DemiBold
                                    color: gMuteBtn.audioOn ? Theme.cyan : Theme.titanium
                                }
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                enabled: !!gMuteBtn.camView && (!gMuteBtn.camView.live || gMuteBtn.camView.hasAudio)
                                onClicked: gMuteBtn.camView.toggleMute()
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: gMuteBtn.audioOn ? "Mute camera audio" : "Unmute camera audio"
                        }

                        // Independent SENTINEL Arm / Disarm pill for this camera
                        Rectangle {
                            id: gSentinelBtn
                            readonly property bool armed: screen.featuredEntity !== "" && screen.core.cameraMonitoring && screen.core.monitoredCamera === screen.featuredEntity
                            visible: screen.featuredEntity !== ""
                            height: 30; implicitWidth: gSentLbl.implicitWidth + 18; radius: 15
                            color: armed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28) : Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1; border.color: armed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.18)
                            RowLayout {
                                id: gSentLbl; anchors.centerIn: parent; spacing: 5
                                Rectangle { width: 6; height: 6; radius: 3; color: gSentinelBtn.armed ? Theme.cyan : Theme.muted }
                                TerminalText {
                                    text: gSentinelBtn.armed ? "SENTINEL ON" : "SENTINEL"
                                    font.pixelSize: 11; font.weight: Font.DemiBold
                                    color: gSentinelBtn.armed ? Theme.cyan : Theme.titanium
                                }
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (gSentinelBtn.armed) {
                                        screen.core.cameraMonitoring = false
                                    } else {
                                        screen.core.monitoredCamera = screen.featuredEntity
                                        screen.core.cameraMonitoring = true
                                    }
                                }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: gSentinelBtn.armed ? "Disarm SENTINEL" : "Arm SENTINEL on this camera"
                        }

                        // Fullscreen pill
                        Rectangle {
                            visible: screen.featuredEntity !== ""
                            height: 30; implicitWidth: 86; radius: 15
                            color: Qt.rgba(0.02, 0.05, 0.09, 0.84)
                            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.18)
                            TerminalText { anchors.centerIn: parent; text: "Fullscreen"; font.pixelSize: 11; font.weight: Font.Medium }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.openCameraFullscreen(screen.featuredEntity, screen.featuredName) }
                            Accessible.role: Accessible.Button; Accessible.name: "Open fullscreen camera"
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
                                font.family: Theme.display; font.pixelSize: Math.min(64, Math.max(46, screen.width * 0.042))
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

                    // Branded ASTRA HORIZON Logo Crest on the right side next to the time
                    RowLayout {
                        Layout.alignment: Qt.AlignVCenter | Qt.AlignRight
                        spacing: 10
                        Canvas {
                            width: 44; height: 44
                            onPaint: {
                                const ctx = getContext("2d")
                                ctx.reset()
                                const cx = 22, cy = 22
                                // Outer geometric star/orbital ring
                                ctx.strokeStyle = "#80DEF4"
                                ctx.lineWidth = 1.6
                                ctx.beginPath(); ctx.arc(cx, cy, 19, 0, Math.PI * 2); ctx.stroke()
                                // Stylized 'A' chevron spire
                                ctx.strokeStyle = "#F1F6FA"
                                ctx.lineWidth = 2.2
                                ctx.lineJoin = "round"
                                ctx.beginPath()
                                ctx.moveTo(cx - 10, cy + 10)
                                ctx.lineTo(cx, cy - 12)
                                ctx.lineTo(cx + 10, cy + 10)
                                ctx.stroke()
                                // Horizon crossbar + glowing core dot
                                ctx.strokeStyle = "#DFB981"
                                ctx.lineWidth = 1.8
                                ctx.beginPath()
                                ctx.moveTo(cx - 7, cy + 3)
                                ctx.lineTo(cx + 7, cy + 3)
                                ctx.stroke()
                                ctx.fillStyle = "#80DEF4"
                                ctx.beginPath(); ctx.arc(cx, cy - 12, 2.4, 0, Math.PI * 2); ctx.fill()
                            }
                        }
                        ColumnLayout {
                            spacing: 0
                            Text {
                                text: "ASTRA"
                                font.family: Theme.display
                                font.pixelSize: 22
                                font.weight: Font.DemiBold
                                font.letterSpacing: 4.0
                                color: Theme.text
                            }
                            Text {
                                text: "HORIZON"
                                font.family: Theme.sans
                                font.pixelSize: 9
                                font.letterSpacing: 3.2
                                color: Theme.cyan
                            }
                        }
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
                    Layout.fillWidth: true; spacing: 12
                    TerminalText { text: "ROOM ILLUMINATION"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.muted; Layout.fillWidth: true }
                    TerminalText {
                        text: "Customize"
                        font.pixelSize: 12; color: Theme.titanium
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("settings") }
                    }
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
                    AstraOrb { anchors.centerIn: parent; width: 58; height: 58; stateName: screen.astraState === "thinking" ? "reasoning" : screen.astraState; level: screen.assistant.level || 0 }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: screen.assistant.pushToTalk ? screen.assistant.pushToTalk() : screen.navigate("voice")
                    }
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
                compact: true; implicitWidth: 42; implicitHeight: 42; stateName: screen.astraState === "thinking" ? "reasoning" : screen.astraState; level: screen.assistant.level || 0
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.assistant.pushToTalk ? screen.assistant.pushToTalk() : screen.navigate("voice") }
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
