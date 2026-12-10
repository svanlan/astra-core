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
        let n = 0
        for (const a of areas) n += Number(a.count || 0)
        return n
    }
    readonly property int totalOnCount: {
        let n = 0
        for (const a of areas) n += Number(a.on || 0)
        return n
    }
    readonly property int activeZonesCount: {
        let n = 0
        for (const a of areas) if (Number(a.on || 0) > 0) n++
        return n
    }
    readonly property int houseAvgBrightness: {
        let sum = 0
        let count = 0
        for (const a of areas) {
            for (const l of (a.lights || [])) {
                if (l.state === "on" && l.brightness_percent !== null && l.brightness_percent !== undefined) {
                    sum += Number(l.brightness_percent)
                    count++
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
        selectedLightId = ""
        selectedKey = ""
        floorId = ""
        contentItem.contentY = 0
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
        Qt.callLater(() => {
            contentItem.contentY = overviewScroll
        })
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
            let sum = 0
            for (const l of onLights) sum += Number(l.brightness_percent)
            return Math.round(sum / onLights.length)
        }
        return Number(area?.on || 0) > 0 ? 100 : 0
    }
    function runQuickScene(name) {
        activeQuickScene = name
        if (name === "all_off") {
            core.changeLights({all_lights: true}, {action: "off"})
        } else if (name === "evening") {
            core.changeLights({all_lights: true}, {action: "brightness", brightness: 60})
        } else if (name === "night") {
            core.changeLights({all_lights: true}, {action: "brightness", brightness: 18})
        } else if (name === "bright") {
            core.changeLights({all_lights: true}, {action: "brightness", brightness: 100})
        }
    }

    // Detail Header (shown when inside a room or All Lights)
    RowLayout {
        Layout.fillWidth: true
        visible: screen.detailOpen
        TerminalButton {
            id: backButton
            text: screen.lightOpen ? (screen.allLights ? "Back to All Lights" : "Back to room") : "Back to Home"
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

    // ==================== HOME OVERVIEW ====================
    ColumnLayout {
        Layout.fillWidth: true
        visible: !screen.detailOpen
        spacing: 12

        // Hero Header
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 84
            radius: 14
            border.color: "#214050"
            clip: true
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#061017" }
                GradientStop { position: 0.55; color: "#0A1B26" }
                GradientStop { position: 1.0; color: "#122B3B" }
            }
            Rectangle {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: parent.width * 0.42
                opacity: 0.25
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 0.6; color: "#2D7B9C" }
                    GradientStop { position: 1.0; color: "#C98543" }
                }
            }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 14
                spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    TerminalText {
                        text: "Home"
                        font.family: Theme.display
                        font.pixelSize: 28
                        font.weight: Font.DemiBold
                    }
                    TerminalText {
                        text: "House-Wide Control"
                        color: Theme.muted
                        font.pixelSize: 14
                    }
                }
                StatusTag {
                    text: screen.core.connected ? (screen.ready ? "ONLINE" : (screen.dashboard.status || "SYNCING").toUpperCase()) : "OFFLINE"
                    indicator: screen.ready ? Theme.success : Theme.warning
                }
                TerminalButton {
                    text: "All Lights"
                    glyphName: "light"
                    onClicked: screen.openRoom("__all")
                }
                TerminalButton {
                    text: "Customize"
                    glyphName: "settings"
                    Accessible.name: "Customize dashboard layout"
                    onClicked: screen.customizeRequested()
                }
                IconControl {
                    glyphName: "refresh"
                    Accessible.name: "Refresh home controls"
                    enabled: screen.core.connected
                    onClicked: { screen.core.refreshHome(); screen.core.refreshCameras() }
                }
            }
        }

        TerminalText {
            Layout.fillWidth: true
            visible: text !== ""
            text: screen.core.homeFeedback || (screen.dashboard.stale ? screen.dashboard.message : "") || ""
            wrapMode: Text.Wrap
            color: Theme.warning
            font.pixelSize: 14
        }

        // Row 1: House Summary + Quick Actions (uniform height)
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            // House Summary Card
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 58
                Layout.preferredHeight: 110
                radius: 14
                border.color: "#2E7494"
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: "#0B293C" }
                    GradientStop { position: 0.5; color: "#091A25" }
                    GradientStop { position: 1.0; color: "#081219" }
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "transparent" }
                        GradientStop { position: 0.3; color: Theme.cyan }
                        GradientStop { position: 1.0; color: "transparent" }
                    }
                    opacity: 0.7
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 14
                    Rectangle {
                        Layout.preferredWidth: 54
                        Layout.preferredHeight: 54
                        radius: 12
                        color: "#0E3144"
                        border.color: Theme.cyan
                        Glyph { anchors.centerIn: parent; width: 28; height: 28; name: "home"; ink: Theme.cyan }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 120
                        spacing: 3
                        TerminalText {
                            Layout.fillWidth: true
                            text: "House Summary"
                            font.family: Theme.display
                            font.pixelSize: 20
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        RowLayout {
                            spacing: 6
                            Rectangle { width: 8; height: 8; radius: 4; color: screen.totalOnCount > 0 ? Theme.success : Theme.muted }
                            TerminalText {
                                text: "Lighting · " + screen.totalOnCount + " On / " + screen.totalLightsCount + " Total"
                                color: Theme.muted
                                font.pixelSize: 13
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.preferredWidth: 90
                        spacing: 2
                        TerminalText {
                            text: screen.houseAvgBrightness + "%"
                            font.family: Theme.display
                            font.pixelSize: 22
                            font.weight: Font.DemiBold
                            color: screen.totalOnCount > 0 ? Theme.accent : Theme.muted
                        }
                        TerminalText { text: "Avg. Brightness"; color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight }
                    }
                    ColumnLayout {
                        Layout.preferredWidth: 80
                        spacing: 2
                        TerminalText {
                            text: String(screen.activeZonesCount)
                            font.family: Theme.display
                            font.pixelSize: 22
                            font.weight: Font.DemiBold
                            color: Theme.cyan
                        }
                        TerminalText { text: "Active Zones"; color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight }
                    }
                }
            }

            // Quick Actions Card
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 42
                Layout.preferredHeight: 110
                radius: 14
                color: "#08131A"
                border.color: "#223E4B"
                visible: screen.width >= 760
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8
                    TerminalText {
                        text: "Quick Actions"
                        font.family: Theme.display
                        font.pixelSize: 16
                        font.weight: Font.DemiBold
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 8
                        Repeater {
                            model: [
                                { id: "all_off", label: "All Off", glyph: "stop" },
                                { id: "evening", label: "Evening", glyph: "light" },
                                { id: "night", label: "Night", glyph: "orbit" },
                                { id: "bright", label: "Bright", glyph: "expand" }
                            ]
                            delegate: Rectangle {
                                id: qaBtn
                                required property var modelData
                                readonly property bool isActive: screen.activeQuickScene === modelData.id
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: 10
                                color: qaMouse.pressed ? "#1C323E" : isActive ? Theme.accentFill : "#0E1C24"
                                border.color: isActive ? Theme.accent : "#2B4654"
                                ColumnLayout {
                                    anchors.centerIn: parent
                                    spacing: 3
                                    Glyph {
                                        Layout.alignment: Qt.AlignHCenter
                                        width: 18; height: 18
                                        name: qaBtn.modelData.glyph
                                        ink: qaBtn.isActive ? Theme.accent : Theme.text
                                    }
                                    TerminalText {
                                        Layout.alignment: Qt.AlignHCenter
                                        text: qaBtn.modelData.label
                                        font.pixelSize: 13
                                        color: qaBtn.isActive ? Theme.accent : Theme.text
                                    }
                                }
                                MouseArea {
                                    id: qaMouse
                                    anchors.fill: parent
                                    enabled: screen.ready && screen.totalLightsCount > 0
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: screen.runQuickScene(qaBtn.modelData.id)
                                }
                            }
                        }
                    }
                }
            }
        }

        // Row 2: Lighting by Zone (left) + Sidebar (right)
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            // Left: Lighting by Zone
            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    TerminalText {
                        text: "Lighting by Zone"
                        font.family: Theme.display
                        font.pixelSize: 20
                        font.weight: Font.DemiBold
                    }
                    Item { Layout.fillWidth: true }
                    TerminalText {
                        text: screen.visibleAreas.length + " Zones · " + screen.activeZonesCount + " Active"
                        color: Theme.muted
                        font.pixelSize: 13
                    }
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
                    columns: screen.width >= 1120 ? 3 : screen.width >= 600 ? 2 : 1
                    columnSpacing: 12
                    rowSpacing: 12

                    Repeater {
                        model: screen.visibleAreas
                        delegate: Rectangle {
                            id: zoneCard
                            required property var modelData
                            readonly property int onCount: Number(modelData.on || 0)
                            readonly property int totalCount: Number(modelData.count || 0)
                            readonly property bool isOn: onCount > 0
                            readonly property int avgLevel: screen.areaBrightness(modelData)
                            readonly property string zoneKey: modelData.id || "__unassigned"

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.preferredHeight: 196
                            radius: 14
                            clip: true
                            border.color: isOn ? "#6E5B33" : "#213946"
                            gradient: Gradient {
                                orientation: Gradient.Vertical
                                GradientStop { position: 0.0; color: zoneCard.isOn ? "#1B1E1F" : "#0A141B" }
                                GradientStop { position: 0.55; color: zoneCard.isOn ? "#121A20" : "#081117" }
                                GradientStop { position: 1.0; color: "#070E13" }
                            }

                            // Subtle warm ambient glow at top-right when room is on
                            Rectangle {
                                anchors.right: parent.right
                                anchors.top: parent.top
                                width: parent.width * 0.65
                                height: 90
                                visible: zoneCard.isOn
                                opacity: 0.16
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: "transparent" }
                                    GradientStop { position: 1.0; color: Theme.accent }
                                }
                            }

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 8

                                // Band 1: Header (TapHandler avoids MouseArea layout collapse)
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    TapHandler {
                                        onTapped: screen.openRoom(zoneCard.zoneKey)
                                    }
                                    Rectangle {
                                        Layout.preferredWidth: 34
                                        Layout.preferredHeight: 34
                                        radius: 8
                                        color: zoneCard.isOn ? "#2B2212" : "#0E1D26"
                                        border.color: zoneCard.isOn ? Theme.accentEdge : "#27404E"
                                        Glyph {
                                            anchors.centerIn: parent
                                            width: 18; height: 18
                                            name: "light"
                                            ink: zoneCard.isOn ? Theme.accent : Theme.muted
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        spacing: 1
                                        TerminalText {
                                            Layout.fillWidth: true
                                            text: zoneCard.modelData.name
                                            font.family: Theme.display
                                            font.pixelSize: 18
                                            font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        RowLayout {
                                            spacing: 5
                                            Rectangle {
                                                width: 7; height: 7; radius: 4
                                                color: zoneCard.isOn ? Theme.success : Theme.muted
                                            }
                                            TerminalText {
                                                text: zoneCard.totalCount + " Lights · " + (zoneCard.isOn ? (zoneCard.onCount + " On") : "Off")
                                                color: Theme.muted
                                                font.pixelSize: 12
                                            }
                                        }
                                    }
                                    TerminalText {
                                        text: "›"
                                        font.pixelSize: 22
                                        color: Theme.muted
                                    }
                                }

                                Item { Layout.fillHeight: true }

                                // Band 2: Brightness Slider (fixed height whether dimmable or switch)
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    RowLayout {
                                        Layout.fillWidth: true
                                        TerminalText {
                                            text: zoneCard.modelData.can_dim ? "Brightness" : "Power"
                                            color: Theme.muted
                                            font.pixelSize: 12
                                        }
                                        Item { Layout.fillWidth: true }
                                        TerminalText {
                                            text: zoneCard.modelData.can_dim
                                                ? ((zoneSlider.pressed ? Math.round(zoneSlider.value) : zoneCard.avgLevel) + "%")
                                                : (zoneCard.isOn ? "ON" : "OFF")
                                            color: zoneCard.isOn ? Theme.accent : Theme.muted
                                            font.weight: Font.DemiBold
                                            font.pixelSize: 13
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 34
                                        spacing: 6
                                        Glyph { width: 13; height: 13; name: "light"; ink: Theme.muted; visible: zoneCard.modelData.can_dim }
                                        TerminalSlider {
                                            id: zoneSlider
                                            Layout.fillWidth: true
                                            visible: zoneCard.modelData.can_dim
                                            from: 0
                                            to: 100
                                            stepSize: 1
                                            enabled: screen.ready && zoneCard.totalCount > 0
                                            value: zoneCard.avgLevel
                                            onPressedChanged: {
                                                if (!pressed) {
                                                    const val = Math.round(value)
                                                    screen.core.changeLights(screen.areaTarget(zoneCard.modelData),
                                                        val === 0 ? {action: "off"} : {action: "brightness", brightness: val})
                                                }
                                            }
                                        }
                                        Glyph { width: 16; height: 16; name: "light"; ink: zoneCard.isOn ? Theme.accent : Theme.muted; visible: zoneCard.modelData.can_dim }
                                        TerminalText {
                                            Layout.fillWidth: true
                                            visible: !zoneCard.modelData.can_dim
                                            text: zoneCard.isOn ? "Switched lighting active" : "Switched lighting off"
                                            color: Theme.muted
                                            font.pixelSize: 12
                                            elide: Text.ElideRight
                                        }
                                    }
                                }

                                // Band 3: Preset Pills Row
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Repeater {
                                        model: [
                                            { label: "Relax", action: "brightness", brightness: 45 },
                                            { label: "Bright", action: "brightness", brightness: 100 },
                                            { label: "Dim", action: "brightness", brightness: 15 },
                                            { label: zoneCard.isOn ? "Off" : "On", action: zoneCard.isOn ? "off" : "on", brightness: 0 }
                                        ]
                                        delegate: Rectangle {
                                            id: pill
                                            required property var modelData
                                            readonly property bool isPower: modelData.action === "off" || modelData.action === "on"
                                            readonly property bool pillActive: !isPower && zoneCard.isOn && Math.abs(zoneCard.avgLevel - modelData.brightness) <= 8
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 34
                                            radius: 7
                                            color: pillTap.pressed ? "#1E333F" : pillActive ? Theme.accentFill : "#0E1C24"
                                            border.color: pillActive ? Theme.accentEdge : "#27404E"
                                            TerminalText {
                                                anchors.centerIn: parent
                                                text: pill.modelData.label
                                                font.pixelSize: 13
                                                color: pill.pillActive ? Theme.accent : Theme.text
                                            }
                                            MouseArea {
                                                id: pillTap
                                                anchors.fill: parent
                                                enabled: screen.ready && zoneCard.totalCount > 0 && (pill.isPower || zoneCard.modelData.can_dim)
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    const t = screen.areaTarget(zoneCard.modelData)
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

            // Right Sidebar: Recent Alerts & Infrastructure Status
            ColumnLayout {
                Layout.preferredWidth: 270
                Layout.minimumWidth: 250
                Layout.maximumWidth: 300
                Layout.alignment: Qt.AlignTop
                visible: screen.width >= 960
                spacing: 12

                // Recent Alerts
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: alertsCol.implicitHeight + 24
                    radius: 14
                    color: "#08131A"
                    border.color: "#223E4B"
                    ColumnLayout {
                        id: alertsCol
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 8
                        RowLayout {
                            Layout.fillWidth: true
                            Glyph { width: 16; height: 16; name: "signal"; ink: Theme.cyan }
                            TerminalText {
                                Layout.fillWidth: true
                                text: "Recent Alerts"
                                font.family: Theme.display
                                font.pixelSize: 17
                                font.weight: Font.DemiBold
                            }
                            Rectangle {
                                implicitWidth: 24; implicitHeight: 22; radius: 6
                                color: "#122631"; border.color: "#294B5C"
                                TerminalText {
                                    anchors.centerIn: parent
                                    text: String(screen.dueTimers.length + (screen.core.cameraMonitoring ? 1 : 0) + (screen.dashboard.stale ? 1 : 0))
                                    font.pixelSize: 12
                                }
                            }
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#1A303B" }
                        Repeater {
                            model: [
                                {
                                    title: screen.core.cameraMonitoring ? "Baby Monitor Active" : "Sound Monitor Standby",
                                    sub: screen.core.cameraMonitoring ? (screen.core.monitoredCamera || "Monitoring") : "Enable on Cameras tab",
                                    ink: screen.core.cameraMonitoring ? Theme.success : Theme.muted
                                },
                                {
                                    title: screen.dueTimers.length > 0 ? (screen.dueTimers.length + " Timer(s) Due") : "No Due Timers",
                                    sub: screen.dueTimers.length > 0 ? screen.dueTimers[0].label : "All timers clear",
                                    ink: screen.dueTimers.length > 0 ? Theme.warning : Theme.muted
                                },
                                {
                                    title: screen.ready ? "Lighting Synced" : "Lighting Status",
                                    sub: screen.core.homeFeedback || screen.dashboard.message || "Connected",
                                    ink: screen.ready ? Theme.cyan : Theme.warning
                                }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                implicitHeight: 54
                                radius: 9
                                color: "#0D1B23"
                                border.color: "#1B3340"
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    spacing: 8
                                    Rectangle { width: 8; height: 8; radius: 4; color: modelData.ink }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        spacing: 1
                                        TerminalText { Layout.fillWidth: true; text: modelData.title; font.pixelSize: 14; font.weight: Font.Medium; elide: Text.ElideRight }
                                        TerminalText { Layout.fillWidth: true; text: modelData.sub; color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight }
                                    }
                                }
                            }
                        }
                    }
                }

                // Infrastructure Status
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: infraCol.implicitHeight + 24
                    radius: 14
                    color: "#08131A"
                    border.color: "#223E4B"
                    ColumnLayout {
                        id: infraCol
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 8
                        RowLayout {
                            Layout.fillWidth: true
                            Glyph { width: 16; height: 16; name: "devices"; ink: Theme.cyan }
                            TerminalText {
                                Layout.fillWidth: true
                                text: "Infrastructure Status"
                                font.family: Theme.display
                                font.pixelSize: 17
                                font.weight: Font.DemiBold
                            }
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#1A303B" }
                        Repeater {
                            model: [
                                { name: "ASTRA Core", state: screen.core.connected ? "Online" : "Offline", ok: screen.core.connected },
                                { name: "Home Lighting", state: screen.ready ? "Connected" : (screen.dashboard.status || "Offline"), ok: screen.ready },
                                { name: "Security Monitor", state: screen.core.cameraMonitoring ? "Armed" : "Standby", ok: screen.core.cameraMonitoring },
                                { name: "Cameras", state: screen.onlineCamerasCount + " Online", ok: screen.onlineCamerasCount > 0 },
                                { name: "AI Core", state: screen.core.aiBusy ? "Busy" : (screen.core.connected ? "Ready" : "Offline"), ok: screen.core.connected }
                            ]
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 8
                                TerminalText { Layout.fillWidth: true; text: modelData.name; color: Theme.muted; font.pixelSize: 13 }
                                Rectangle { width: 7; height: 7; radius: 4; color: modelData.ok ? Theme.success : Theme.warning }
                                TerminalText { text: modelData.state; color: modelData.ok ? Theme.success : Theme.warning; font.pixelSize: 13 }
                            }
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
        TerminalButton { text: "Lights on"; enabled: screen.ready && screen.available.length > 0; onClicked: screen.power("on") }
        TerminalButton { text: "Lights off"; enabled: screen.ready && screen.available.length > 0; onClicked: screen.power("off") }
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
        columnSpacing: 8
        rowSpacing: 8

        Repeater {
            model: screen.detailOpen ? screen.lights : []
            delegate: Panel {
                id: lightCard
                required property var modelData
                readonly property bool isOn: modelData.state === "on"
                readonly property string stateText: !modelData.available ? "Unavailable" : isOn ? "On" : "Off"
                readonly property string summary: stateText + (isOn && modelData.brightness_percent != null
                    ? " · " + modelData.brightness_percent + "%" : "")
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: 250
                padding: 5
                topPadding: 10
                bottomPadding: 10

                RowLayout {
                    anchors.fill: parent
                    spacing: 4
                    TerminalButton {
                        id: openLightButton
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        implicitHeight: Math.max(Theme.touch, implicitContentHeight + topPadding + bottomPadding, 60)
                        alignLeft: true
                        glyphName: "light"
                        selected: lightCard.isOn
                        text: lightCard.modelData.name + "\n" + lightCard.summary
                        Accessible.name: lightCard.modelData.name + ", " + lightCard.summary + ", open controls"
                        onClicked: screen.openLight(lightCard.modelData.entity_id, openLightButton)
                    }
                    TerminalButton {
                        text: lightCard.isOn ? "Off" : "On"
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
