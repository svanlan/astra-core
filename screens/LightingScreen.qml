pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

ScreenPage {
    id: screen
    signal customizeRequested
    heading: lightOpen ? (selectedLight?.name || "Light unavailable") : detailOpen ? (allLights ? "All Lights" : room?.name || "Room unavailable") : ""
    description: ""

    readonly property var core: VoiceController.core
    readonly property var dashboard: core.home
    readonly property var areas: dashboard.areas || []
    readonly property bool ready: core.connected && dashboard.status === "connected" && !core.homeBusy
    readonly property bool detailOpen: selectedKey !== ""
    readonly property bool allLights: selectedKey === "__all"
    readonly property var room: areas.find(area => (area.id || "__unassigned") === selectedKey)
    readonly property var lights: allLights ? areas.flatMap(area => area.lights) : room?.lights || []
    readonly property var available: lights.filter(light => light.available)
    readonly property var floors: {
        const unique = new Map()
        for (const area of areas)
            if (area.floor_id && area.floor_name) unique.set(area.floor_id, area.floor_name)
        return [{id: "", name: "All Rooms"}, ...Array.from(unique, ([id, name]) => ({id, name}))]
    }
    readonly property var visibleAreas: floors.some(floor => floor.id === floorId) && floorId
        ? areas.filter(area => area.floor_id === floorId) : areas
    readonly property int totalLightsCount: {
        let n = 0; for (const a of areas) n += Number(a.count || 0); return n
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
    readonly property var cameraList: core.cameras?.cameras || []
    readonly property int onlineCamerasCount: cameraList.filter(c => c.online).length
    readonly property var dueTimers: (core.timers || []).filter(t => t.state === "due")

    readonly property bool lightOpen: selectedLightId !== ""
    readonly property var selectedLight: lights.find(light => light.entity_id === selectedLightId)
    property string selectedLightId: ""
    property real roomScroll: 0
    property Item returnCard: null
    property string selectedKey: ""
    property string floorId: ""
    property real overviewScroll: 0
    property string activeQuickScene: ""

    Component.onCompleted: {
        core.watchHome(true)
        if (core.connected) core.refreshCameras()
    }
    Component.onDestruction: core.watchHome(false)

    function resetNavigation() {
        selectedLightId = ""; selectedKey = ""; floorId = ""; contentItem.contentY = 0
    }
    function openRoom(key) {
        overviewScroll = contentItem.contentY
        selectedKey = key
        contentItem.contentY = 0
        backButton.forceActiveFocus()
    }
    function openLight(entity, card) {
        roomScroll = contentItem.contentY
        returnCard = card
        selectedLightId = entity
        contentItem.contentY = 0
        backButton.forceActiveFocus()
    }
    function backToRooms() {
        if (lightOpen) {
            selectedLightId = ""
            Qt.callLater(() => {
                if (returnCard) returnCard.forceActiveFocus()
                contentItem.contentY = roomScroll
            })
            return
        }
        selectedKey = ""
        Qt.callLater(() => { contentItem.contentY = overviewScroll })
    }
    function power(action) {
        const target = allLights ? {all_lights: true} : room?.id ? {area: room.id}
            : {entities: available.map(light => light.entity_id)}
        core.changeLights(target, {action})
    }
    function areaTarget(area) {
        if (area?.id) return {area: area.id}
        const ids = (area?.lights || []).filter(l => l.available).map(l => l.entity_id)
        return {entities: ids}
    }
    function areaBrightness(area) {
        const onLights = (area?.lights || []).filter(l => l.state === "on" && l.brightness_percent !== null && l.brightness_percent !== undefined)
        if (onLights.length > 0) {
            let sum = 0; for (const l of onLights) sum += Number(l.brightness_percent)
            return Math.round(sum / onLights.length)
        }
        return Number(area?.on || 0) > 0 ? 100 : 0
    }
    function runQuickScene(name) {
        activeQuickScene = name
        if (name === "all_off") core.changeLights({all_lights: true}, {action: "off"})
        else if (name === "evening") core.changeLights({all_lights: true}, {action: "brightness", brightness: 60})
        else if (name === "night") core.changeLights({all_lights: true}, {action: "brightness", brightness: 18})
        else if (name === "bright") core.changeLights({all_lights: true}, {action: "brightness", brightness: 100})
    }

    // Detail Header
    RowLayout {
        Layout.fillWidth: true
        visible: screen.detailOpen
        spacing: 12
        TerminalButton {
            id: backButton
            text: screen.lightOpen ? (screen.allLights ? "All Lights" : "Back to Room") : "Environment"
            onClicked: screen.backToRooms()
        }
        StatusTag {
            text: screen.core.connected ? (screen.dashboard.status || "Loading").toUpperCase() : "CORE OFFLINE"
            indicator: screen.ready ? Theme.success : Theme.warning
        }
        TerminalText {
            Layout.fillWidth: true
            text: screen.core.homeFeedback || (screen.dashboard.stale ? screen.dashboard.message : "") || ""
            wrapMode: Text.Wrap
            color: Theme.warning
        }
        IconControl {
            glyphName: "refresh"
            Accessible.name: "Refresh home controls"
            enabled: screen.core.connected
            onClicked: screen.core.refreshHome()
        }
    }

    // ==================== ENVIRONMENT OVERVIEW ====================
    ColumnLayout {
        Layout.fillWidth: true
        visible: !screen.detailOpen
        spacing: 20

        // Continuous editorial header strip (zero boxed card)
        RowLayout {
            Layout.fillWidth: true
            spacing: 18

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                TerminalText {
                    text: "ENVIRONMENT"
                    font.family: Theme.display
                    font.pixelSize: 28
                    font.weight: Font.Light
                    font.letterSpacing: 3.0
                }
                TerminalText {
                    text: screen.totalOnCount + " of " + screen.totalLightsCount + " lights active · "
                        + screen.houseAvgBrightness + "% avg illumination · " + screen.activeZonesCount + " zones lit"
                    font.pixelSize: 14
                    color: Theme.muted
                }
            }

            // House-wide quick scene pills
            RowLayout {
                spacing: 8
                Repeater {
                    model: [
                        { id: "all_off", label: "All Off" },
                        { id: "night", label: "Night" },
                        { id: "evening", label: "Evening" },
                        { id: "bright", label: "Bright" }
                    ]
                    delegate: TerminalButton {
                        required property var modelData
                        text: modelData.label
                        selected: screen.activeQuickScene === modelData.id
                        enabled: screen.ready && screen.totalLightsCount > 0
                        onClicked: screen.runQuickScene(modelData.id)
                    }
                }
                TerminalButton {
                    text: "All Lights"
                    subtle: true
                    onClicked: screen.openRoom("__all")
                }
                IconControl {
                    glyphName: "refresh"
                    Accessible.name: "Refresh home controls"
                    enabled: screen.core.connected
                    onClicked: { screen.core.refreshHome(); screen.core.refreshCameras() }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        TerminalText {
            Layout.fillWidth: true
            visible: text !== ""
            text: screen.core.homeFeedback || (screen.dashboard.stale ? screen.dashboard.message : "") || ""
            wrapMode: Text.Wrap
            color: Theme.warning
            font.pixelSize: 14
        }

        // Two-column spatial stage: Luminous Room Zones (left) + Hairline Telemetry Rail (right)
        RowLayout {
            Layout.fillWidth: true
            spacing: 26

            // LEFT: Luminous Room Zones
            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                spacing: 14

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    TerminalText {
                        text: "ROOM ILLUMINATION"
                        font.pixelSize: 12
                        font.letterSpacing: 2.0
                        color: Theme.muted
                    }
                    Item { Layout.fillWidth: true }
                    TerminalSelect {
                        visible: screen.floors.length > 1
                        Accessible.name: "Room floor"
                        model: screen.floors.map(floor => floor.name)
                        currentIndex: Math.max(0, screen.floors.findIndex(floor => floor.id === screen.floorId))
                        onActivated: index => screen.floorId = screen.floors[index].id
                    }
                }

                TerminalText {
                    visible: screen.visibleAreas.length === 0
                    text: !screen.ready ? "Lighting data unavailable" : "No rooms available"
                    color: Theme.muted
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: screen.width >= 960 ? 2 : 1
                    columnSpacing: 16
                    rowSpacing: 14

                    Repeater {
                        model: screen.visibleAreas
                        delegate: Rectangle {
                            id: zoneBand
                            required property var modelData
                            readonly property int onCount: Number(modelData.on || 0)
                            readonly property int totalCount: Number(modelData.count || 0)
                            readonly property bool isOn: onCount > 0
                            readonly property int avgLevel: screen.areaBrightness(modelData)
                            readonly property string zoneKey: modelData.id || "__unassigned"

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.preferredHeight: 168
                            radius: 16
                            clip: true
                            color: Qt.rgba(1, 1, 1, isOn ? 0.045 : 0.025)
                            border.width: 1
                            border.color: isOn ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.36) : Qt.rgba(1, 1, 1, 0.08)

                            // Proportional warm illumination wash
                            Rectangle {
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                width: zoneBand.isOn ? parent.width * Math.max(0.18, zoneBand.avgLevel / 100.0) : 0
                                opacity: 0.16
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: Theme.accent }
                                    GradientStop { position: 1.0; color: "transparent" }
                                }
                                Behavior on width { NumberAnimation { duration: Theme.fast } }
                            }

                            // Left vertical illumination bar
                            Rectangle {
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                width: 4
                                color: zoneBand.isOn ? Theme.accent : Qt.rgba(1, 1, 1, 0.12)
                            }

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 18
                                anchors.rightMargin: 16
                                anchors.topMargin: 14
                                anchors.bottomMargin: 14
                                spacing: 10

                                // Header row (tap opens individual room fixtures)
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    TapHandler { onTapped: screen.openRoom(zoneBand.zoneKey) }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        spacing: 2
                                        TerminalText {
                                            Layout.fillWidth: true
                                            text: zoneBand.modelData.name
                                            font.family: Theme.display
                                            font.pixelSize: 20
                                            font.weight: Font.Medium
                                            elide: Text.ElideRight
                                        }
                                        TerminalText {
                                            text: zoneBand.totalCount + " fixtures · " + (zoneBand.isOn ? (zoneBand.onCount + " active") : "Off")
                                            font.pixelSize: 13
                                            color: Theme.muted
                                        }
                                    }
                                    TerminalText {
                                        text: zoneBand.modelData.can_dim
                                            ? ((zoneSlider.pressed ? Math.round(zoneSlider.value) : zoneBand.avgLevel) + "%")
                                            : (zoneBand.isOn ? "ON" : "OFF")
                                        font.family: Theme.mono
                                        font.pixelSize: 20
                                        font.weight: Font.Medium
                                        color: zoneBand.isOn ? Theme.accent : Theme.muted
                                    }
                                    TerminalText { text: "›"; font.pixelSize: 22; color: Theme.muted }
                                }

                                // Direct brightness scrubber
                                TerminalSlider {
                                    id: zoneSlider
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 36
                                    visible: zoneBand.modelData.can_dim
                                    from: 0
                                    to: 100
                                    stepSize: 1
                                    enabled: screen.ready && zoneBand.totalCount > 0
                                    value: zoneBand.avgLevel
                                    onPressedChanged: {
                                        if (!pressed) {
                                            const val = Math.round(value)
                                            screen.core.changeLights(screen.areaTarget(zoneBand.modelData),
                                                val === 0 ? {action: "off"} : {action: "brightness", brightness: val})
                                        }
                                    }
                                }

                                Item { Layout.fillHeight: true; visible: !zoneBand.modelData.can_dim }

                                // Preset & power pills
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Repeater {
                                        model: [
                                            { label: "Dim", action: "brightness", brightness: 18 },
                                            { label: "Relax", action: "brightness", brightness: 50 },
                                            { label: "Bright", action: "brightness", brightness: 100 },
                                            { label: zoneBand.isOn ? "Turn Off" : "Turn On", action: zoneBand.isOn ? "off" : "on", brightness: 0 }
                                        ]
                                        delegate: Rectangle {
                                            id: pill
                                            required property var modelData
                                            readonly property bool isPower: modelData.action === "off" || modelData.action === "on"
                                            readonly property bool pillActive: !isPower && zoneBand.isOn && Math.abs(zoneBand.avgLevel - modelData.brightness) <= 8
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 36
                                            radius: 10
                                            color: pillTap.pressed ? Qt.rgba(1, 1, 1, 0.14)
                                                 : pillActive ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22)
                                                 : Qt.rgba(1, 1, 1, 0.04)
                                            border.color: pillActive ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.65) : Qt.rgba(1, 1, 1, 0.10)

                                            TerminalText {
                                                anchors.centerIn: parent
                                                text: pill.modelData.label
                                                font.pixelSize: 13
                                                font.weight: pill.pillActive ? Font.DemiBold : Font.Medium
                                                color: pill.pillActive ? Theme.accent : Theme.text
                                            }
                                            MouseArea {
                                                id: pillTap
                                                anchors.fill: parent
                                                enabled: screen.ready && zoneBand.totalCount > 0 && (pill.isPower || zoneBand.modelData.can_dim)
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    const t = screen.areaTarget(zoneBand.modelData)
                                                    if (pill.isPower) screen.core.changeLights(t, {action: pill.modelData.action})
                                                    else screen.core.changeLights(t, {action: "brightness", brightness: pill.modelData.brightness})
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Hairline divider
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                visible: screen.width >= 960
                color: Qt.rgba(1, 1, 1, 0.08)
            }

            // RIGHT: Borderless Telemetry & Alerts rail
            ColumnLayout {
                Layout.preferredWidth: 250
                Layout.minimumWidth: 230
                Layout.maximumWidth: 260
                Layout.fillWidth: false
                Layout.alignment: Qt.AlignTop
                visible: screen.width >= 960
                spacing: 18

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    TerminalText { text: "HOUSEHOLD SIGNALS"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
                    Repeater {
                        model: [
                            { title: screen.core.cameraMonitoring ? "SENTINEL Armed" : "SENTINEL Standby", sub: screen.core.cameraMonitoring ? (screen.core.monitoredCamera || "Monitoring") : "Arm in Cameras", ink: screen.core.cameraMonitoring ? Theme.cyan : Theme.muted },
                            { title: screen.dueTimers.length > 0 ? (screen.dueTimers.length + " Timer Due") : "Timers Clear", sub: screen.dueTimers.length > 0 ? screen.dueTimers[0].label : "No active alerts", ink: screen.dueTimers.length > 0 ? Theme.accent : Theme.muted },
                            { title: screen.ready ? "Home Assistant Synced" : "Sync Pending", sub: screen.core.homeFeedback || screen.dashboard.message || "Connected", ink: screen.ready ? Theme.success : Theme.warning }
                        ]
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10
                            Rectangle { width: 8; height: 8; radius: 4; color: modelData.ink; Layout.alignment: Qt.AlignTop; Layout.topMargin: 6 }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                TerminalText { Layout.fillWidth: true; text: modelData.title; font.pixelSize: 15; font.weight: Font.Medium; elide: Text.ElideRight }
                                TerminalText { Layout.fillWidth: true; text: modelData.sub; font.pixelSize: 12; color: Theme.muted; elide: Text.ElideRight }
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    TerminalText { text: "INFRASTRUCTURE"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
                    Repeater {
                        model: [
                            { name: "ASTRA Core", state: screen.core.connected ? "Online" : "Offline", ok: screen.core.connected },
                            { name: "Lighting", state: screen.ready ? "Connected" : (screen.dashboard.status || "Offline"), ok: screen.ready },
                            { name: "Cameras", state: screen.onlineCamerasCount + " Online", ok: screen.onlineCamerasCount > 0 },
                            { name: "AI Core", state: screen.core.aiBusy ? "Active" : (screen.core.connected ? "Ready" : "Offline"), ok: screen.core.connected }
                        ]
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            TerminalText { Layout.fillWidth: true; text: modelData.name; color: Theme.muted; font.pixelSize: 13 }
                            TerminalText { text: modelData.state; color: modelData.ok ? Theme.success : Theme.warning; font.pixelSize: 13; font.weight: Font.Medium }
                        }
                    }
                }
            }
        }
    }

    // ==================== ROOM DETAIL & LIGHT CONTROL ====================
    Flow {
        Layout.fillWidth: true
        visible: screen.detailOpen && !screen.lightOpen
        spacing: 8
        TerminalButton { text: "Lights On"; primary: true; enabled: screen.ready && screen.available.length > 0; onClicked: screen.power("on") }
        TerminalButton { text: "Lights Off"; enabled: screen.ready && screen.available.length > 0; onClicked: screen.power("off") }
    }
    TerminalText {
        visible: screen.detailOpen && (screen.lightOpen ? !screen.selectedLight : screen.lights.length === 0)
        text: screen.lightOpen ? "Light unavailable" : !screen.ready ? "Lighting data unavailable" : "No lights in this room"
        color: Theme.muted
    }
    GridLayout {
        Layout.fillWidth: true
        visible: screen.detailOpen && !screen.lightOpen
        columns: screen.width >= 900 ? 3 : screen.width >= 580 ? 2 : 1
        columnSpacing: 12
        rowSpacing: 12

        Repeater {
            model: screen.detailOpen ? screen.lights : []
            delegate: Rectangle {
                id: lightCard
                required property var modelData
                readonly property bool isOn: modelData.state === "on"
                readonly property string stateText: !modelData.available ? "Unavailable" : isOn ? "On" : "Off"
                readonly property string summary: stateText + (isOn && modelData.brightness_percent != null
                    ? " · " + modelData.brightness_percent + "%" : "")
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredHeight: 74
                radius: 14
                color: isOn ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.10) : Qt.rgba(1, 1, 1, 0.03)
                border.color: isOn ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.35) : Qt.rgba(1, 1, 1, 0.08)

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8
                    TerminalButton {
                        id: openLightButton
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        subtle: true
                        alignLeft: true
                        glyphName: "light"
                        selected: lightCard.isOn
                        text: lightCard.modelData.name + "\n" + lightCard.summary
                        Accessible.name: lightCard.modelData.name + ", " + lightCard.summary + ", open controls"
                        onClicked: screen.openLight(lightCard.modelData.entity_id, openLightButton)
                    }
                    TerminalButton {
                        text: lightCard.isOn ? "Off" : "On"
                        primary: lightCard.isOn
                        enabled: screen.ready && lightCard.modelData.available
                        Accessible.name: "Turn " + lightCard.modelData.name + (lightCard.isOn ? " off" : " on")
                        onClicked: screen.core.changeLights({entities: [lightCard.modelData.entity_id]},
                                                            {action: lightCard.isOn ? "off" : "on"})
                    }
                }
            }
        }
    }
    Repeater {
        model: screen.lightOpen && screen.selectedLight ? 1 : 0
        delegate: LightControl {
            Layout.fillWidth: true
            light: screen.selectedLight || ({available: false, state: "unavailable", name: "", can_dim: false, can_color: false, can_temperature: false})
            controlsEnabled: screen.ready
            onChange: action => screen.core.changeLights({entities: [light.entity_id]}, action)
        }
    }
}
