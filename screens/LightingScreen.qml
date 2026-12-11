pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON 2051 — Spatial Luminescence Command Deck
// Outlandish, kinetic, touch-first futuristic lighting & room control:
// - Living Household Photonic Core Reactor (animated radial illumination dial + energy scene pods)
// - Sculptural Room Chambers with glowing animated Bulb Orbs, live % readouts, swipeable plasma dimmer bars, & live fixture dots
// - Fixture Bay with glowing RGB-accurate Bulb Icons, labels, % readouts, direct touch-drag dimmers & chromatic spectrum controls
Item {
    id: screen
    signal customizeRequested

    readonly property var core: VoiceController.core
    readonly property var dashboard: core.home
    readonly property var areas: dashboard.areas || []
    readonly property bool ready: core.connected && dashboard.status === "connected" && !core.homeBusy
    readonly property bool detailOpen: selectedKey !== ""
    readonly property bool allLights: selectedKey === "__all"
    readonly property var room: areas.find(area => (area.id || "__unassigned") === selectedKey)
    readonly property var lights: allLights ? areas.flatMap(area => area.lights || []) : (room?.lights || [])
    readonly property var available: lights.filter(light => light.available)
    readonly property var floors: {
        const unique = new Map()
        for (const area of areas)
            if (area.floor_id && area.floor_name) unique.set(area.floor_id, area.floor_name)
        return [{ id: "", name: "All Floors" }, ...Array.from(unique, ([id, name]) => ({ id, name }))]
    }
    readonly property var visibleAreas: floors.some(floor => floor.id === floorId) && floorId
        ? areas.filter(area => area.floor_id === floorId) : areas
    readonly property int totalLightsCount: {
        let n = 0; for (const a of areas) n += Number(a.count || (a.lights ? a.lights.length : 0)); return n
    }
    readonly property int totalOnCount: {
        let n = 0; for (const a of areas) n += Number(a.on || 0); return n
    }
    readonly property int activeZonesCount: {
        let n = 0; for (const a of areas) if (Number(a.on || 0) > 0) n++; return n
    }
    readonly property int houseAvgBrightness: {
        let sum = 0; let count = 0
        for (const a of areas) {
            for (const l of (a.lights || [])) {
                if (l.state === "on" && l.brightness_percent !== null && l.brightness_percent !== undefined) {
                    sum += Number(l.brightness_percent); count++
                }
            }
        }
        return count > 0 ? Math.round(sum / count) : (totalOnCount > 0 ? 100 : 0)
    }

    readonly property bool lightOpen: selectedLightId !== ""
    readonly property var selectedLight: lights.find(light => light.entity_id === selectedLightId)
    property string selectedLightId: ""
    property string selectedKey: ""
    property string floorId: ""
    property string activeQuickScene: ""

    Component.onCompleted: {
        if (core.watchHome) core.watchHome(true)
        if (core.connected && core.refreshHome) core.refreshHome()
    }
    Component.onDestruction: if (core.watchHome) core.watchHome(false)

    function resetNavigation() {
        selectedLightId = ""; selectedKey = ""; floorId = ""
    }
    function openRoom(key) {
        selectedLightId = ""
        selectedKey = key
    }
    function openLight(entity) {
        selectedLightId = (selectedLightId === entity) ? "" : entity
    }
    function backToRooms() {
        if (lightOpen) { selectedLightId = ""; return }
        selectedKey = ""
    }
    function areaTarget(area) {
        if (area?.id) return { area: area.id }
        const ids = (area?.lights || []).filter(l => l.available !== false && l.entity_id).map(l => l.entity_id)
        return { entities: ids }
    }
    function areaBrightness(area) {
        const onLights = (area?.lights || []).filter(l => l.state === "on" && l.brightness_percent !== null && l.brightness_percent !== undefined)
        if (onLights.length > 0) {
            let sum = 0; for (const l of onLights) sum += Number(l.brightness_percent)
            return Math.round(sum / onLights.length)
        }
        return Number(area?.on || 0) > 0 ? 100 : 0
    }
    function lightColor(l) {
        if (!l || l.state !== "on") return Theme.muted
        if (l.rgb_color && l.rgb_color.length === 3)
            return Qt.rgba(l.rgb_color[0] / 255, l.rgb_color[1] / 255, l.rgb_color[2] / 255, 1.0)
        return Theme.accent
    }
    function lightPercent(l) {
        if (!l || l.state !== "on") return 0
        if (l.brightness_percent !== null && l.brightness_percent !== undefined) return Math.round(Number(l.brightness_percent))
        if (l.brightness !== null && l.brightness !== undefined) return Math.round(Number(l.brightness) * 100 / 255)
        return 100
    }
    function powerRoom(action) {
        const target = allLights ? { all_lights: true } : room?.id ? { area: room.id }
            : { entities: available.map(light => light.entity_id) }
        core.changeLights(target, { action: action })
    }
    function runQuickScene(name) {
        activeQuickScene = name
        if (name === "all_off") core.changeLights({ all_lights: true }, { action: "off" })
        else if (name === "night") core.changeLights({ all_lights: true }, { action: "brightness", brightness: 18 })
        else if (name === "evening") core.changeLights({ all_lights: true }, { action: "brightness", brightness: 60 })
        else if (name === "bright") core.changeLights({ all_lights: true }, { action: "brightness", brightness: 100 })
    }

    // Reusable 2051 Glowing Photonic Bulb Icon (drawn with crisp glass bulb, radiant rays & filament)
    component PhotonicBulb: Item {
        id: bulb
        property bool lit: false
        property color glowColor: Theme.accent
        property real intensity: 1.0
        implicitWidth: 52; implicitHeight: 52

        // Breathing outer photonic halo when lit
        Rectangle {
            visible: bulb.lit
            anchors.centerIn: parent
            width: parent.width * 1.18
            height: width
            radius: width / 2
            color: Qt.rgba(bulb.glowColor.r, bulb.glowColor.g, bulb.glowColor.b, 0.22 * Math.max(0.35, bulb.intensity))
            SequentialAnimation on scale {
                running: Theme.motion && bulb.visible && bulb.lit
                loops: Animation.Infinite
                NumberAnimation { from: 0.94; to: 1.12; duration: 2000; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.12; to: 0.94; duration: 2000; easing.type: Easing.InOutSine }
            }
        }

        // Circular chamber bezel
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.88
            height: width
            radius: width / 2
            color: bulb.lit
                   ? Qt.rgba(bulb.glowColor.r, bulb.glowColor.g, bulb.glowColor.b, 0.20)
                   : Qt.rgba(1, 1, 1, 0.04)
            border.width: bulb.lit ? 2 : 1
            border.color: bulb.lit ? bulb.glowColor : Qt.rgba(1, 1, 1, 0.16)
        }

        // Crisp vector light bulb + glowing filament + rays
        Canvas {
            anchors.fill: parent
            property bool isLit: bulb.lit
            property color col: bulb.glowColor
            onIsLitChanged: requestPaint()
            onColChanged: requestPaint()
            onWidthChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const cx = width / 2, cy = height / 2
                const r = Math.min(width, height) * 0.20

                // Radiant light rays when ON
                if (isLit) {
                    ctx.strokeStyle = String(col)
                    ctx.lineWidth = 1.6
                    ctx.lineCap = "round"
                    for (let i = 0; i < 6; i++) {
                        const a = (-Math.PI * 0.88) + (i / 5) * (Math.PI * 0.76)
                        ctx.beginPath()
                        ctx.moveTo(cx + Math.cos(a) * (r * 1.45), (cy - 2) + Math.sin(a) * (r * 1.45))
                        ctx.lineTo(cx + Math.cos(a) * (r * 1.92), (cy - 2) + Math.sin(a) * (r * 1.92))
                        ctx.stroke()
                    }
                }

                // Bulb glass dome
                ctx.beginPath()
                ctx.arc(cx, cy - 3, r, Math.PI * 0.78, Math.PI * 2.22, false)
                ctx.lineTo(cx + r * 0.52, cy + r * 0.95)
                ctx.lineTo(cx - r * 0.52, cy + r * 0.95)
                ctx.closePath()
                if (isLit) {
                    ctx.fillStyle = String(Qt.rgba(col.r, col.g, col.b, 0.45))
                    ctx.fill()
                }
                ctx.strokeStyle = isLit ? String(col) : String(Theme.muted)
                ctx.lineWidth = 2.0
                ctx.stroke()

                // Filament spark inside bulb when lit
                if (isLit) {
                    ctx.fillStyle = "#FFFFFF"
                    ctx.beginPath()
                    ctx.arc(cx, cy - 3, r * 0.34, 0, Math.PI * 2)
                    ctx.fill()
                }

                // Screw base
                ctx.strokeStyle = isLit ? String(Theme.text) : String(Theme.muted)
                ctx.lineWidth = 1.8
                ctx.beginPath()
                ctx.moveTo(cx - r * 0.42, cy + r * 1.22)
                ctx.lineTo(cx + r * 0.42, cy + r * 1.22)
                ctx.moveTo(cx - r * 0.28, cy + r * 1.50)
                ctx.lineTo(cx + r * 0.28, cy + r * 1.50)
                ctx.stroke()
            }
        }
    }

    // Reusable 2051 Plasma Touch-Scrub Dimmer Bar (drag anywhere to dim smoothly!)
    component PlasmaDimmer: Item {
        id: plasma
        property int value: 0
        property bool active: false
        property bool interactive: true
        property color barColor: Theme.accent
        signal commit(int newValue)

        property bool dragging: false
        property int dragValue: value
        readonly property int shownValue: dragging ? dragValue : value

        implicitHeight: 34

        Rectangle {
            id: track
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left; anchors.right: parent.right
            height: 16
            radius: 8
            clip: true
            color: Qt.rgba(1, 1, 1, 0.06)
            border.width: 1
            border.color: plasma.dragging ? plasma.barColor : Qt.rgba(1, 1, 1, 0.12)

            // Glowing plasma fill
            Rectangle {
                anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                width: Math.max(0, parent.width * (plasma.shownValue / 100.0))
                radius: 8
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Qt.rgba(plasma.barColor.r, plasma.barColor.g, plasma.barColor.b, 0.55) }
                    GradientStop { position: 1.0; color: plasma.barColor }
                }
                Behavior on width { enabled: !plasma.dragging; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            }

            // Subtle holographic calibration notches
            Row {
                anchors.fill: parent
                Repeater {
                    model: 9
                    delegate: Item {
                        width: track.width / 10
                        height: track.height
                        Rectangle {
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                            width: 1; height: 6
                            color: Qt.rgba(0, 0, 0, 0.35)
                        }
                    }
                }
            }
        }

        // Glowing orb thumb
        Rectangle {
            visible: plasma.shownValue > 0 || plasma.dragging
            y: (parent.height - height) / 2
            x: Math.max(0, Math.min(parent.width - width, (parent.width - width) * (plasma.shownValue / 100.0)))
            width: 24; height: 24; radius: 12
            color: Theme.text
            border.width: 3
            border.color: plasma.barColor
            scale: plasma.dragging ? 1.22 : 1.0
            Behavior on scale { NumberAnimation { duration: 100 } }
        }

        MouseArea {
            anchors.fill: parent
            enabled: plasma.interactive
            cursorShape: Qt.PointingHandCursor
            function updateFromX(mx) {
                const pct = Math.max(0, Math.min(100, Math.round((mx / Math.max(1, width)) * 100)))
                plasma.dragValue = pct
            }
            onPressed: mouse => { plasma.dragging = true; updateFromX(mouse.x) }
            onPositionChanged: mouse => { if (plasma.dragging) updateFromX(mouse.x) }
            onReleased: {
                if (plasma.dragging) {
                    const finalVal = plasma.dragValue
                    plasma.dragging = false
                    plasma.commit(finalVal)
                }
            }
            onCanceled: plasma.dragging = false
        }
    }

    // =========================================================================
    // 2051 SPATIAL LUMINESCENCE BACKDROP (Holographic arcs + reactive light field)
    // =========================================================================
    Canvas {
        anchors.fill: parent
        property string themePreset: Theme.preset
        property int glowPct: screen.houseAvgBrightness
        onThemePresetChanged: requestPaint()
        onGlowPctChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return

            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, String(Theme.bgTop))
            bg.addColorStop(0.55, String(Theme.bgMid))
            bg.addColorStop(1.0, String(Theme.bgBottom))
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            // Reactive atmospheric glow behind the left Photonic Reactor
            const rx = w * 0.18, ry = h * 0.42, rr = Math.min(w, h) * 0.58
            const aura = ctx.createRadialGradient(rx, ry, 10, rx, ry, rr)
            aura.addColorStop(0.0, String(Theme.auraPrimary))
            aura.addColorStop(0.55, String(Theme.auraSecondary))
            aura.addColorStop(1.0, "rgba(0,0,0,0.0)")
            ctx.fillStyle = aura
            ctx.fillRect(0, 0, w, h)

            // Subtle 2051 concentric holographic spatial grid arcs
            ctx.strokeStyle = String(Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.06))
            ctx.lineWidth = 1
            for (let i = 1; i <= 4; i++) {
                ctx.beginPath()
                ctx.arc(rx, ry, rr * (0.28 * i), 0, Math.PI * 2)
                ctx.stroke()
            }
        }
    }

    // =========================================================================
    // VIEW 1: 2051 SPATIAL ENVIRONMENT OVERVIEW (Reactor Left + Room Pods Right)
    // =========================================================================
    RowLayout {
        visible: !screen.detailOpen
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24
        anchors.topMargin: 16; anchors.bottomMargin: 14
        spacing: 24

        // LEFT (33%): HOUSEHOLD PHOTONIC CORE REACTOR + RADIANT SCENE ORBS
        Rectangle {
            Layout.preferredWidth: Math.min(370, Math.max(290, screen.width * 0.32))
            Layout.fillHeight: true
            radius: 24
            clip: true
            color: Qt.rgba(Theme.panel.r, Theme.panel.g, Theme.panel.b, 0.58)
            border.width: 1
            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 14

                // Reactor Header
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 1
                        TerminalText { text: "LUMINESCENCE CORE"; font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold; font.letterSpacing: 2.4; color: Theme.cyan }
                        TerminalText { text: screen.activeZonesCount + " of " + screen.areas.length + " chambers illuminated"; font.pixelSize: 12; color: Theme.muted }
                    }
                    IconControl {
                        glyphName: "refresh"
                        Accessible.name: "Refresh home controls"
                        enabled: screen.core.connected
                        onClicked: { screen.core.refreshHome(); screen.core.refreshCameras() }
                    }
                }

                // MASSIVE ANIMATED PHOTONIC REACTOR DIAL
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 200

                    // Rotating outer telemetry ring
                    Item {
                        anchors.centerIn: parent
                        readonly property real sz: Math.min(parent.width, parent.height) * 0.94
                        width: sz; height: sz

                        Rectangle {
                            anchors.fill: parent; radius: width / 2
                            color: "transparent"
                            border.width: 1
                            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.25)
                        }
                        Rectangle {
                            width: 7; height: 7; radius: 4; color: Theme.cyan
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: parent.top; anchors.topMargin: -3.5
                        }
                        RotationAnimation on rotation {
                            running: Theme.motion && screen.visible && !screen.detailOpen
                            from: 0; to: 360; duration: 18000; loops: Animation.Infinite
                        }
                    }

                    // Segmented Radial Photon Arc Gauge
                    Canvas {
                        id: reactorCanvas
                        anchors.centerIn: parent
                        readonly property real sz: Math.min(parent.width, parent.height) * 0.84
                        width: sz; height: sz
                        property int pct: screen.houseAvgBrightness
                        property int onLights: screen.totalOnCount
                        property string themePreset: Theme.preset
                        onPctChanged: requestPaint()
                        onOnLightsChanged: requestPaint()
                        onThemePresetChanged: requestPaint()
                        onWidthChanged: requestPaint()
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.reset()
                            const cx = width / 2, cy = height / 2
                            const r = Math.min(width, height) / 2 - 12
                            if (r <= 10) return

                            // 36 segmented energy ticks around the reactor
                            const segs = 36
                            const litSegs = Math.round((pct / 100.0) * segs)
                            for (let i = 0; i < segs; i++) {
                                const ang = -Math.PI / 2 + (i / segs) * Math.PI * 2
                                const active = i < litSegs
                                const r1 = r * (active ? 0.78 : 0.84)
                                const r2 = r
                                ctx.strokeStyle = active
                                    ? (i % 3 === 0 ? String(Theme.cyan) : String(Theme.accent))
                                    : String(Qt.rgba(1, 1, 1, 0.12))
                                ctx.lineWidth = active ? 3.4 : 1.6
                                ctx.lineCap = "round"
                                ctx.beginPath()
                                ctx.moveTo(cx + Math.cos(ang) * r1, cy + Math.sin(ang) * r1)
                                ctx.lineTo(cx + Math.cos(ang) * r2, cy + Math.sin(ang) * r2)
                                ctx.stroke()
                            }

                            // Inner luminous core aura
                            const coreR = r * 0.66
                            const g = ctx.createRadialGradient(cx, cy, 4, cx, cy, coreR)
                            g.addColorStop(0.0, String(Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, onLights > 0 ? 0.28 : 0.06)))
                            g.addColorStop(1.0, "rgba(0,0,0,0.0)")
                            ctx.fillStyle = g
                            ctx.beginPath(); ctx.arc(cx, cy, coreR, 0, Math.PI * 2); ctx.fill()
                        }
                    }

                    // Center live percentage & bulb counter
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 0
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: screen.houseAvgBrightness + "%"
                            font.family: Theme.display
                            font.pixelSize: 48
                            font.weight: Font.Bold
                            color: screen.totalOnCount > 0 ? Theme.text : Theme.muted
                        }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: screen.totalOnCount + " / " + screen.totalLightsCount + " BULBS LIT"
                            font.family: Theme.sans
                            font.pixelSize: 11
                            font.letterSpacing: 1.8
                            color: screen.totalOnCount > 0 ? Theme.accent : Theme.muted
                        }
                    }
                }

                // 2051 SCENE ENERGY ORBS (4 glowing tactical atmosphere modes)
                TerminalText { text: "ATMOSPHERE PRESETS"; font.pixelSize: 11; font.letterSpacing: 2.0; color: Theme.muted }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    rowSpacing: 10; columnSpacing: 10

                    Repeater {
                        model: [
                            { id: "all_off", label: "Blackout", sub: "0%", glow: Theme.muted },
                            { id: "night", label: "Night Glow", sub: "18%", glow: Theme.violet },
                            { id: "evening", label: "Lounge", sub: "60%", glow: Theme.accent },
                            { id: "bright", label: "Solar Max", sub: "100%", glow: Theme.cyan }
                        ]
                        delegate: Rectangle {
                            id: scPod
                            required property var modelData
                            readonly property bool chosen: screen.activeQuickScene === modelData.id
                            Layout.fillWidth: true; Layout.preferredHeight: 58; radius: 16
                            color: scTap.pressed
                                   ? Qt.rgba(modelData.glow.r, modelData.glow.g, modelData.glow.b, 0.28)
                                   : chosen
                                     ? Qt.rgba(modelData.glow.r, modelData.glow.g, modelData.glow.b, 0.18)
                                     : Qt.rgba(1, 1, 1, 0.04)
                            border.width: chosen ? 1.5 : 1
                            border.color: chosen ? modelData.glow : Qt.rgba(1, 1, 1, 0.10)
                            opacity: screen.ready && screen.totalLightsCount > 0 ? 1.0 : 0.45

                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 10
                                Rectangle {
                                    width: 12; height: 12; radius: 6
                                    color: scPod.modelData.glow
                                    Rectangle {
                                        anchors.centerIn: parent; width: 22; height: 22; radius: 11
                                        color: Qt.rgba(scPod.modelData.glow.r, scPod.modelData.glow.g, scPod.modelData.glow.b, 0.22)
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 0
                                    TerminalText { text: scPod.modelData.label; font.family: Theme.display; font.pixelSize: 14; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                    TerminalText { text: scPod.modelData.sub; font.family: Theme.mono; font.pixelSize: 11; color: Theme.muted }
                                }
                            }
                            MouseArea {
                                id: scTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                enabled: screen.ready && screen.totalLightsCount > 0
                                onClicked: screen.runQuickScene(scPod.modelData.id)
                            }
                        }
                    }
                }

                // Open All Individual Fixtures Button
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 46; radius: 23
                    color: allTap.pressed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28) : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                    border.width: 1.5; border.color: Theme.cyan
                    RowLayout {
                        anchors.centerIn: parent; spacing: 8
                        Glyph { width: 16; height: 16; name: "light"; ink: Theme.cyan }
                        TerminalText { text: "ALL INDIVIDUAL LIGHTS (" + screen.totalLightsCount + ")"; font.family: Theme.display; font.pixelSize: 13; font.weight: Font.DemiBold; font.letterSpacing: 1.4; color: Theme.cyan }
                    }
                    MouseArea { id: allTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.openRoom("__all") }
                }
            }
        }

        // RIGHT (67%): KINETIC ILLUMINATED ROOM CHAMBERS
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                TerminalText {
                    text: "SPATIAL CHAMBERS & ROOMS"
                    font.family: Theme.display
                    font.pixelSize: 14
                    font.letterSpacing: 2.4
                    color: Theme.titanium
                    Layout.fillWidth: true
                }
                TerminalText {
                    visible: text !== ""
                    text: screen.core.homeFeedback || ""
                    color: Theme.cyan
                    font.pixelSize: 12
                }
                // Floor filter pills
                RowLayout {
                    visible: screen.floors.length > 1
                    spacing: 6
                    Repeater {
                        model: screen.floors
                        delegate: Rectangle {
                            id: flPill
                            required property var modelData
                            readonly property bool active: screen.floorId === modelData.id
                            height: 30; implicitWidth: flLbl.implicitWidth + 22; radius: 15
                            color: active ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22) : Qt.rgba(1, 1, 1, 0.04)
                            border.width: 1; border.color: active ? Theme.cyan : Qt.rgba(1, 1, 1, 0.10)
                            TerminalText { id: flLbl; anchors.centerIn: parent; text: flPill.modelData.name; font.pixelSize: 12; color: flPill.active ? Theme.cyan : Theme.titanium }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.floorId = flPill.modelData.id }
                        }
                    }
                }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                GridLayout {
                    width: parent.width
                    columns: screen.width >= 1020 ? 2 : 1
                    columnSpacing: 16
                    rowSpacing: 16

                    Repeater {
                        model: screen.visibleAreas
                        delegate: Rectangle {
                            id: chamber
                            required property var modelData
                            readonly property int onCount: Number(modelData.on || 0)
                            readonly property int totalCount: Number(modelData.count || (modelData.lights ? modelData.lights.length : 0))
                            readonly property bool isOn: onCount > 0
                            readonly property int avgLevel: screen.areaBrightness(modelData)
                            readonly property string zoneKey: modelData.id || "__unassigned"

                            Layout.fillWidth: true
                            Layout.preferredHeight: 176
                            radius: 22
                            clip: true
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: chamber.isOn ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14) : Qt.rgba(Theme.panel.r, Theme.panel.g, Theme.panel.b, 0.55) }
                                GradientStop { position: 1.0; color: Qt.rgba(Theme.bgTop.r, Theme.bgTop.g, Theme.bgTop.b, 0.78) }
                            }
                            border.width: chamber.isOn ? 1.5 : 1
                            border.color: chamber.isOn ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.55) : Qt.rgba(1, 1, 1, 0.10)

                            // Ambient photonic wash proportional to room brightness
                            Rectangle {
                                anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                                width: chamber.isOn ? parent.width * Math.max(0.16, chamber.avgLevel / 100.0) : 0
                                opacity: 0.14
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: Theme.accent }
                                    GradientStop { position: 1.0; color: "transparent" }
                                }
                                Behavior on width { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                            }

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 10

                                // Top Row: Tappable Glowing Bulb Orb + Room Name + Big % + Open Fixtures Arrow
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 14

                                    // Interactive Glowing Bulb Orb (instant room ON/OFF!)
                                    PhotonicBulb {
                                        lit: chamber.isOn
                                        glowColor: Theme.accent
                                        intensity: Math.max(0.3, chamber.avgLevel / 100.0)
                                        width: 54; height: 54
                                        MouseArea {
                                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                            enabled: screen.ready
                                            onClicked: screen.core.changeLights(screen.areaTarget(chamber.modelData), { action: chamber.isOn ? "off" : "on" })
                                        }
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Toggle " + chamber.modelData.name + " lights"
                                    }

                                    // Room Title & Live Bulb Indicator Dots (tap opens individual lights in this room!)
                                    ColumnLayout {
                                        Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 4
                                        TerminalText {
                                            Layout.fillWidth: true
                                            text: chamber.modelData.name
                                            font.family: Theme.display
                                            font.pixelSize: 21
                                            font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        // Mini live bulb dots showing each fixture's real state/color
                                        Row {
                                            spacing: 6
                                            Repeater {
                                                model: (chamber.modelData.lights || []).slice(0, 8)
                                                delegate: Rectangle {
                                                    required property var modelData
                                                    width: 9; height: 9; radius: 5
                                                    color: modelData.state === "on" ? screen.lightColor(modelData) : Qt.rgba(1, 1, 1, 0.16)
                                                }
                                            }
                                            TerminalText {
                                                text: "  " + chamber.onCount + "/" + chamber.totalCount + " lit"
                                                font.pixelSize: 11; color: Theme.muted
                                            }
                                        }
                                        TapHandler { onTapped: screen.openRoom(chamber.zoneKey) }
                                    }

                                    // Oversized Glowing Percentage Readout + Open Arrow
                                    ColumnLayout {
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 0
                                        Text {
                                            Layout.alignment: Qt.AlignRight
                                            text: chamber.isOn ? (chamberDimmer.shownValue + "%") : "OFF"
                                            font.family: Theme.display
                                            font.pixelSize: 30
                                            font.weight: Font.Bold
                                            color: chamber.isOn ? Theme.accent : Theme.muted
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignRight
                                            text: "LIGHTS ›"
                                            font.family: Theme.sans
                                            font.pixelSize: 10
                                            font.letterSpacing: 1.4
                                            color: Theme.cyan
                                        }
                                        TapHandler { onTapped: screen.openRoom(chamber.zoneKey) }
                                    }
                                }

                                // Direct Touch-Drag Plasma Dimmer Bar
                                PlasmaDimmer {
                                    id: chamberDimmer
                                    Layout.fillWidth: true
                                    visible: !!chamber.modelData.can_dim
                                    interactive: screen.ready
                                    active: chamber.isOn
                                    value: chamber.isOn ? chamber.avgLevel : 0
                                    barColor: Theme.accent
                                    onCommit: val => {
                                        if (val <= 0) screen.core.changeLights(screen.areaTarget(chamber.modelData), { action: "off" })
                                        else screen.core.changeLights(screen.areaTarget(chamber.modelData), { action: "brightness", brightness: val })
                                    }
                                }

                                // For non-dimmable rooms, clean tactile Power + Inspect strip
                                RowLayout {
                                    Layout.fillWidth: true
                                    visible: !chamber.modelData.can_dim
                                    spacing: 10
                                    TerminalButton {
                                        text: chamber.isOn ? "Power Off" : "Illuminate"
                                        primary: !chamber.isOn
                                        implicitHeight: 34
                                        enabled: screen.ready
                                        onClicked: screen.core.changeLights(screen.areaTarget(chamber.modelData), { action: chamber.isOn ? "off" : "on" })
                                    }
                                    Item { Layout.fillWidth: true }
                                    TerminalButton { text: "Inspect"; subtle: true; implicitHeight: 34; onClicked: screen.openRoom(chamber.zoneKey) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // VIEW 2: 2051 FIXTURE BAY (Individual Lights with Glowing Bulbs, Labels & %)
    // =========================================================================
    ColumnLayout {
        visible: screen.detailOpen
        anchors.fill: parent
        anchors.leftMargin: 26; anchors.rightMargin: 26
        anchors.topMargin: 16; anchors.bottomMargin: 14
        spacing: 16

        // Top Fixture Bay Header
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            TerminalButton {
                text: "← Chambers"
                subtle: true
                onClicked: screen.backToRooms()
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 1
                TerminalText {
                    text: (screen.allLights ? "ALL HOUSEHOLD FIXTURES" : (screen.room?.name || "ROOM")).toUpperCase()
                    font.family: Theme.display; font.pixelSize: 24; font.weight: Font.Medium; font.letterSpacing: 2.4
                }
                TerminalText {
                    text: screen.lights.filter(l => l.state === "on").length + " of " + screen.lights.length + " lights active · Tap any bulb to toggle or drag its energy bar"
                    font.pixelSize: 12; color: Theme.muted
                }
            }

            TerminalButton { text: "All On"; primary: true; enabled: screen.ready && screen.available.length > 0; onClicked: screen.powerRoom("on") }
            TerminalButton { text: "All Off"; subtle: true; enabled: screen.ready && screen.available.length > 0; onClicked: screen.powerRoom("off") }
            IconControl { glyphName: "refresh"; enabled: screen.core.connected; onClicked: screen.core.refreshHome() }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20) }

        // Scrollable Grid of Kinetic Bulb Pods (Bulb Icon + Light Name + Big % + Plasma Dimmer + Expandable Color/Kelvin)
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            GridLayout {
                width: parent.width
                columns: screen.width >= 960 ? 2 : 1
                columnSpacing: 16
                rowSpacing: 16

                Repeater {
                    model: screen.lights
                    delegate: Rectangle {
                        id: fPod
                        required property var modelData
                        readonly property bool isOn: modelData.state === "on"
                        readonly property bool avail: modelData.available !== false
                        readonly property int pct: screen.lightPercent(modelData)
                        readonly property color lCol: screen.lightColor(modelData)
                        readonly property bool expanded: screen.selectedLightId === modelData.entity_id
                        readonly property bool hasAdvanced: !!(modelData.can_color || modelData.can_temperature)

                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        implicitHeight: podCol.implicitHeight + 32
                        radius: 20
                        clip: true
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: fPod.isOn ? Qt.rgba(fPod.lCol.r, fPod.lCol.g, fPod.lCol.b, 0.14) : Qt.rgba(Theme.panel.r, Theme.panel.g, Theme.panel.b, 0.55) }
                            GradientStop { position: 1.0; color: Qt.rgba(Theme.bgTop.r, Theme.bgTop.g, Theme.bgTop.b, 0.80) }
                        }
                        border.width: fPod.expanded ? 2 : (fPod.isOn ? 1.5 : 1)
                        border.color: fPod.expanded ? Theme.cyan
                                    : fPod.isOn ? Qt.rgba(fPod.lCol.r, fPod.lCol.g, fPod.lCol.b, 0.60)
                                    : Qt.rgba(1, 1, 1, 0.10)
                        opacity: fPod.avail ? 1.0 : 0.45

                        ColumnLayout {
                            id: podCol
                            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                            anchors.margins: 16
                            spacing: 12

                            // Primary Row: Glowing Bulb Icon + Light Label + Big Percentage Readout
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 14

                                PhotonicBulb {
                                    lit: fPod.isOn
                                    glowColor: fPod.lCol
                                    intensity: Math.max(0.3, fPod.pct / 100.0)
                                    width: 56; height: 56
                                    MouseArea {
                                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        enabled: screen.ready && fPod.avail
                                        onClicked: screen.core.changeLights({ entities: [fPod.modelData.entity_id] }, { action: fPod.isOn ? "off" : "on" })
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Toggle " + fPod.modelData.name
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 2
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: fPod.modelData.name || fPod.modelData.entity_id
                                        font.family: Theme.display
                                        font.pixelSize: 20
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        text: !fPod.avail ? "Unavailable"
                                            : fPod.isOn ? (fPod.modelData.color_temp_kelvin ? (fPod.modelData.color_temp_kelvin + " K · Active") : "Active")
                                            : "Standby"
                                        font.pixelSize: 12
                                        color: Theme.muted
                                    }
                                }

                                // Oversized Percentage Readout right next to the label
                                Text {
                                    text: !fPod.avail ? "—" : fPod.isOn ? (bulbDimmer.shownValue + "%") : "OFF"
                                    font.family: Theme.display
                                    font.pixelSize: 32
                                    font.weight: Font.Bold
                                    color: fPod.isOn ? fPod.lCol : Theme.muted
                                }

                                // Expand Color / Kelvin Spectrum pill (when supported)
                                Rectangle {
                                    visible: fPod.hasAdvanced
                                    height: 34; implicitWidth: 88; radius: 17
                                    color: fPod.expanded ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24) : Qt.rgba(1, 1, 1, 0.06)
                                    border.width: 1; border.color: fPod.expanded ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                                    TerminalText {
                                        anchors.centerIn: parent
                                        text: fPod.expanded ? "Hide" : "Spectrum"
                                        font.pixelSize: 12; font.weight: Font.DemiBold
                                        color: fPod.expanded ? Theme.cyan : Theme.titanium
                                    }
                                    MouseArea {
                                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        onClicked: screen.openLight(fPod.modelData.entity_id)
                                    }
                                }
                            }

                            // Direct Touch-Drag Plasma Dimmer Bar
                            PlasmaDimmer {
                                id: bulbDimmer
                                Layout.fillWidth: true
                                visible: !!fPod.modelData.can_dim
                                interactive: screen.ready && fPod.avail
                                active: fPod.isOn
                                value: fPod.pct
                                barColor: fPod.lCol
                                onCommit: val => {
                                    if (val <= 0) screen.core.changeLights({ entities: [fPod.modelData.entity_id] }, { action: "off" })
                                    else screen.core.changeLights({ entities: [fPod.modelData.entity_id] }, { action: "brightness", brightness: val })
                                }
                            }

                            // Inline Expanded 2051 Chromatic Spectrum & Kelvin Deck
                            LightControl {
                                Layout.fillWidth: true
                                visible: fPod.expanded
                                light: fPod.modelData
                                controlsEnabled: screen.ready
                                onChange: action => screen.core.changeLights({ entities: [fPod.modelData.entity_id] }, action)
                            }
                        }
                    }
                }
            }
        }
    }
}
