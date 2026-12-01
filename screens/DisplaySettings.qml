pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Panel {
    id: panel
    required property var prefs
    signal startClock()
    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.gap
        RowLayout {
            TerminalButton { objectName: "startClockMode"; text: "Start Clock Mode Now"; onClicked: panel.startClock() }
            TerminalButton {
                text: "Restore display defaults"; subtle: true
                onClicked: {
                    const p=panel.prefs
                    p.adaptive=true; p.normalBrightness=65; p.awake=true; p.minutes=30
                    p.clockBrightness=5; p.extraDim=false; p.retention=true; p.lowBattery=true; p.showBattery=true
                    p.lowBatteryThreshold=15; p.nightSchedule=false; p.nightStartHour=22; p.nightEndHour=7; p.clockShowDate=true
                }
            }
        }
        TerminalText {
            Layout.fillWidth: true
            micro: true
            color: Theme.cyan
            text: "Hardware  /  " + (tabletStatus.batteryPercent >= 0 ? ("Battery " + tabletStatus.batteryPercent + "%" + (tabletStatus.charging ? " (charging)" : "")) : "Battery N/A")
                + "  ·  Thermal level " + tabletStatus.thermalStatus
        }
        ToggleRow { Layout.fillWidth: true; text: "Use Android adaptive brightness"; checked: panel.prefs.adaptive; onToggled: panel.prefs.adaptive = checked }
        TerminalText { text: "Normal brightness · " + panel.prefs.normalBrightness + "%" }
        TerminalSlider {
            Layout.fillWidth: true; enabled: !panel.prefs.adaptive
            from: 1; to: 100; stepSize: 1; value: panel.prefs.normalBrightness
            Accessible.name: "Normal brightness"
            onMoved: panel.prefs.normalBrightness = value
        }
        ToggleRow { Layout.fillWidth: true; text: "Keep screen awake in ASTRA"; checked: panel.prefs.awake; onToggled: panel.prefs.awake = checked }
        TerminalText { text: "Automatic Clock Mode" }
        TerminalSelect {
            readonly property var minutes: [0, 1, 5, 10, 15, 30, 60]
            Layout.fillWidth: true; model: ["Off", "1 minute", "5 minutes", "10 minutes", "15 minutes", "30 minutes", "60 minutes"]
            currentIndex: minutes.indexOf(panel.prefs.minutes)
            Accessible.name: "Clock Mode inactivity timeout"
            onActivated: index => panel.prefs.minutes = minutes[index]
        }
        TerminalText { text: "Clock brightness · " + panel.prefs.clockBrightness + "%" }
        TerminalSlider {
            Layout.fillWidth: true; from: 1; to: 100; stepSize: 1; value: panel.prefs.clockBrightness
            Accessible.name: "Clock brightness"
            onMoved: panel.prefs.clockBrightness = value
        }
        ToggleRow { Layout.fillWidth: true; text: "Extra night dimming"; checked: panel.prefs.extraDim; onToggled: panel.prefs.extraDim = checked }
        ToggleRow { Layout.fillWidth: true; text: "Scheduled night dim cap (35% max)"; checked: panel.prefs.nightSchedule; onToggled: panel.prefs.nightSchedule = checked }
        TerminalSelect {
            Layout.fillWidth: true
            visible: panel.prefs.nightSchedule
            readonly property var windows: [[21, 6], [22, 7], [23, 7], [22, 8]]
            model: ["21:00 – 06:00", "22:00 – 07:00", "23:00 – 07:00", "22:00 – 08:00"]
            currentIndex: Math.max(0, windows.findIndex(w => w[0] === panel.prefs.nightStartHour && w[1] === panel.prefs.nightEndHour))
            Accessible.name: "Night schedule window"
            onActivated: index => {
                panel.prefs.nightStartHour = windows[index][0]
                panel.prefs.nightEndHour = windows[index][1]
            }
        }
        ToggleRow { Layout.fillWidth: true; text: "Screen retention protection"; checked: panel.prefs.retention; onToggled: panel.prefs.retention = checked }
        ToggleRow { Layout.fillWidth: true; text: "Dim on low battery"; checked: panel.prefs.lowBattery; onToggled: panel.prefs.lowBattery = checked }
        TerminalSelect {
            Layout.fillWidth: true
            visible: panel.prefs.lowBattery
            readonly property var levels: [10, 15, 20, 25]
            model: ["Low battery threshold · 10%", "Low battery threshold · 15%", "Low battery threshold · 20%", "Low battery threshold · 25%"]
            currentIndex: Math.max(0, levels.indexOf(panel.prefs.lowBatteryThreshold))
            Accessible.name: "Low battery threshold"
            onActivated: index => panel.prefs.lowBatteryThreshold = levels[index]
        }
        ToggleRow { Layout.fillWidth: true; text: "Show battery in Clock Mode"; checked: panel.prefs.showBattery; onToggled: panel.prefs.showBattery = checked }
        ToggleRow { Layout.fillWidth: true; text: "Show date in Clock Mode"; checked: panel.prefs.clockShowDate; onToggled: panel.prefs.clockShowDate = checked }
    }
}
