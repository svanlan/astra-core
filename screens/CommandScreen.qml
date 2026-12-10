pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Customizable 2051 Home (3 Per-Terminal Layouts)
// 1. Intelligence View: Prominent ASTRA visualization, time, contextual info & room controls (zero camera streams)
// 2. Guardian View: Persistent live featured camera (independent of SENTINEL armed camera), ASTRA, time & room controls
// 3. Surveillance View: Multi-camera monitoring (single live primary + low-power snapshots for Fire HD 10 safety) + ASTRA strip
Item {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool watchingHome: true
    property bool suppressed: false

    signal navigate(string section)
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
    readonly property var lights: core.home?.lights || []
    readonly property var cameras: core.cameras?.cameras || []
    readonly property var activeTimers: core.timers || []
    readonly property string nowPlaying: media.current?.title || ""
    readonly property string astraState: assistant.recording ? "listening"
                                       : assistant.speaking ? "speaking"
                                       : assistant.busy ? "reasoning"
                                       : "idle"

    // Pinned rooms respect existing HomeWidget slot0..slot3 preferences, falling back to first 3 areas
    readonly property var visibleAreas: {
        const slots = [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3].filter(s => s)
        if (slots.length > 0 && areas.length > 0) {
            const matched = slots.map(id => areas.find(a => (a.id || "__unassigned") === id)).filter(a => a)
            if (matched.length > 0) return matched.slice(0, 3)
        }
        return areas.slice(0, 3)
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
    readonly property bool liveStreamAllowed: screen.visible && !screen.suppressed && Theme.homeCameraMode === "live" && featuredEntity !== ""

    readonly property var favoriteList: {
        const catalog = {
            clock: { label: "Clock Studio", route: "clock" },
            agenda: { label: "Agenda", route: "agenda" },
            cinema: { label: "Cinema", route: "cinema" },
            audio: { label: "Music", route: "audio" },
            cameras: { label: "Cameras", route: "cameras" },
            downloads: { label: "Downloads", route: "downloads" }
        }
        return Theme.homeFavorites.split(",").map(k => catalog[k.trim()]).filter(x => x)
    }

    Component.onCompleted: {
        if (core.watchHome) core.watchHome(true)
        if (core.connected) {
            if (core.refreshHome) core.refreshHome()
            if (core.refreshCameras) core.refreshCameras()
            if (core.refreshClock) core.refreshClock()
        }
    }
    Component.onDestruction: if (core.watchHome) core.watchHome(false)

    // Continuous 2051 atmospheric canvas (Fire HD 10 GPU-safe)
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
            bg.addColorStop(0.0, "#050910")
            bg.addColorStop(0.55, "#080F1A")
            bg.addColorStop(1.0, "#0B1524")
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            const ox = mode === "guardian" ? w * 0.76 : mode === "surveillance" ? w * 0.50 : w * 0.28
            const oy = mode === "surveillance" ? h * 0.14 : h * 0.42
            const r = Math.min(w, h) * 0.52
            const aura = ctx.createRadialGradient(ox, oy, 10, ox, oy, r)
            aura.addColorStop(0.0, "rgba(168,153,237,0.16)")
            aura.addColorStop(0.5, "rgba(128,222,244,0.07)")
            aura.addColorStop(1.0, "rgba(5,9,16,0.0)")
            ctx.fillStyle = aura
            ctx.fillRect(0, 0, w, h)
        }
    }

    // Reusable luminous room illumination strip component
    Component {
        id: roomControlsComp
        ColumnLayout {
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "ROOM LIGHTS"
                    font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 2.0; color: Theme.titanium
                    Layout.fillWidth: true
                }
                Text {
                    readonly property int onCount: screen.lights.filter(l => l.on).length
                    text: screen.lights.length > 0 ? (onCount + " / " + screen.lights.length + " lit  ·  All →") : "All Rooms →"
                    font.family: Theme.sans; font.pixelSize: 14; color: Theme.glacier
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("lighting") }
                }
            }

            Repeater {
                model: screen.visibleAreas.length > 0 ? screen.visibleAreas : [{ id: "", name: "Lighting unavailable", on_count: 0, offline: true }]
                delegate: Item {
                    id: rStrip
                    required property var modelData
                    readonly property bool isOn: (modelData.on_count || 0) > 0
                    readonly property real fillRatio: modelData.offline ? 0 : isOn ? Math.min(1.0, 0.35 + (modelData.on_count || 1) * 0.25) : 0.0
                    Layout.fillWidth: true
                    height: 52

                    Rectangle {
                        anchors.fill: parent; radius: 12; color: "#0F1A28"; clip: true
                        Rectangle {
                            visible: rStrip.isOn
                            anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                            width: parent.width * rStrip.fillRatio
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: "#44DFB981" }
                                GradientStop { position: 1.0; color: "#14DFB981" }
                            }
                        }
                        Rectangle {
                            anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                            width: 4; height: 24; radius: 2
                            color: rStrip.isOn ? Theme.champagne : "#2E4054"
                        }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 16
                            Text {
                                text: rStrip.modelData.name || "Room"
                                font.family: Theme.display; font.pixelSize: 20; font.weight: Font.DemiBold
                                color: rStrip.modelData.offline ? Theme.titanium : Theme.text
                                Layout.fillWidth: true
                            }
                            Text {
                                text: rStrip.modelData.offline ? "Offline" : rStrip.isOn ? (rStrip.modelData.on_count + " active") : "Off"
                                font.family: Theme.sans; font.pixelSize: 14; font.weight: Font.Medium
                                color: rStrip.isOn ? Theme.champagne : "#7C93AA"
                            }
                        }
                        MouseArea {
                            anchors.fill: parent; enabled: !rStrip.modelData.offline; cursorShape: Qt.PointingHandCursor
                            onClicked: screen.core.controlLight({ area: rStrip.modelData.id, on: !rStrip.isOn })
                        }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: (rStrip.modelData.name || "Room") + ", " + (rStrip.isOn ? "on" : "off")
                }
            }
        }
    }

    // =========================================================================
    // LAYOUT 1: GUARDIAN VIEW (Prominent Persistent Live Featured Camera + ASTRA)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "guardian"
        anchors.fill: parent
        anchors.leftMargin: 28; anchors.rightMargin: 28; anchors.topMargin: 18; anchors.bottomMargin: 18
        spacing: 26

        // Left 58%: Persistent Featured Live Camera Viewport (Full-bleed cinematic frame)
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.56
            spacing: 12

            // Featured camera header + independent camera switcher + fullscreen control
            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 10

                Rectangle {
                    width: 10; height: 10; radius: 5
                    color: screen.featuredEntity ? Theme.glacier : "#5E7287"
                }
                Text {
                    text: screen.featuredName.toUpperCase()
                    font.family: Theme.display; font.pixelSize: 20; font.letterSpacing: 1.4; font.weight: Font.DemiBold
                    color: Theme.text
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Text {
                    visible: screen.featuredEntity !== "" && screen.core.cameraMonitoring && screen.core.monitoredCamera === screen.featuredEntity
                    text: "SENTINEL ARMED"
                    font.family: Theme.sans; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.glacier
                }

                // 1-touch Fullscreen expand
                Rectangle {
                    visible: screen.featuredEntity !== ""
                    height: 32; radius: 16; implicitWidth: 104
                    color: "#16FFFFFF"; border.width: 1; border.color: "#2AB5C5D2"
                    Text { anchors.centerIn: parent; text: "Fullscreen"; font.family: Theme.sans; font.pixelSize: 14; color: Theme.text }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: screen.openCameraFullscreen(screen.featuredEntity, screen.featuredName)
                    }
                    Accessible.role: Accessible.Button; Accessible.name: "Open featured camera fullscreen"
                }
            }

            // Live / Snapshot Featured Camera Canvas (automatically releases stream when suppressed!)
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 18
                color: "#04070C"
                border.width: 1
                border.color: "#2280DEF4"
                clip: true

                // Live HLS player (only active when Guardian View is visible, live mode on, and not covered)
                Loader {
                    id: guardianLiveLoader
                    anchors.fill: parent
                    active: screen.layoutMode === "guardian" && screen.liveStreamAllowed
                    sourceComponent: LiveCameraView {
                        initialEntity: screen.featuredEntity
                        initialName: screen.featuredName
                        preview: true
                        previewMuted: true
                    }
                }

                // Low-power Snapshot mode fallback (when cameraMode === "snapshot")
                Loader {
                    anchors.fill: parent
                    active: screen.layoutMode === "guardian" && screen.visible && !screen.suppressed
                            && Theme.homeCameraMode === "snapshot" && screen.featuredEntity !== ""
                    sourceComponent: CameraSnapshot {
                        entity: screen.featuredEntity
                        available: true
                        refreshInterval: 15000
                    }
                }

                // Graceful unconfigured / offline state
                ColumnLayout {
                    visible: screen.featuredEntity === ""
                    anchors.centerIn: parent
                    spacing: 10
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "No featured camera available"
                        font.family: Theme.display; font.pixelSize: 24; color: Theme.text
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "Select a camera in Settings → Home Screen or open Cameras."
                        font.family: Theme.sans; font.pixelSize: 15; color: Theme.titanium
                    }
                }
            }

            // Quick featured-camera switcher strip + pinned favorites (independent of SENTINEL armed camera)
            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 8
                visible: screen.cameras.length > 1
                Repeater {
                    model: screen.cameras.slice(0, 4)
                    delegate: Rectangle {
                        id: camChip
                        required property var modelData
                        readonly property bool chosen: modelData.id === screen.featuredEntity
                        height: 30; radius: 15
                        implicitWidth: camChipTxt.implicitWidth + 20
                        color: chosen ? "#2680DEF4" : "#10FFFFFF"
                        border.width: 1; border.color: chosen ? Theme.glacier : "#22B5C5D2"
                        Text {
                            id: camChipTxt; anchors.centerIn: parent
                            text: camChip.modelData.name || "Cam"
                            font.family: Theme.sans; font.pixelSize: 13; color: camChip.chosen ? Theme.text : Theme.titanium
                        }
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: screen.core.homeCamera = camChip.modelData.id
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Feature camera " + (camChip.modelData.name || "")
                    }
                }
                Item { Layout.fillWidth: true }
                RowLayout {
                    visible: Theme.homeShowFavorites && screen.favoriteList.length > 0
                    spacing: 16
                    Repeater {
                        model: screen.favoriteList
                        delegate: Text {
                            id: gFav
                            required property var modelData
                            text: modelData.label
                            font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold
                            color: gFavArea.pressed ? Theme.glacier : Theme.titanium
                            MouseArea { id: gFavArea; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate(gFav.modelData.route) }
                        }
                    }
                }
            }
        }

        // Right 39%: ASTRA Presence, Across-the-Room Time, Room Controls & Contextual Info
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.40
            spacing: 18

            // Time + ASTRA Presence Header
            RowLayout {
                Layout.fillWidth: true
                spacing: 18

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm")
                        font.family: Theme.display; font.pixelSize: Math.min(82, Math.max(56, screen.width * 0.052))
                        font.weight: Font.DemiBold; color: Theme.text
                    }
                    Text {
                        text: Qt.formatDate(screen.now, "ddd · MMM d").toUpperCase()
                        font.family: Theme.sans; font.pixelSize: 15; font.letterSpacing: 1.8; color: Theme.titanium
                    }
                }

                Item {
                    width: 96; height: 96
                    AstraOrb {
                        anchors.centerIn: parent
                        stateName: screen.astraState
                        implicitWidth: 90; implicitHeight: 90
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                    Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }

            // Room Lighting Controls
            Loader {
                visible: Theme.homeShowRooms
                active: visible && screen.layoutMode === "guardian"
                Layout.fillWidth: true
                sourceComponent: roomControlsComp
            }

            Rectangle { visible: Theme.homeShowRooms && Theme.homeShowBriefing; Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }

            // Contextual Briefing / Now Playing
            ColumnLayout {
                visible: Theme.homeShowBriefing
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: screen.nowPlaying.length > 0 ? "NOW PLAYING" : "HOUSEHOLD BRIEFING"
                    font.family: Theme.sans; font.pixelSize: 12; font.letterSpacing: 2.0
                    color: screen.nowPlaying.length > 0 ? Theme.champagne : Theme.violet
                }
                Text {
                    Layout.fillWidth: true; elide: Text.ElideRight
                    font.family: Theme.display; font.pixelSize: 21; font.weight: Font.DemiBold; color: Theme.text
                    text: screen.nowPlaying.length > 0 ? screen.nowPlaying : "Central Primary · Regular Schedule"
                }
                MouseArea {
                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                    onClicked: screen.navigate(screen.nowPlaying.length > 0 ? "cinema" : "agenda")
                }
            }

            Item { Layout.fillHeight: true }
        }
    }

    // =========================================================================
    // LAYOUT 2: INTELLIGENCE VIEW (Prominent ASTRA Focal Stage, Zero Camera Streams)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "intelligence"
        anchors.fill: parent
        anchors.leftMargin: Math.round(parent.width * 0.045)
        anchors.rightMargin: Math.round(parent.width * 0.045)
        anchors.topMargin: Math.round(parent.height * 0.05)
        anchors.bottomMargin: Math.round(parent.height * 0.04)
        spacing: Math.round(parent.width * 0.06)

        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.48
            spacing: 18

            ColumnLayout {
                Layout.fillWidth: true; spacing: 2
                Text {
                    text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm")
                    font.family: Theme.display; font.pixelSize: Math.min(116, Math.max(76, Math.round(screen.width * 0.072)))
                    font.weight: Font.DemiBold; color: Theme.text
                }
                Text {
                    text: Qt.formatDate(screen.now, "dddd · MMMM d").toUpperCase()
                    font.family: Theme.sans; font.pixelSize: 18; font.letterSpacing: 2.0; color: Theme.titanium
                }
            }

            RowLayout {
                Layout.fillWidth: true; Layout.topMargin: 10; spacing: 26
                Item {
                    width: 156; height: 156
                    AstraOrb { id: intelOrb; anchors.centerIn: parent; stateName: screen.astraState; implicitWidth: 148; implicitHeight: 148 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                    Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: "ASTRA"; font.family: Theme.display; font.pixelSize: 34; font.letterSpacing: 3.0; font.weight: Font.DemiBold; color: Theme.text }
                    Text { text: screen.assistant.stateLabel || (intelOrb.statusText + " · Local GPU"); font.family: Theme.sans; font.pixelSize: 18; color: Theme.glacier }
                    Text { text: "Say ASTRA or tap to speak"; font.family: Theme.sans; font.pixelSize: 15; color: "#7C93AA" }
                }
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Repeater {
                    model: [
                        { label: "Ask ASTRA", action: "voice" },
                        { label: "Lights Off", action: "lightsOff" },
                        { label: "10m Timer", action: "timer10" },
                        { label: "Cameras", action: "cameras" }
                    ]
                    delegate: Rectangle {
                        id: iPill
                        required property var modelData
                        height: 48; radius: 24; Layout.fillWidth: true
                        color: "#12FFFFFF"; border.width: 1; border.color: "#24B5C5D2"
                        Text { anchors.centerIn: parent; text: iPill.modelData.label; font.family: Theme.display; font.pixelSize: 17; font.weight: Font.DemiBold; color: Theme.text }
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (iPill.modelData.action === "voice") screen.navigate("voice")
                                else if (iPill.modelData.action === "cameras") screen.navigate("cameras")
                                else if (iPill.modelData.action === "timer10") screen.core.clockCommand("timer_create", { label: "Timer", seconds: 600 })
                                else if (iPill.modelData.action === "lightsOff") screen.core.controlLight({ all: true, on: false })
                            }
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillHeight: true; width: 1; color: "#14B5C5D2" }

        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.44
            spacing: 20

            Loader {
                visible: Theme.homeShowRooms
                active: visible && screen.layoutMode === "intelligence"
                Layout.fillWidth: true
                sourceComponent: roomControlsComp
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }

            RowLayout {
                Layout.fillWidth: true; spacing: 14
                Rectangle { width: 12; height: 12; radius: 6; color: screen.core.cameraMonitoring ? Theme.glacier : "#5E7287" }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 2
                    Text { text: screen.core.cameraMonitoring ? "SENTINEL · Bedroom Armed" : "SENTINEL · Standby"; font.family: Theme.display; font.pixelSize: 21; font.weight: Font.DemiBold; color: Theme.text }
                    Text { text: "Sound monitoring active · Volume preserved"; font.family: Theme.sans; font.pixelSize: 15; color: Theme.titanium }
                }
                Text {
                    text: "Open Feed →"; font.family: Theme.display; font.pixelSize: 17; font.weight: Font.DemiBold; color: Theme.glacier
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("cameras") }
                }
            }

            Rectangle { visible: Theme.homeShowBriefing; Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }

            ColumnLayout {
                visible: Theme.homeShowBriefing
                Layout.fillWidth: true; spacing: 6
                Text { text: screen.nowPlaying.length > 0 ? "NOW PLAYING" : "TODAY · HOUSEHOLD BRIEFING"; font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 2.2; color: screen.nowPlaying.length > 0 ? Theme.champagne : Theme.violet }
                Text { Layout.fillWidth: true; elide: Text.ElideRight; font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.text; text: screen.nowPlaying.length > 0 ? screen.nowPlaying : "Central Primary · Regular Schedule" }
                Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.family: Theme.sans; font.pixelSize: 15; color: Theme.titanium; text: screen.nowPlaying.length > 0 ? "Tap to open Entertainment playback controls." : "Tap for full Agenda, school notices, and upcoming events." }
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                visible: Theme.homeShowFavorites
                Layout.fillWidth: true; spacing: 24
                Repeater {
                    model: screen.favoriteList
                    delegate: Text {
                        id: iFav
                        required property var modelData
                        text: modelData.label
                        font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.titanium
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate(iFav.modelData.route) }
                    }
                }
            }
        }
    }

    // =========================================================================
    // LAYOUT 3: SURVEILLANCE VIEW (Multi-Camera Monitoring + Compact ASTRA Strip)
    // Optimized for ATLAS & SOVEREIGN: 1 primary live stream + low-power snapshots
    // =========================================================================
    ColumnLayout {
        visible: screen.layoutMode === "surveillance"
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.topMargin: 14; anchors.bottomMargin: 14
        spacing: 14

        // Compact integrated ASTRA & Time header bar
        RowLayout {
            Layout.fillWidth: true
            spacing: 16

            AstraOrb {
                compact: true; implicitWidth: 42; implicitHeight: 42; stateName: screen.astraState
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
            }
            Text {
                text: "SURVEILLANCE"
                font.family: Theme.display; font.pixelSize: 22; font.letterSpacing: 2.2; font.weight: Font.DemiBold; color: Theme.text
            }
            Text {
                text: screen.cameras.length + " camera" + (screen.cameras.length === 1 ? "" : "s") + " · Tap any feed for fullscreen live audio"
                font.family: Theme.sans; font.pixelSize: 15; color: Theme.titanium
                Layout.fillWidth: true
            }
            Text {
                text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm AP")
                font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.text
            }
        }

        // Responsive 2x2 multi-camera grid (only index 0 runs live HLS to protect Fire HD 10 decoder!)
        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: screen.cameras.length <= 1 ? 1 : 2
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: screen.cameras.slice(0, 4)
                delegate: Rectangle {
                    id: camCell
                    required property var modelData
                    required property int index
                    readonly property bool isPrimary: modelData.id === screen.featuredEntity || (index === 0 && !screen.featuredEntity)
                    readonly property bool isArmed: screen.core.cameraMonitoring && screen.core.monitoredCamera === modelData.id
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 16
                    color: "#04070C"
                    border.width: 1
                    border.color: isArmed ? Theme.glacier : "#22B5C5D2"
                    clip: true

                    // Primary camera uses LiveCameraView when live mode is active; others use lightweight CameraSnapshot
                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "surveillance" && camCell.isPrimary && screen.liveStreamAllowed
                        sourceComponent: LiveCameraView {
                            initialEntity: camCell.modelData.id
                            initialName: camCell.modelData.name
                            preview: true
                            previewMuted: true
                        }
                    }

                    Loader {
                        anchors.fill: parent
                        active: screen.layoutMode === "surveillance" && screen.visible && !screen.suppressed
                                && (!camCell.isPrimary || Theme.homeCameraMode !== "live")
                        sourceComponent: CameraSnapshot {
                            entity: camCell.modelData.id
                            available: true
                            refreshInterval: 15000
                        }
                    }

                    // Clean floating top-left camera identity & mode badge (on snapshot cells only; LiveCameraView renders its own header)
                    Rectangle {
                        visible: !camCell.isPrimary || Theme.homeCameraMode !== "live"
                        anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 12
                        height: 30; radius: 15; implicitWidth: cellLbl.implicitWidth + 24
                        color: "#CC060A10"
                        border.width: 1; border.color: camCell.isArmed ? Theme.glacier : "#33B5C5D2"
                        RowLayout {
                            id: cellLbl; anchors.centerIn: parent; spacing: 8
                            Rectangle { width: 7; height: 7; radius: 4; color: camCell.isPrimary ? Theme.glacier : Theme.champagne }
                            Text {
                                text: (camCell.modelData.name || "Camera") + (camCell.isArmed ? " · SENTINEL" : "") + (camCell.isPrimary && Theme.homeCameraMode === "live" ? " · LIVE" : " · SNAPSHOT")
                                font.family: Theme.sans; font.pixelSize: 13; font.weight: Font.DemiBold; color: Theme.text
                            }
                        }
                    }

                    // Tap any secondary feed to open fullscreen live audio/video
                    MouseArea {
                        visible: !camCell.isPrimary || Theme.homeCameraMode !== "live"
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.openCameraFullscreen(camCell.modelData.id, camCell.modelData.name)
                    }

                    Accessible.role: Accessible.Button
                    Accessible.name: (camCell.modelData.name || "Camera") + ", tap for fullscreen"
                }
            }
        }
    }
}
