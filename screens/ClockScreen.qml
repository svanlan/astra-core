pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Clock Studio (Precision Instrument)
Item {
    id: screen
    property var core: VoiceController.core
    property int tab: 0
    property date now: new Date()
    property real elapsed: ClockPreferences.elapsed()
    property string editingAlarm: ""
    property var selectedDays: []
    readonly property var alarms: core.clockState.alarms || []
    readonly property var timers: core.timers || []
    readonly property real serverNow: now.getTime() / 1000 + (core.clockState.client_offset || 0)

    Component.onCompleted: core.refreshClock()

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

    Rectangle {
        anchors.fill: parent
        color: Theme.obsidian
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 16

        // Top 4-mode segmented switcher
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                height: 52
                radius: 16
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline
                Layout.fillWidth: true

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 4
                    spacing: 4

                    Repeater {
                        model: ["Clock", "Timers", "Alarms", "Stopwatch"]
                        delegate: Rectangle {
                            id: segTab
                            required property string modelData
                            required property int index
                            readonly property bool active: screen.tab === index
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 12
                            color: active ? Theme.elevated : "transparent"

                            Text {
                                anchors.centerIn: parent
                                text: segTab.modelData
                                font.family: Theme.display
                                font.pixelSize: 19
                                font.weight: segTab.active ? Font.DemiBold : Font.Medium
                                color: segTab.active ? Theme.text : Theme.titanium
                            }

                            Rectangle {
                                visible: segTab.active
                                anchors.bottom: parent.bottom
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: 44
                                height: 3
                                radius: 2
                                color: Theme.champagne
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: screen.tab = segTab.index
                            }

                            Accessible.role: Accessible.PageTab
                            Accessible.name: segTab.modelData + (segTab.active ? ", selected" : "")
                        }
                    }
                }
            }
        }

        // Status / error banner
        TerminalText {
            Layout.fillWidth: true
            text: screen.core.clockStatus
            visible: text !== ""
            wrapMode: Text.Wrap
            color: Theme.warning
        }

        // TAB 0: PRECISION CLOCK
        Item {
            visible: screen.tab === 0
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width - 32, 860)
                spacing: 18

                Text {
                    objectName: "clockDigits"
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    font.family: Theme.display
                    font.pixelSize: Math.min(144, Math.max(72, screen.width / 7.5))
                    font.weight: Font.DemiBold
                    color: Theme.text
                    text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm:ss" : "h:mm:ss AP")
                }

                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    font.family: Theme.sans
                    font.pixelSize: 26
                    color: Theme.titanium
                    text: Qt.formatDate(screen.now, "dddd, MMMM d, yyyy")
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: clockMetaRow.implicitHeight + 28
                    radius: Theme.radius
                    color: Theme.midnight
                    border.width: 1
                    border.color: Theme.hairline

                    ColumnLayout {
                        id: clockMetaRow
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10

                        ToggleRow {
                            Layout.fillWidth: true
                            text: "24-hour time"
                            checked: ClockPreferences.clock24h
                            onToggled: ClockPreferences.clock24h = checked
                        }

                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            font.family: Theme.sans
                            font.pixelSize: 15
                            color: Theme.titanium
                            text: screen.core.clockBackgroundStatus()
                        }
                    }
                }
            }
        }

        // TAB 1: TIMERS (Asymmetric Precision Gauges + Quick Creator)
        RowLayout {
            visible: screen.tab === 1
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 20

            // Left 55%: Active Luminous Countdown Instruments
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.54
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 14

                    Rectangle {
                        visible: screen.timers.length === 0
                        Layout.fillWidth: true
                        implicitHeight: 220
                        radius: Theme.radiusLg
                        color: Theme.midnight
                        border.width: 1
                        border.color: Theme.hairline

                        ColumnLayout {
                            anchors.centerIn: parent
                            spacing: 8
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: "No active timers"
                                font.family: Theme.display
                                font.pixelSize: 24
                                color: Theme.text
                            }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: "Select a preset on the right or ask ASTRA to start a named timer."
                                font.family: Theme.sans
                                font.pixelSize: 16
                                color: Theme.titanium
                            }
                        }
                    }

                    Repeater {
                        model: screen.timers
                        delegate: Rectangle {
                            id: timerCard
                            required property var modelData
                            required property int index
                            readonly property real remainingSec: modelData.state === "due" ? 0
                                : Math.max(0, modelData.state === "paused" ? (modelData.remaining || 0) : ((modelData.due || 0) - screen.serverNow))
                            readonly property real totalSec: Math.max(1, modelData.seconds || modelData.duration || remainingSec || 1)
                            readonly property real progress: Math.max(0, Math.min(1, remainingSec / totalSec))
                            readonly property color ringColor: modelData.state === "due" ? Theme.critical
                                : index % 2 === 0 ? Theme.champagne : Theme.glacier

                            Layout.fillWidth: true
                            implicitHeight: 196
                            radius: Theme.radiusLg
                            color: Theme.midnight
                            border.width: 1
                            border.color: modelData.state === "due" ? Theme.critical : Theme.hairline

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 18
                                spacing: 20

                                // Circular horological progress arc
                                Item {
                                    width: 148; height: 148
                                    Canvas {
                                        id: ringCanvas
                                        anchors.fill: parent
                                        property real pct: timerCard.progress
                                        property color strokeCol: timerCard.ringColor
                                        onPctChanged: requestPaint()
                                        onStrokeColChanged: requestPaint()
                                        onPaint: {
                                            const ctx = getContext("2d")
                                            ctx.reset()
                                            const cx = width / 2, cy = height / 2, r = width / 2 - 10
                                            ctx.lineWidth = 8
                                            ctx.strokeStyle = "#1E3046"
                                            ctx.beginPath()
                                            ctx.arc(cx, cy, r, 0, Math.PI * 2)
                                            ctx.stroke()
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
                                            text: timerCard.modelData.state === "due" ? "DUE"
                                                : ClockPreferences.duration(timerCard.remainingSec)
                                            font.family: Theme.display
                                            font.pixelSize: 32
                                            font.weight: Font.DemiBold
                                            color: Theme.text
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignHCenter
                                            text: timerCard.modelData.state === "paused" ? "PAUSED"
                                                : timerCard.modelData.state === "due" ? "COMPLETE" : "SHARED"
                                            font.family: Theme.sans
                                            font.pixelSize: 12
                                            color: timerCard.ringColor
                                        }
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 12

                                    Text {
                                        text: timerCard.modelData.label || "Timer"
                                        font.family: Theme.display
                                        font.pixelSize: 26
                                        font.weight: Font.DemiBold
                                        color: Theme.text
                                        Layout.fillWidth: true
                                        elide: Text.ElideRight
                                    }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: 10

                                        TerminalButton {
                                            text: timerCard.modelData.state === "paused" ? "Resume" : "Pause"
                                            enabled: !screen.core.clockBusy && timerCard.modelData.state !== "due"
                                            onClicked: screen.core.clockCommand(timerCard.modelData.state === "paused" ? "timer_resume" : "timer_pause", { id: timerCard.modelData.id })
                                        }
                                        TerminalButton {
                                            text: "+1 min"
                                            enabled: !screen.core.clockBusy
                                            onClicked: screen.core.clockCommand("timer_add", { id: timerCard.modelData.id, seconds: 60 })
                                        }
                                        TerminalButton {
                                            text: timerCard.modelData.state === "due" ? "Dismiss" : "Cancel"
                                            enabled: !screen.core.clockBusy
                                            onClicked: screen.core.clockCommand(timerCard.modelData.state === "due" ? "timer_ack" : "timer_cancel", { id: timerCard.modelData.id })
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Right 45%: Quick Timer Creator
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.42
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 14

                    Text {
                        text: "Quick Timer"
                        font.family: Theme.display
                        font.pixelSize: 22
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }

                    // One-touch circular presets
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        rowSpacing: 10
                        columnSpacing: 10

                        Repeater {
                            model: [1, 5, 10, 15, 25, 45]
                            delegate: Rectangle {
                                id: presetBtn
                                required property int modelData
                                Layout.fillWidth: true
                                height: 56
                                radius: 28
                                color: presetArea.pressed ? Theme.obsidian : Theme.elevated
                                border.width: 1
                                border.color: (timerHours.value === 0 && timerMinutes.value === modelData && timerSeconds.value === 0)
                                    ? Theme.glacier : Theme.border

                                Text {
                                    anchors.centerIn: parent
                                    text: presetBtn.modelData + "m"
                                    font.family: Theme.display
                                    font.pixelSize: 20
                                    font.weight: Font.DemiBold
                                    color: Theme.text
                                }

                                MouseArea {
                                    id: presetArea
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        timerHours.value = 0
                                        timerMinutes.value = presetBtn.modelData
                                        timerSeconds.value = 0
                                    }
                                }

                                Accessible.role: Accessible.Button
                                Accessible.name: presetBtn.modelData + " minute preset"
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text { text: "Hours"; color: Theme.titanium; font.pixelSize: 14 }
                            SpinBox { id: timerHours; from: 0; to: 23; editable: true; Layout.fillWidth: true; Accessible.name: "Timer hours" }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text { text: "Minutes"; color: Theme.titanium; font.pixelSize: 14 }
                            SpinBox { id: timerMinutes; from: 0; to: 59; value: 10; editable: true; Layout.fillWidth: true; Accessible.name: "Timer minutes" }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text { text: "Seconds"; color: Theme.titanium; font.pixelSize: 14 }
                            SpinBox { id: timerSeconds; from: 0; to: 59; editable: true; Layout.fillWidth: true; Accessible.name: "Timer seconds" }
                        }
                    }

                    TerminalField {
                        id: timerName
                        Layout.fillWidth: true
                        placeholderText: "Timer label (optional)"
                        text: "Timer"
                        Accessible.name: "Timer name"
                    }

                    Item { Layout.fillHeight: true }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 60
                        radius: 16
                        readonly property bool canStart: screen.core.connected && !screen.core.clockBusy
                            && (timerHours.value * 3600 + timerMinutes.value * 60 + timerSeconds.value) > 0
                        color: canStart ? Theme.glacier : Theme.elevated
                        opacity: canStart ? 1.0 : 0.5

                        Text {
                            anchors.centerIn: parent
                            text: "Start Timer"
                            font.family: Theme.display
                            font.pixelSize: 22
                            font.weight: Font.DemiBold
                            color: parent.canStart ? Theme.darkInk : Theme.titanium
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: parent.canStart
                            cursorShape: Qt.PointingHandCursor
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
        }

        // TAB 2: ALARMS
        RowLayout {
            visible: screen.tab === 2
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 20

            // Left: Existing alarms list
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.54
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 12

                    Repeater {
                        model: screen.alarms
                        delegate: Rectangle {
                            id: alarmCard
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: alarmCol.implicitHeight + 28
                            radius: Theme.radius
                            color: Theme.midnight
                            border.width: 1
                            border.color: modelData.due_event ? Theme.champagne : Theme.hairline

                            ColumnLayout {
                                id: alarmCol
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: alarmCard.modelData.hour.toString().padStart(2, "0") + ":" + alarmCard.modelData.minute.toString().padStart(2, "0")
                                        font.family: Theme.display
                                        font.pixelSize: 38
                                        font.weight: Font.DemiBold
                                        color: alarmCard.modelData.enabled ? Theme.text : Theme.titanium
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Text {
                                            text: alarmCard.modelData.label + (alarmCard.modelData.due_event ? " · Due" : alarmCard.modelData.snooze_until ? " · Snoozing" : "")
                                            font.family: Theme.display
                                            font.pixelSize: 20
                                            color: Theme.text
                                        }
                                        Text {
                                            text: alarmCard.modelData.days.length ? alarmCard.modelData.days.map(d => ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][d]).join(" · ") : "One shot"
                                            font.family: Theme.sans
                                            font.pixelSize: 15
                                            color: Theme.titanium
                                        }
                                    }
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    TerminalButton { text: "Edit"; onClicked: screen.edit(alarmCard.modelData) }
                                    TerminalButton {
                                        text: alarmCard.modelData.enabled ? "Disable" : "Enable"
                                        enabled: !screen.core.clockBusy
                                        onClicked: screen.core.clockCommand("alarm_save", {
                                            id: alarmCard.modelData.id, label: alarmCard.modelData.label,
                                            hour: alarmCard.modelData.hour, minute: alarmCard.modelData.minute,
                                            days: alarmCard.modelData.days, enabled: !alarmCard.modelData.enabled
                                        })
                                    }
                                    TerminalButton {
                                        text: "Snooze " + ClockPreferences.snoozeMinutes + " min"
                                        visible: !!alarmCard.modelData.due_event
                                        enabled: !screen.core.clockBusy
                                        onClicked: screen.core.clockCommand("alarm_snooze", {
                                            id: alarmCard.modelData.id, occurrence: alarmCard.modelData.due_event,
                                            seconds: ClockPreferences.snoozeMinutes * 60
                                        })
                                    }
                                    TerminalButton {
                                        text: "Dismiss"
                                        visible: !!alarmCard.modelData.due_event
                                        enabled: !screen.core.clockBusy
                                        onClicked: screen.core.clockCommand("alarm_dismiss", {
                                            id: alarmCard.modelData.id, occurrence: alarmCard.modelData.due_event
                                        })
                                    }
                                    TerminalButton {
                                        text: "Delete"
                                        enabled: !screen.core.clockBusy
                                        onClicked: screen.core.clockCommand("alarm_delete", { id: alarmCard.modelData.id })
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Right: Alarm editor
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.42
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 12

                    Text {
                        text: screen.editingAlarm ? "Edit Alarm" : "New Alarm"
                        font.family: Theme.display
                        font.pixelSize: 22
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }
                    TerminalField { id: alarmName; Layout.fillWidth: true; text: "Alarm"; Accessible.name: "Alarm name" }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text { text: "Hour (0–23)"; color: Theme.titanium; font.pixelSize: 14 }
                            SpinBox { id: hours; from: 0; to: 23; value: 7; editable: true; Layout.fillWidth: true; Accessible.name: "Alarm hour" }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text { text: "Minute"; color: Theme.titanium; font.pixelSize: 14 }
                            SpinBox { id: minutes; from: 0; to: 59; editable: true; Layout.fillWidth: true; Accessible.name: "Alarm minute" }
                        }
                        CheckBox { id: alarmEnabled; text: "Enabled"; checked: true; Accessible.name: "Alarm enabled" }
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
                            delegate: CheckBox {
                                required property string modelData
                                required property int index
                                text: modelData
                                checked: screen.selectedDays.includes(index)
                                Accessible.name: "Repeat on " + modelData
                                onClicked: screen.selectedDays = checked
                                    ? screen.selectedDays.concat([index])
                                    : screen.selectedDays.filter(d => d !== index)
                            }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.pixelSize: 14
                        color: Theme.titanium
                        text: "No repeat days: one-shot alarm. Time zone: " + (screen.core.clockState.timezone || "Core household time zone")
                    }
                    Item { Layout.fillHeight: true }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        TerminalButton {
                            Layout.fillWidth: true
                            text: screen.editingAlarm ? "Save alarm" : "Create alarm"
                            enabled: screen.core.connected && !screen.core.clockBusy
                            onClicked: {
                                screen.core.clockCommand("alarm_save", {
                                    id: screen.editingAlarm, label: alarmName.text.trim() || "Alarm",
                                    hour: hours.value, minute: minutes.value,
                                    days: screen.selectedDays, enabled: alarmEnabled.checked
                                })
                                screen.editingAlarm = ""
                            }
                        }
                        TerminalButton { text: "Reset"; onClicked: screen.edit(null) }
                    }
                }
            }
        }

        // TAB 3: PRECISION STOPWATCH
        RowLayout {
            visible: screen.tab === 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 24

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.58
                spacing: 24

                Item { Layout.fillHeight: true }

                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    font.family: Theme.display
                    font.pixelSize: Math.min(116, Math.max(64, screen.width / 9))
                    font.weight: Font.DemiBold
                    color: Theme.text
                    text: ClockPreferences.duration(Math.floor(screen.elapsed / 1000)) + "." + Math.floor(screen.elapsed % 1000 / 10).toString().padStart(2, "0")
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 20

                    Rectangle {
                        width: 132; height: 132; radius: 66
                        color: ClockPreferences.stopwatchRunning ? Theme.champagne : Theme.glacier
                        Text {
                            anchors.centerIn: parent
                            text: ClockPreferences.stopwatchRunning ? "Pause" : ClockPreferences.stopwatchBase ? "Resume" : "Start"
                            font.family: Theme.display
                            font.pixelSize: 24
                            font.weight: Font.DemiBold
                            color: Theme.darkInk
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                ClockPreferences.stopwatchRunning ? ClockPreferences.pauseStopwatch() : ClockPreferences.startStopwatch()
                                screen.elapsed = ClockPreferences.elapsed()
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: ClockPreferences.stopwatchRunning ? "Pause stopwatch" : "Start stopwatch"
                    }

                    Rectangle {
                        width: 112; height: 112; radius: 56
                        color: Theme.elevated
                        border.width: 1.5
                        border.color: ClockPreferences.stopwatchRunning ? Theme.glacier : Theme.border
                        opacity: ClockPreferences.stopwatchRunning ? 1.0 : 0.45
                        Text {
                            anchors.centerIn: parent
                            text: "Lap"
                            font.family: Theme.display
                            font.pixelSize: 22
                            color: Theme.text
                        }
                        MouseArea {
                            anchors.fill: parent
                            enabled: ClockPreferences.stopwatchRunning
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ClockPreferences.lap()
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Record lap"
                    }

                    Rectangle {
                        width: 112; height: 112; radius: 56
                        color: Theme.elevated
                        border.width: 1.5
                        border.color: Theme.border
                        Text {
                            anchors.centerIn: parent
                            text: "Reset"
                            font.family: Theme.display
                            font.pixelSize: 22
                            color: Theme.titanium
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { ClockPreferences.resetStopwatch(); screen.elapsed = 0 }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Reset stopwatch"
                    }
                }

                Item { Layout.fillHeight: true }
            }

            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: screen.width * 0.36
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 10

                    Text {
                        text: "Laps"
                        font.family: Theme.display
                        font.pixelSize: 22
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }

                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        ColumnLayout {
                            width: parent.width
                            spacing: 8
                            Repeater {
                                model: JSON.parse(ClockPreferences.lapsJson)
                                delegate: RowLayout {
                                    required property real modelData
                                    required property int index
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Lap " + (index + 1)
                                        font.family: Theme.sans
                                        font.pixelSize: 17
                                        color: Theme.titanium
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: ClockPreferences.duration(Math.floor(modelData / 1000)) + "." + Math.floor(modelData % 1000 / 10).toString().padStart(2, "0")
                                        font.family: Theme.display
                                        font.pixelSize: 20
                                        color: Theme.text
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
