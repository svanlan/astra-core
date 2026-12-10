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

        // Prominent Ambient Screensaver launch + restore defaults
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            TerminalButton {
                objectName: "startClockMode"
                primary: true
                glyphName: "clock"
                text: "Start Screensaver Now"
                onClicked: panel.startClock()
            }
            TerminalButton {
                text: "Restore Defaults"
                subtle: true
                onClicked: {
                    const p = panel.prefs
                    p.adaptive = true; p.normalBrightness = 65; p.awake = true; p.minutes = 30
                    p.clockBrightness = 5; p.extraDim = false; p.retention = true; p.lowBattery = true; p.showBattery = true
                    p.lowBatteryThreshold = 15; p.nightSchedule = false; p.nightStartHour = 22; p.nightEndHour = 7; p.clockShowDate = true
                    Theme.ambientTheme = "atomic"
                    Theme.ambientRotationMinutes = 0
                    Theme.ambientShowSeconds = false
                    Theme.ambientShowContext = true
                }
            }
            Item { Layout.fillWidth: true }
        }

        TerminalText {
            Layout.fillWidth: true
            micro: true
            color: Theme.cyan
            text: "Hardware  /  " + (typeof tabletStatus !== "undefined" && tabletStatus.batteryPercent >= 0
                ? ("Battery " + tabletStatus.batteryPercent + "%" + (tabletStatus.charging ? " (charging)" : ""))
                : "Battery N/A")
                + "  ·  Thermal level " + (typeof tabletStatus !== "undefined" ? tabletStatus.thermalStatus : "—")
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        // Ambient Screensaver Artwork & Style
        TerminalText { text: "AMBIENT SCREENSAVER ARTWORK & CLOCK STYLE"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: Theme.ambientThemes
                delegate: TerminalButton {
                    required property var modelData
                    objectName: "displayAmbientTheme_" + modelData.key
                    text: modelData.label
                    selected: Theme.ambientTheme === modelData.key
                    onClicked: Theme.ambientTheme = modelData.key
                }
            }
        }

        TerminalText { text: "Automatic Screensaver (Inactivity Timeout)" }
        TerminalSelect {
            readonly property var minutes: [0, 1, 5, 10, 15, 30, 60]
            Layout.fillWidth: true
            model: ["Off (Manual only)", "1 minute", "5 minutes", "10 minutes", "15 minutes", "30 minutes", "60 minutes"]
            currentIndex: Math.max(0, minutes.indexOf(panel.prefs.minutes))
            Accessible.name: "Ambient screensaver inactivity timeout"
            onActivated: index => panel.prefs.minutes = minutes[index]
        }

        TerminalText { text: "Artwork Rotation Interval" }
        TerminalSelect {
            readonly property var rotMins: [0, 15, 30, 60]
            Layout.fillWidth: true
            model: ["Off (Fixed artwork)", "Every 15 minutes", "Every 30 minutes", "Every hour"]
            currentIndex: Math.max(0, rotMins.indexOf(Theme.ambientRotationMinutes))
            Accessible.name: "Ambient artwork rotation interval"
            onActivated: index => Theme.ambientRotationMinutes = rotMins[index]
        }

        ToggleRow { Layout.fillWidth: true; text: "Show date in Ambient Clock"; checked: panel.prefs.clockShowDate; onToggled: panel.prefs.clockShowDate = checked }
        ToggleRow { Layout.fillWidth: true; text: "Show seconds in Ambient Clock"; checked: Theme.ambientShowSeconds; onToggled: Theme.ambientShowSeconds = checked }
        ToggleRow { Layout.fillWidth: true; text: "Show timers, SENTINEL & contextual status"; checked: Theme.ambientShowContext; onToggled: Theme.ambientShowContext = checked }
        ToggleRow { Layout.fillWidth: true; text: "Show battery in Ambient Clock"; checked: panel.prefs.showBattery; onToggled: panel.prefs.showBattery = checked }
        ToggleRow { Layout.fillWidth: true; text: "Burn-in / screen retention protection"; checked: panel.prefs.retention; onToggled: panel.prefs.retention = checked }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        // Display & Brightness Controls (100% build-100 parity preserved)
        TerminalText { text: "DISPLAY BRIGHTNESS & NIGHT DIMMING"; font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.muted }
        ToggleRow { Layout.fillWidth: true; text: "Use Android adaptive brightness"; checked: panel.prefs.adaptive; onToggled: panel.prefs.adaptive = checked }
        TerminalText { text: "Normal brightness · " + panel.prefs.normalBrightness + "%" }
        TerminalSlider {
            Layout.fillWidth: true
            enabled: !panel.prefs.adaptive
            from: 1; to: 100; stepSize: 1; value: panel.prefs.normalBrightness
            Accessible.name: "Normal brightness"
            onMoved: panel.prefs.normalBrightness = Math.round(value)
        }
        ToggleRow { Layout.fillWidth: true; text: "Keep screen awake in ASTRA"; checked: panel.prefs.awake; onToggled: panel.prefs.awake = checked }
        TerminalText { text: "Ambient Clock brightness · " + panel.prefs.clockBrightness + "%" }
        TerminalSlider {
            Layout.fillWidth: true
            from: 1; to: 100; stepSize: 1; value: panel.prefs.clockBrightness
            Accessible.name: "Ambient clock brightness"
            onMoved: panel.prefs.clockBrightness = Math.round(value)
        }
        ToggleRow { Layout.fillWidth: true; text: "Extra night dimming"; checked: panel.prefs.extraDim; onToggled: panel.prefs.extraDim = checked }
        ToggleRow { Layout.fillWidth: true; text: "Scheduled night dim cap (35% max)"; checked: panel.prefs.nightSchedule; onToggled: panel.prefs.nightSchedule = checked }
        TerminalSelect {
            Layout.fillWidth: true
            visible: panel.prefs.nightSchedule
            readonly property var windows: [[21, 6], [22, 7], [23, 7], [22, 8]]
            model: ["9:00 PM – 6:00 AM", "10:00 PM – 7:00 AM", "11:00 PM – 7:00 AM", "10:00 PM – 8:00 AM"]
            currentIndex: Math.max(0, windows.findIndex(w => w[0] === panel.prefs.nightStartHour && w[1] === panel.prefs.nightEndHour))
            Accessible.name: "Night schedule window"
            onActivated: index => {
                panel.prefs.nightStartHour = windows[index][0]
                panel.prefs.nightEndHour = windows[index][1]
            }
        }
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
    }
}
