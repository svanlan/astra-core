pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — 2051 Precision Horological Clock Studio
// Four distinctive continuous instruments (Clock, Timers, Alarms, Stopwatch).
// Time-format preferences live in Settings; zero generic boxed dashboard cards.
Item {
    id: screen
    property var core: VoiceController.core
    property int tab: 0
    property date now: new Date()
    property real elapsed: ClockPreferences.elapsed()
    property string editingAlarm: ""
    property var selectedDays: []
    property var cachedAlarms: []
    property var cachedTimers: []
    property string lastAlarmsJson: ""
    property string lastTimersJson: ""
    readonly property var alarms: cachedAlarms
    readonly property var timers: cachedTimers
    readonly property real serverNow: now.getTime() / 1000 + (core.clockState.client_offset || 0)

    function syncModels() {
        const nextAlarms = core.clockState?.alarms || []
        const aJson = JSON.stringify(nextAlarms)
        if (aJson !== lastAlarmsJson) { lastAlarmsJson = aJson; cachedAlarms = nextAlarms }
        const nextTimers = core.timers || []
        const tJson = JSON.stringify(nextTimers)
        if (tJson !== lastTimersJson) { lastTimersJson = tJson; cachedTimers = nextTimers }
    }

    Component.onCompleted: {
        syncModels()
        if (core.refreshClock) core.refreshClock()
    }
    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onClockChanged() { screen.syncModels() }
        function onTimersChanged() { screen.syncModels() }
    }

    Timer {
        interval: screen.tab === 3 && ClockPreferences.stopwatchRunning ? 50 : 1000
        repeat: true
        running: screen.visible
        onTriggered: {
            screen.now = new Date()
            screen.elapsed = ClockPreferences.elapsed()
        }
    }

    function edit(alarm) {
        editingAlarm = alarm?.id || ""
        alarmName.text = alarm?.label || "Alarm"
        hours.value = alarm?.hour ?? 7
        minutes.value = alarm?.minute ?? 0
        selectedDays = alarm?.days || []
        alarmEnabled.checked = alarm?.enabled ?? true
        tab = 2
    }

    // Continuous atmospheric backdrop reacting to Theme.preset
    Canvas {
        anchors.fill: parent
        property int currentTab: screen.tab
        property string themePreset: Theme.preset
        onCurrentTabChanged: requestPaint()
        onThemePresetChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return
            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, String(Theme.bgTop))
            bg.addColorStop(1.0, String(Theme.bgBottom))
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            const gx = currentTab === 0 ? w * 0.5 : w * 0.30
            const gy = h * 0.54
            const gr = Math.min(w, h) * 0.58
            const glow = ctx.createRadialGradient(gx, gy, 10, gx, gy, gr)
            glow.addColorStop(0.0, String(currentTab === 1 ? Theme.auraSecondary : Theme.auraPrimary))
            glow.addColorStop(1.0, "rgba(0,0,0,0.0)")
            ctx.fillStyle = glow
            ctx.fillRect(0, 0, w, h)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 32
        anchors.rightMargin: 32
        anchors.topMargin: 18
        anchors.bottomMargin: 18
        spacing: 14

        // Minimal borderless typographic mode switcher
        RowLayout {
            Layout.fillWidth: true
            spacing: 32

            Repeater {
                model: ["CLOCK", "TIMERS", "ALARMS", "STOPWATCH"]
                delegate: Item {
                    id: modeItem
                    required property string modelData
                    required property int index
                    readonly property bool active: screen.tab === index
                    implicitWidth: modeTxt.implicitWidth + 16
                    height: 44

                    Text {
                        id: modeTxt
                        anchors.centerIn: parent
                        text: modeItem.modelData
                        font.family: Theme.display
                        font.pixelSize: 20
                        font.letterSpacing: 2.0
                        font.weight: modeItem.active ? Font.DemiBold : Font.Normal
                        color: modeItem.active ? Theme.text : "#6C8196"
                    }
                    Rectangle {
                        visible: modeItem.active
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: modeTxt.implicitWidth
                        height: 2.5
                        radius: 2
                        color: Theme.champagne
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.tab = modeItem.index
                    }
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modeItem.modelData + (modeItem.active ? ", selected" : "")
                }
            }

            Item { Layout.fillWidth: true }

            Text {
                text: screen.core.clockState.timezone || "America/Chicago"
                font.family: Theme.sans
                font.pixelSize: 15
                color: "#6C8196"
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }

        TerminalText {
            Layout.fillWidth: true
            text: screen.core.clockStatus
            visible: text !== ""
            wrapMode: Text.Wrap
            color: Theme.warning
        }

        // TAB 0: ORBITAL PRECISION CHRONOMETER (Not plain numbers on blank background!)
        Item {
            visible: screen.tab === 0
            Layout.fillWidth: true
            Layout.fillHeight: true

            RowLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width, 1080)
                spacing: 48

                // Left: Luminous 60-second precision radial chronometer dial
                Item {
                    readonly property real dialSize: Math.min(340, Math.max(220, screen.height * 0.52))
                    Layout.preferredWidth: dialSize
                    Layout.preferredHeight: dialSize

                    Canvas {
                        id: clockDial
                        anchors.fill: parent
                        property int sec: screen.now.getSeconds()
                        property int min: screen.now.getMinutes()
                        property int hr: screen.now.getHours() % 12
                        onSecChanged: requestPaint()
                        onWidthChanged: requestPaint()
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.reset()
                            const cx = width / 2, cy = height / 2, r = Math.min(width, height) / 2 - 14
                            if (r <= 0) return
                            // Outer hairline
                            ctx.strokeStyle = "rgba(181,197,210,0.16)"
                            ctx.lineWidth = 1.5
                            ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                            ctx.beginPath(); ctx.arc(cx, cy, r * 0.78, 0, Math.PI * 2); ctx.stroke()

                            // 60 precision ticks
                            for (let t = 0; t < 60; t++) {
                                const ang = (t / 60) * Math.PI * 2 - Math.PI / 2
                                const major = t % 5 === 0
                                const r1 = r * (major ? 0.86 : 0.93), r2 = r
                                ctx.strokeStyle = major ? "rgba(223,185,129,0.78)" : "rgba(128,222,244,0.28)"
                                ctx.lineWidth = major ? 2.4 : 1.0
                                ctx.beginPath()
                                ctx.moveTo(cx + Math.cos(ang) * r1, cy + Math.sin(ang) * r1)
                                ctx.lineTo(cx + Math.cos(ang) * r2, cy + Math.sin(ang) * r2)
                                ctx.stroke()
                            }

                            // Luminous second sweep arc
                            const secAng = (sec / 60) * Math.PI * 2 - Math.PI / 2
                            ctx.strokeStyle = "#80DEF4"
                            ctx.lineWidth = 4
                            ctx.lineCap = "round"
                            ctx.beginPath()
                            ctx.arc(cx, cy, r - 6, -Math.PI / 2, secAng)
                            ctx.stroke()

                            // Minute & Hour hands
                            const minAng = ((min + sec / 60) / 60) * Math.PI * 2 - Math.PI / 2
                            const hrAng = ((hr + min / 60) / 12) * Math.PI * 2 - Math.PI / 2
                            ctx.strokeStyle = "#F1F6FA"
                            ctx.lineWidth = 3.2
                            ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(minAng) * r * 0.68, cy + Math.sin(minAng) * r * 0.68); ctx.stroke()
                            ctx.strokeStyle = "#DFB981"
                            ctx.lineWidth = 4.5
                            ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(hrAng) * r * 0.45, cy + Math.sin(hrAng) * r * 0.45); ctx.stroke()
                            ctx.fillStyle = "#F1F6FA"
                            ctx.beginPath(); ctx.arc(cx, cy, 5, 0, Math.PI * 2); ctx.fill()
                        }
                    }
                }

                // Right: Oversized luminous digital readout + date + background status
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Text {
                        objectName: "clockDigits"
                        font.family: Theme.display
                        font.pixelSize: Math.min(138, Math.max(84, screen.width / 8.5))
                        font.weight: Font.DemiBold
                        color: Theme.text
                        text: ClockPreferences.formatTime(screen.now, true, false)
                    }

                    RowLayout {
                        spacing: 14
                        Text {
                            visible: !ClockPreferences.clock24h
                            text: screen.now.getHours() >= 12 ? "PM" : "AM"
                            font.family: Theme.display
                            font.pixelSize: 28
                            font.weight: Font.DemiBold
                            color: Theme.champagne
                        }
                        Text {
                            text: Qt.formatDate(screen.now, "dddd · MMMM d, yyyy").toUpperCase()
                            font.family: Theme.sans
                            font.pixelSize: 22
                            font.letterSpacing: 1.6
                            color: Theme.titanium
                        }
                    }

                    // Actionable permission control ONLY when notifications/alarms are blocked (detailed diagnostics live in Settings → Clock)
                    TerminalButton {
                        Layout.topMargin: 12
                        readonly property string bgStatus: screen.core.clockBackgroundStatus ? String(screen.core.clockBackgroundStatus() || "") : ""
                        visible: bgStatus.toLowerCase().indexOf("blocked") >= 0 || bgStatus.toLowerCase().indexOf("not granted") >= 0
                        text: "Enable Alert Notifications"
                        primary: true
                        onClicked: if (screen.core.requestClockPermission) screen.core.requestClockPermission()
                    }
                }
            }
        }

        // TAB 1: LUMINOUS RADIAL TIMERS (Continuous surface — zero boxed cards!)
        RowLayout {
            visible: screen.tab === 1
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 32

            // Left 60%: Oversized floating radial countdown instruments
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.56
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 26

                    Text {
                        visible: screen.timers.length === 0
                        Layout.topMargin: 48
                        text: "No active timers — pick a preset or dial a duration on the right."
                        font.family: Theme.sans
                        font.pixelSize: 20
                        color: Theme.titanium
                    }

                    Repeater {
                        model: screen.timers
                        delegate: RowLayout {
                            id: timerInst
                            required property var modelData
                            required property int index
                            readonly property real remainingSec: modelData.state === "due" ? 0
                                : Math.max(0, modelData.state === "paused" ? (modelData.remaining || 0) : ((modelData.due || 0) - screen.serverNow))
                            readonly property real totalSec: Math.max(1, modelData.seconds || modelData.duration || remainingSec || 1)
                            readonly property real progress: Math.max(0, Math.min(1, remainingSec / totalSec))
                            readonly property color ringColor: modelData.state === "due" ? Theme.critical
                                : index % 2 === 0 ? Theme.champagne : Theme.glacier

                            Layout.fillWidth: true
                            spacing: 28

                            // Large luminous circular timer gauge floating directly on canvas
                            Item {
                                width: 176; height: 176
                                Canvas {
                                    anchors.fill: parent
                                    property real pct: timerInst.progress
                                    property color strokeCol: timerInst.ringColor
                                    onPctChanged: requestPaint()
                                    onStrokeColChanged: requestPaint()
                                    onPaint: {
                                        const ctx = getContext("2d")
                                        ctx.reset()
                                        const cx = width / 2, cy = height / 2, r = width / 2 - 12
                                        ctx.lineWidth = 8
                                        ctx.strokeStyle = "rgba(181,197,210,0.12)"
                                        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                                        ctx.strokeStyle = strokeCol
                                        ctx.lineCap = "round"
                                        ctx.beginPath()
                                        ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * pct)
                                        ctx.stroke()
                                    }
                                }

                                ColumnLayout {
                                    anchors.centerIn: parent
                                    spacing: 2
                                    Text {
                                        Layout.alignment: Qt.AlignHCenter
                                        text: timerInst.modelData.state === "due" ? "DUE" : ClockPreferences.duration(timerInst.remainingSec)
                                        font.family: Theme.display
                                        font.pixelSize: 38
                                        font.weight: Font.DemiBold
                                        color: Theme.text
                                    }
                                    Text {
                                        Layout.alignment: Qt.AlignHCenter
                                        text: timerInst.modelData.state === "paused" ? "PAUSED"
                                            : timerInst.modelData.state === "due" ? "COMPLETE" : "SHARED"
                                        font.family: Theme.sans
                                        font.pixelSize: 12
                                        font.letterSpacing: 1.5
                                        color: timerInst.ringColor
                                    }
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 14

                                Text {
                                    text: timerInst.modelData.label || "Timer"
                                    font.family: Theme.display
                                    font.pixelSize: 30
                                    font.weight: Font.DemiBold
                                    color: Theme.text
                                }

                                RowLayout {
                                    spacing: 12
                                    Rectangle {
                                        height: 48; radius: 24; implicitWidth: 112
                                        color: timerInst.ringColor
                                        opacity: !screen.core.clockBusy && timerInst.modelData.state !== "due" ? 1.0 : 0.4
                                        Text {
                                            anchors.centerIn: parent
                                            text: timerInst.modelData.state === "paused" ? "Resume" : "Pause"
                                            font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.darkInk
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            enabled: !screen.core.clockBusy && timerInst.modelData.state !== "due"
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: screen.core.clockCommand(timerInst.modelData.state === "paused" ? "timer_resume" : "timer_pause", { id: timerInst.modelData.id })
                                        }
                                    }
                                    Rectangle {
                                        height: 48; radius: 24; implicitWidth: 94
                                        color: "#14FFFFFF"; border.width: 1; border.color: "#2AB5C5D2"
                                        Text { anchors.centerIn: parent; text: "+1 min"; font.family: Theme.display; font.pixelSize: 18; color: Theme.text }
                                        MouseArea {
                                            anchors.fill: parent; enabled: !screen.core.clockBusy; cursorShape: Qt.PointingHandCursor
                                            onClicked: screen.core.clockCommand("timer_add", { id: timerInst.modelData.id, seconds: 60 })
                                        }
                                    }
                                    Rectangle {
                                        height: 48; radius: 24; implicitWidth: 100
                                        color: "transparent"; border.width: 1; border.color: "#44F87171"
                                        Text { anchors.centerIn: parent; text: timerInst.modelData.state === "due" ? "Dismiss" : "Cancel"; font.family: Theme.display; font.pixelSize: 18; color: Theme.critical }
                                        MouseArea {
                                            anchors.fill: parent; enabled: !screen.core.clockBusy; cursorShape: Qt.PointingHandCursor
                                            onClicked: screen.core.clockCommand(timerInst.modelData.state === "due" ? "timer_ack" : "timer_cancel", { id: timerInst.modelData.id })
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: "#18B5C5D2" }

            // Right 40%: Clean Quick Timer Creator
            ColumnLayout {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.38
                spacing: 16

                Text {
                    text: "NEW TIMER"
                    font.family: Theme.sans
                    font.pixelSize: 13
                    font.letterSpacing: 2.2
                    color: Theme.titanium
                }

                // Oversized selected duration display
                Text {
                    text: timerHours.value.toString().padStart(2, "0") + ":" + timerMinutes.value.toString().padStart(2, "0") + ":" + timerSeconds.value.toString().padStart(2, "0")
                    font.family: Theme.display
                    font.pixelSize: 54
                    font.weight: Font.DemiBold
                    color: Theme.text
                }

                // Tactile circular presets
                GridLayout {
                    Layout.fillWidth: true
                    columns: 3
                    rowSpacing: 10
                    columnSpacing: 10
                    Repeater {
                        model: [1, 5, 10, 15, 25, 45]
                        delegate: Rectangle {
                            id: pChip
                            required property int modelData
                            readonly property bool picked: timerHours.value === 0 && timerMinutes.value === modelData && timerSeconds.value === 0
                            Layout.fillWidth: true
                            height: 52
                            radius: 26
                            color: picked ? "#2680DEF4" : "#12FFFFFF"
                            border.width: 1
                            border.color: picked ? Theme.glacier : "#22B5C5D2"
                            Text { anchors.centerIn: parent; text: pChip.modelData + " min"; font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold; color: Theme.text }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: { timerHours.value = 0; timerMinutes.value = pChip.modelData; timerSeconds.value = 0 }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: pChip.modelData + " minute preset"
                        }
                    }
                }

                // Integrated HORIZON vertical numeric stepper drums
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 168

                    // Subtle orbital ring glow behind the time drums
                    Rectangle {
                        anchors.centerIn: parent
                        width: Math.min(parent.width, 280)
                        height: 160
                        radius: 80
                        color: "transparent"
                        border.width: 1
                        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.16)
                        visible: AppearanceSettings.decorations
                    }

                    RowLayout {
                        anchors.fill: parent
                        spacing: 12
                        HorizonStepper {
                            id: timerHours
                            from: 0; to: 23; value: 0
                            unitLabel: "HOURS"
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Accessible.name: "Timer hours"
                        }
                        HorizonStepper {
                            id: timerMinutes
                            from: 0; to: 59; value: 10
                            unitLabel: "MINUTES"
                            activeGlow: true
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Accessible.name: "Timer minutes"
                        }
                        HorizonStepper {
                            id: timerSeconds
                            from: 0; to: 59; value: 0
                            unitLabel: "SECONDS"
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Accessible.name: "Timer seconds"
                        }
                    }
                }

                TerminalField {
                    id: timerName
                    Layout.fillWidth: true
                    placeholderText: "Label (e.g. Pasta, Laundry)"
                    text: "Timer"
                    Accessible.name: "Timer name"
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.fillWidth: true
                    height: 60
                    radius: 30
                    readonly property bool canStart: screen.core.connected
                        && (timerHours.value * 3600 + timerMinutes.value * 60 + timerSeconds.value) > 0
                    color: canStart ? Theme.glacier : "#1A2B42"
                    opacity: canStart ? 1.0 : 0.45
                    Text {
                        anchors.centerIn: parent
                        text: "Start Timer"
                        font.family: Theme.display; font.pixelSize: 22; font.weight: Font.DemiBold
                        color: parent.canStart ? Theme.darkInk : Theme.titanium
                    }
                    MouseArea {
                        anchors.fill: parent; enabled: parent.canStart; cursorShape: Qt.PointingHandCursor
                        onClicked: screen.core.clockCommand("timer_create", {
                            label: timerName.text.trim() || "Timer",
                            seconds: timerHours.value * 3600 + timerMinutes.value * 60 + timerSeconds.value
                        })
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: "Start timer"
                }
            }
        }

        // TAB 2: HORIZON ALARM TIMELINE (Continuous hairlines, giant numerals, day dots)
        RowLayout {
            visible: screen.tab === 2
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 32

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.56
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 0

                    Repeater {
                        model: screen.alarms
                        delegate: Item {
                            id: alarmStrip
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: 112

                            RowLayout {
                                anchors.fill: parent
                                anchors.topMargin: 12; anchors.bottomMargin: 12
                                spacing: 20

                                Text {
                                    text: ClockPreferences.formatHourMinute(alarmStrip.modelData.hour, alarmStrip.modelData.minute)
                                    font.family: Theme.display
                                    font.pixelSize: 42
                                    font.weight: Font.DemiBold
                                    color: alarmStrip.modelData.enabled ? Theme.text : "#5C7186"
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text {
                                        text: alarmStrip.modelData.label + (alarmStrip.modelData.due_event ? " · DUE" : alarmStrip.modelData.snooze_until ? " · SNOOZING" : "")
                                        font.family: Theme.display
                                        font.pixelSize: 22
                                        color: alarmStrip.modelData.enabled ? Theme.text : "#6C8196"
                                    }
                                    RowLayout {
                                        spacing: 6
                                        Repeater {
                                            model: ["M","T","W","T","F","S","S"]
                                            delegate: Rectangle {
                                                required property string modelData
                                                required property int index
                                                readonly property bool activeDay: alarmStrip.modelData.days.includes(index)
                                                width: 26; height: 26; radius: 13
                                                color: activeDay && alarmStrip.modelData.enabled ? "#2ADFB981" : "transparent"
                                                border.width: 1
                                                border.color: activeDay ? (alarmStrip.modelData.enabled ? Theme.champagne : "#4A6075") : "#1EB5C5D2"
                                                Text {
                                                    anchors.centerIn: parent; text: modelData
                                                    font.family: Theme.sans; font.pixelSize: 12; font.weight: Font.DemiBold
                                                    color: activeDay ? (alarmStrip.modelData.enabled ? Theme.champagne : "#6C8196") : "#4A6075"
                                                }
                                            }
                                        }
                                    }
                                }

                                // Large tactile HORIZON pill switch
                                ToggleRow {
                                    text: ""
                                    Layout.preferredWidth: 56
                                    checked: alarmStrip.modelData.enabled
                                    enabled: screen.core.connected
                                    Accessible.name: "Toggle " + alarmStrip.modelData.label
                                    onClicked: screen.core.clockCommand("alarm_save", {
                                        id: alarmStrip.modelData.id, label: alarmStrip.modelData.label,
                                        hour: alarmStrip.modelData.hour, minute: alarmStrip.modelData.minute,
                                        days: alarmStrip.modelData.days, enabled: checked
                                    })
                                }

                                Text {
                                    text: "Edit"
                                    font.family: Theme.display; font.pixelSize: 17; color: Theme.glacier
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.edit(alarmStrip.modelData) }
                                }
                                Text {
                                    text: "Delete"
                                    font.family: Theme.display; font.pixelSize: 17; color: Theme.critical
                                    MouseArea {
                                        anchors.fill: parent; enabled: !screen.core.clockBusy; cursorShape: Qt.PointingHandCursor
                                        onClicked: screen.core.clockCommand("alarm_delete", { id: alarmStrip.modelData.id })
                                    }
                                }
                            }

                            Rectangle {
                                anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                                height: 1; color: "#18B5C5D2"
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: "#18B5C5D2" }

            // Right 40%: Clean Alarm Composer
            ColumnLayout {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.38
                spacing: 14

                Text {
                    text: screen.editingAlarm ? "EDIT ALARM" : "NEW ALARM"
                    font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 2.2; color: Theme.titanium
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 164
                    spacing: 12
                    HorizonStepper {
                        id: hours
                        from: 0; to: 23; value: 7
                        unitLabel: ClockPreferences.clock24h ? "HOUR (24H)" : (value >= 12 ? "HOUR · PM" : "HOUR · AM")
                        activeGlow: true
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Accessible.name: "Alarm hour"
                    }
                    HorizonStepper {
                        id: minutes
                        from: 0; to: 59; value: 0
                        unitLabel: "MINUTE"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Accessible.name: "Alarm minute"
                    }
                    ColumnLayout {
                        Layout.preferredWidth: 96
                        Layout.fillHeight: true
                        spacing: 10
                        TerminalButton {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            visible: !ClockPreferences.clock24h
                            text: hours.value >= 12 ? "PM" : "AM"
                            selected: true
                            Accessible.name: "Toggle AM or PM"
                            onClicked: hours.setValue((hours.value + 12) % 24)
                        }
                        HorizonCheck {
                            id: alarmEnabled
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            text: "Armed"
                            checked: true
                            Accessible.name: "Alarm enabled"
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    Repeater {
                        model: ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
                        delegate: Rectangle {
                            id: dayPill
                            required property string modelData
                            required property int index
                            readonly property bool picked: screen.selectedDays.includes(index)
                            Layout.fillWidth: true; height: 42; radius: 21
                            color: picked ? "#2ADFB981" : "#10FFFFFF"
                            border.width: 1; border.color: picked ? Theme.champagne : "#22B5C5D2"
                            Text { anchors.centerIn: parent; text: dayPill.modelData.slice(0,2); font.family: Theme.sans; font.pixelSize: 14; color: dayPill.picked ? Theme.champagne : Theme.titanium }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: screen.selectedDays = dayPill.picked
                                    ? screen.selectedDays.filter(d => d !== dayPill.index)
                                    : screen.selectedDays.concat([dayPill.index])
                            }
                            Accessible.role: Accessible.CheckBox
                            Accessible.name: "Repeat on " + dayPill.modelData
                        }
                    }
                }

                TerminalField { id: alarmName; Layout.fillWidth: true; text: "Alarm"; placeholderText: "Alarm label"; Accessible.name: "Alarm name" }

                Item { Layout.fillHeight: true }

                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Rectangle {
                        Layout.fillWidth: true; height: 58; radius: 29
                        color: screen.core.connected ? Theme.champagne : "#1A2B42"
                        Text { anchors.centerIn: parent; text: screen.editingAlarm ? "Save Alarm" : "Create Alarm"; font.family: Theme.display; font.pixelSize: 20; font.weight: Font.DemiBold; color: Theme.darkInk }
                        MouseArea {
                            anchors.fill: parent; enabled: screen.core.connected; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                screen.core.clockCommand("alarm_save", {
                                    id: screen.editingAlarm, label: alarmName.text.trim() || "Alarm",
                                    hour: hours.value, minute: minutes.value,
                                    days: screen.selectedDays, enabled: alarmEnabled.checked
                                })
                                screen.editingAlarm = ""
                            }
                        }
                    }
                    Rectangle {
                        width: 96; height: 58; radius: 29; color: "transparent"; border.width: 1; border.color: "#2AB5C5D2"
                        Text { anchors.centerIn: parent; text: "Reset"; font.family: Theme.display; font.pixelSize: 18; color: Theme.titanium }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.edit(null) }
                    }
                }
            }
        }

        // TAB 3: RADIAL PRECISION STOPWATCH
        RowLayout {
            visible: screen.tab === 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 36

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.58
                spacing: 24

                Item {
                    Layout.alignment: Qt.AlignHCenter
                    readonly property real dialW: Math.min(320, Math.max(220, screen.height * 0.48))
                    Layout.preferredWidth: dialW
                    Layout.preferredHeight: dialW

                    Canvas {
                        anchors.fill: parent
                        property real ms: screen.elapsed
                        onMsChanged: requestPaint()
                        onWidthChanged: requestPaint()
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.reset()
                            const cx = width / 2, cy = height / 2, r = Math.min(width, height) / 2 - 14
                            if (r <= 0) return
                            ctx.strokeStyle = "rgba(181,197,210,0.14)"
                            ctx.lineWidth = 6
                            ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                            const frac = (ms % 60000) / 60000
                            ctx.strokeStyle = ClockPreferences.stopwatchRunning ? "#80DEF4" : "#DFB981"
                            ctx.lineWidth = 6
                            ctx.lineCap = "round"
                            ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * frac); ctx.stroke()
                        }
                    }

                    Text {
                        anchors.centerIn: parent
                        font.family: Theme.display
                        font.pixelSize: Math.min(64, parent.width / 5.2)
                        font.weight: Font.DemiBold
                        color: Theme.text
                        text: ClockPreferences.duration(Math.floor(screen.elapsed / 1000)) + "." + Math.floor(screen.elapsed % 1000 / 10).toString().padStart(2, "0")
                    }
                }

                // Clearly differentiated primary vs secondary controls
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 24

                    Rectangle {
                        width: 112; height: 56; radius: 28
                        color: "transparent"; border.width: 1; border.color: "#2AB5C5D2"
                        Text { anchors.centerIn: parent; text: "Reset"; font.family: Theme.display; font.pixelSize: 20; color: Theme.titanium }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { ClockPreferences.resetStopwatch(); screen.elapsed = 0 } }
                        Accessible.role: Accessible.Button; Accessible.name: "Reset stopwatch"
                    }

                    Rectangle {
                        width: 180; height: 64; radius: 32
                        color: ClockPreferences.stopwatchRunning ? Theme.champagne : Theme.glacier
                        Text {
                            anchors.centerIn: parent
                            text: ClockPreferences.stopwatchRunning ? "Pause" : ClockPreferences.stopwatchBase ? "Resume" : "Start"
                            font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.darkInk
                        }
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                ClockPreferences.stopwatchRunning ? ClockPreferences.pauseStopwatch() : ClockPreferences.startStopwatch()
                                screen.elapsed = ClockPreferences.elapsed()
                            }
                        }
                        Accessible.role: Accessible.Button; Accessible.name: ClockPreferences.stopwatchRunning ? "Pause stopwatch" : "Start stopwatch"
                    }

                    Rectangle {
                        width: 112; height: 56; radius: 28
                        color: ClockPreferences.stopwatchRunning ? "#1A80DEF4" : "transparent"
                        border.width: 1; border.color: ClockPreferences.stopwatchRunning ? Theme.glacier : "#22B5C5D2"
                        opacity: ClockPreferences.stopwatchRunning ? 1.0 : 0.4
                        Text { anchors.centerIn: parent; text: "Lap"; font.family: Theme.display; font.pixelSize: 20; color: Theme.text }
                        MouseArea { anchors.fill: parent; enabled: ClockPreferences.stopwatchRunning; cursorShape: Qt.PointingHandCursor; onClicked: ClockPreferences.lap() }
                        Accessible.role: Accessible.Button; Accessible.name: "Record lap"
                    }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: "#18B5C5D2" }

            ColumnLayout {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.36
                spacing: 12

                Text { text: "LAPS"; font.family: Theme.sans; font.pixelSize: 13; font.letterSpacing: 2.2; color: Theme.titanium }

                ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                    ColumnLayout {
                        width: parent.width; spacing: 10
                        Repeater {
                            model: JSON.parse(ClockPreferences.lapsJson)
                            delegate: RowLayout {
                                required property real modelData
                                required property int index
                                Layout.fillWidth: true
                                Text { text: "Lap " + (index + 1); font.family: Theme.sans; font.pixelSize: 18; color: Theme.titanium; Layout.fillWidth: true }
                                Text {
                                    text: ClockPreferences.duration(Math.floor(modelData / 1000)) + "." + Math.floor(modelData % 1000 / 10).toString().padStart(2, "0")
                                    font.family: Theme.display; font.pixelSize: 24; font.weight: Font.DemiBold; color: Theme.text
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
