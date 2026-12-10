pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Customizable 2051 Home (3 Per-Terminal Layouts)
// 1. Guardian View: Persistent live featured camera, tappable Time→Clock, prominent RELAY Intercom, ASTRA orb, Room Lights & Agenda card
// 2. Intelligence View: Prominent tappable Time→Clock, ASTRA orb, RELAY Intercom, Room Lights, SENTINEL & Agenda card (zero camera streams)
// 3. Surveillance View: Multi-camera monitoring (single live primary + low-power snapshots) + ASTRA, RELAY Intercom & tappable Time header
Item {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool watchingHome: true
    property bool suppressed: false
    property var homeAgendaEvents: []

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
    readonly property var lights: core.home?.lights || []
    readonly property var cameras: core.cameras?.cameras || []
    readonly property var relayPeers: assistant.relay?.state?.peers || []
    readonly property string relaySummary: {
        const online = relayPeers.filter(p => p.online && p.terminal_id !== core.terminalId)
        if (online.length > 0) return online.map(p => p.name || p.terminal_name || "Terminal").join(", ") + " ready"
        return "Instant room-to-room intercom"
    }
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

    readonly property var displayedAgenda: {
        if (homeAgendaEvents && homeAgendaEvents.length > 0) return homeAgendaEvents.slice(0, 3)
        return [{ title: "Central Primary · Regular Schedule", start_iso: "Today", source: "school" }]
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

    // =========================================================================
    // REUSABLE HOME MODULES: Front-and-Center RELAY Intercom, Room Lights, Agenda Card
    // =========================================================================
    Component {
        id: relayCardComp
        Rectangle {
            id: relayCard
            implicitHeight: 68
            radius: 16
            color: relayArea.pressed
                   ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22)
                   : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.11)
            border.width: 1.5
            border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.52)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 14
                spacing: 14

                Rectangle {
                    Layout.preferredWidth: 40; Layout.preferredHeight: 40; radius: 20
                    color: Theme.cyan
                    Glyph { anchors.centerIn: parent; width: 20; height: 20; name: "signal"; ink: "#050A12" }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 2
                    Text {
                        Layout.fillWidth: true
                        text: "RELAY INTERCOM"
                        font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold; font.letterSpacing: 1.4
                        color: Theme.text
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: screen.relaySummary
                        font.family: Theme.sans; font.pixelSize: 13
                        color: Theme.cyan
                        elide: Text.ElideRight
                    }
                }

                Rectangle {
                    implicitHeight: 34; implicitWidth: 74; radius: 17
                    color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20)
                    border.width: 1; border.color: Theme.cyan
                    Text {
                        anchors.centerIn: parent
                        text: "Open"
                        font.family: Theme.display; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.text
                    }
                }
            }

            MouseArea {
                id: relayArea
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: screen.openRelay()
            }
            Accessible.role: Accessible.Button
            Accessible.name: "Open RELAY Intercom"
        }
    }

    Component {
        id: roomControlsComp
        ColumnLayout {
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "ROOM LIGHTS"
                    font.family: Theme.sans; font.pixelSize: 12; font.letterSpacing: 2.0; color: Theme.titanium
                    Layout.fillWidth: true
                }
                Text {
                    readonly property int onCount: screen.lights.filter(l => l.on).length
                    text: screen.lights.length > 0 ? (onCount + " / " + screen.lights.length + " lit  ·  All →") : "All Rooms →"
                    font.family: Theme.sans; font.pixelSize: 13; color: Theme.glacier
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
                    height: 46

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
                            width: 4; height: 22; radius: 2
                            color: rStrip.isOn ? Theme.champagne : "#2E4054"
                        }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 14
                            Text {
                                text: rStrip.modelData.name || "Room"
                                font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold
                                color: rStrip.modelData.offline ? Theme.titanium : Theme.text
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                            }
                            Text {
                                text: rStrip.modelData.offline ? "Offline" : rStrip.isOn ? (rStrip.modelData.on_count + " active") : "Off"
                                font.family: Theme.sans; font.pixelSize: 13; font.weight: Font.Medium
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

    Component {
        id: agendaCardComp
        Rectangle {
            id: agendaCard
            implicitHeight: agendaInner.implicitHeight + 24
            radius: 16
            color: agendaArea.pressed ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.035)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.09)

            ColumnLayout {
                id: agendaInner
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "TODAY'S AGENDA"
                        font.family: Theme.sans; font.pixelSize: 12; font.letterSpacing: 2.0; color: Theme.violet
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Full Agenda →"
                        font.family: Theme.sans; font.pixelSize: 13; color: Theme.glacier
                    }
                }

                Repeater {
                    model: screen.displayedAgenda
                    delegate: RowLayout {
                        required property var modelData
                        readonly property bool isSchool: modelData.source === "school"
                        Layout.fillWidth: true
                        spacing: 10

                        Rectangle {
                            width: 3; height: 28; radius: 2
                            color: isSchool ? Theme.champagne : Theme.cyan
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            spacing: 1
                            Text {
                                Layout.fillWidth: true
                                text: modelData.title || ""
                                font.family: Theme.display; font.pixelSize: 16; font.weight: Font.Medium; color: Theme.text
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: [modelData.start_iso || "", modelData.location || (isSchool ? "Central Primary School" : "Calendar")].filter(Boolean).join(" · ")
                                font.family: Theme.sans; font.pixelSize: 12; color: Theme.muted
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }

            MouseArea {
                id: agendaArea
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: screen.navigate("agenda")
            }
            Accessible.role: Accessible.Button
            Accessible.name: "Open Today's Agenda"
        }
    }

    // =========================================================================
    // LAYOUT 1: GUARDIAN VIEW (Prominent Persistent Live Featured Camera + RELAY + ASTRA + Agenda)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "guardian"
        anchors.fill: parent
        anchors.leftMargin: 26; anchors.rightMargin: 26; anchors.topMargin: 16; anchors.bottomMargin: 16
        spacing: 24

        // Left 58%: Persistent Featured Live Camera Viewport + Large Camera Switcher Pills
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.56
            spacing: 12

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

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 18
                color: "#04070C"
                border.width: 1
                border.color: "#2280DEF4"
                clip: true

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

                ColumnLayout {
                    visible: screen.featuredEntity === ""
                    anchors.centerIn: parent
                    spacing: 10
                    Text { Layout.alignment: Qt.AlignHCenter; text: "No featured camera available"; font.family: Theme.display; font.pixelSize: 24; color: Theme.text }
                    Text { Layout.alignment: Qt.AlignHCenter; text: "Select a camera in Settings → Home Screen or open Cameras."; font.family: Theme.sans; font.pixelSize: 15; color: Theme.titanium }
                }
            }

            // Dedicated camera-switcher pills only (zero unrelated app links!)
            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 10
                visible: screen.cameras.length > 1
                Repeater {
                    model: screen.cameras.slice(0, 4)
                    delegate: Rectangle {
                        id: camChip
                        required property var modelData
                        readonly property bool chosen: modelData.id === screen.featuredEntity
                        Layout.fillWidth: true
                        height: 40; radius: 20
                        color: chosen ? "#2680DEF4" : "#10FFFFFF"
                        border.width: 1; border.color: chosen ? Theme.glacier : "#22B5C5D2"
                        Text {
                            anchors.centerIn: parent
                            text: camChip.modelData.name || "Cam"
                            font.family: Theme.sans; font.pixelSize: 14; font.weight: camChip.chosen ? Font.DemiBold : Font.Medium
                            color: camChip.chosen ? Theme.text : Theme.titanium
                            elide: Text.ElideRight
                        }
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: screen.core.homeCamera = camChip.modelData.id
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Feature camera " + (camChip.modelData.name || "")
                    }
                }
            }
        }

        // Right 42%: Tappable Time→Clock + ASTRA Orb, Front-and-Center RELAY Intercom, Room Lights & Agenda Card
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: screen.width * 0.40
            spacing: 14

            // Tappable Time (→ Clock Studio) + Interactive ASTRA Orb
            RowLayout {
                Layout.fillWidth: true
                spacing: 16

                Item {
                    Layout.fillWidth: true
                    implicitHeight: timeCol.implicitHeight
                    ColumnLayout {
                        id: timeCol
                        anchors.left: parent.left; anchors.right: parent.right
                        spacing: 2
                        Text {
                            text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm")
                            font.family: Theme.display; font.pixelSize: Math.min(76, Math.max(54, screen.width * 0.050))
                            font.weight: Font.DemiBold; color: timeTap.pressed ? Theme.cyan : Theme.text
                        }
                        Text {
                            text: Qt.formatDate(screen.now, "ddd · MMM d").toUpperCase() + "  ·  CLOCK ›"
                            font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 1.6; color: Theme.titanium
                        }
                    }
                    MouseArea {
                        id: timeTap
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.navigate("clock")
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: "Open Clock Studio"
                }

                Item {
                    width: 86; height: 86
                    AstraOrb {
                        anchors.centerIn: parent
                        stateName: screen.astraState
                        implicitWidth: 82; implicitHeight: 82
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                    Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                }
            }

            // Front-and-center RELAY Intercom control
            Loader {
                active: screen.layoutMode === "guardian"
                Layout.fillWidth: true
                sourceComponent: relayCardComp
            }

            // Room Lighting Controls
            Loader {
                visible: Theme.homeShowRooms
                active: visible && screen.layoutMode === "guardian"
                Layout.fillWidth: true
                sourceComponent: roomControlsComp
            }

            // Dedicated Today's Agenda Card
            Loader {
                visible: Theme.homeShowBriefing
                active: visible && screen.layoutMode === "guardian"
                Layout.fillWidth: true
                sourceComponent: agendaCardComp
            }

            Item { Layout.fillHeight: true }
        }
    }

    // =========================================================================
    // LAYOUT 2: INTELLIGENCE VIEW (Prominent Time→Clock, ASTRA Orb, RELAY Intercom, Rooms & Agenda)
    // =========================================================================
    RowLayout {
        visible: screen.layoutMode === "intelligence"
        anchors.fill: parent
        anchors.leftMargin: Math.round(parent.width * 0.04)
        anchors.rightMargin: Math.round(parent.width * 0.04)
        anchors.topMargin: Math.round(parent.height * 0.04)
        anchors.bottomMargin: Math.round(parent.height * 0.04)
        spacing: Math.round(parent.width * 0.05)

        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.46
            spacing: 18

            // Tappable giant Time (→ Clock Studio)
            Item {
                Layout.fillWidth: true
                implicitHeight: intelTimeCol.implicitHeight
                ColumnLayout {
                    id: intelTimeCol
                    anchors.left: parent.left; anchors.right: parent.right
                    spacing: 2
                    Text {
                        text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm")
                        font.family: Theme.display; font.pixelSize: Math.min(112, Math.max(72, Math.round(screen.width * 0.068)))
                        font.weight: Font.DemiBold; color: intelTimeTap.pressed ? Theme.cyan : Theme.text
                    }
                    Text {
                        text: Qt.formatDate(screen.now, "dddd · MMMM d").toUpperCase() + "  ·  OPEN CLOCK ›"
                        font.family: Theme.sans; font.pixelSize: 15; font.letterSpacing: 1.8; color: Theme.titanium
                    }
                }
                MouseArea {
                    id: intelTimeTap
                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                    onClicked: screen.navigate("clock")
                }
                Accessible.role: Accessible.Button; Accessible.name: "Open Clock Studio"
            }

            RowLayout {
                Layout.fillWidth: true; spacing: 24
                Item {
                    width: 140; height: 140
                    AstraOrb { id: intelOrb; anchors.centerIn: parent; stateName: screen.astraState; implicitWidth: 132; implicitHeight: 132 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("voice") }
                    Accessible.role: Accessible.Button; Accessible.name: "Talk to ASTRA"
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: "ASTRA"; font.family: Theme.display; font.pixelSize: 32; font.letterSpacing: 3.0; font.weight: Font.DemiBold; color: Theme.text }
                    Text { text: screen.assistant.stateLabel || (intelOrb.statusText + " · Local GPU"); font.family: Theme.sans; font.pixelSize: 17; color: Theme.glacier }
                    Text { text: "Say ASTRA or tap orb to speak"; font.family: Theme.sans; font.pixelSize: 14; color: "#7C93AA" }
                }
            }

            // Front-and-center RELAY Intercom card
            Loader {
                active: screen.layoutMode === "intelligence"
                Layout.fillWidth: true
                sourceComponent: relayCardComp
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true; spacing: 10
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
                        height: 46; radius: 23; Layout.fillWidth: true
                        color: "#12FFFFFF"; border.width: 1; border.color: "#24B5C5D2"
                        Text { anchors.centerIn: parent; text: iPill.modelData.label; font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold; color: Theme.text }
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
            Layout.preferredWidth: screen.width * 0.46
            spacing: 16

            Loader {
                visible: Theme.homeShowRooms
                active: visible && screen.layoutMode === "intelligence"
                Layout.fillWidth: true
                sourceComponent: roomControlsComp
            }

            RowLayout {
                Layout.fillWidth: true; spacing: 14
                Rectangle { width: 10; height: 10; radius: 5; color: screen.core.cameraMonitoring ? Theme.glacier : "#5E7287" }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 2
                    Text { text: screen.core.cameraMonitoring ? "SENTINEL · Bedroom Armed" : "SENTINEL · Standby"; font.family: Theme.display; font.pixelSize: 19; font.weight: Font.DemiBold; color: Theme.text }
                    Text { text: "Sound monitoring active · Volume preserved"; font.family: Theme.sans; font.pixelSize: 14; color: Theme.titanium }
                }
                Text {
                    text: "Open Feed →"; font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold; color: Theme.glacier
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("cameras") }
                }
            }

            Loader {
                visible: Theme.homeShowBriefing
                active: visible && screen.layoutMode === "intelligence"
                Layout.fillWidth: true
                sourceComponent: agendaCardComp
            }

            Item { Layout.fillHeight: true }
        }
    }

    // =========================================================================
    // LAYOUT 3: SURVEILLANCE VIEW (Multi-Camera Monitoring + RELAY Intercom + Tappable Time)
    // =========================================================================
    ColumnLayout {
        visible: screen.layoutMode === "surveillance"
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.topMargin: 14; anchors.bottomMargin: 14
        spacing: 14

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
                font.family: Theme.sans; font.pixelSize: 14; color: Theme.titanium
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            TerminalButton {
                text: "RELAY Intercom"
                glyphName: "signal"
                primary: true
                onClicked: screen.openRelay()
            }
            Text {
                text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm AP")
                font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.text
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.navigate("clock") }
                Accessible.role: Accessible.Button; Accessible.name: "Open Clock Studio"
            }
        }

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
