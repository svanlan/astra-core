pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Top Status Bar
// Exact layout:
//   LEFT:   Terminal name · Profile type · Microphone toggle · ASTRA-CORE health indicator (Green/Yellow/Red + accessible label)
//   CENTER: Integrated ASTRA interaction surface (on non-Home screens when active) + transient timer/SENTINEL alerts
//   RIGHT:  Authoritative 12/24-hour Clock (taps → Clock Studio)
Rectangle {
    id: strip
    property string terminalName: VoiceController.core.terminalName || "ASTRA"
    property string profileLabel: VoiceController.core.adultBrowserEnabled ? "Adult" : "Family"
    property bool sentinelArmed: false
    property bool sentinelAlert: false
    property bool sentinelWarning: false
    property string sentinelStatus: ""
    property bool relayActive: false
    property var activeTimer: null
    property real serverNow: Date.now() / 1000
    property string nowPlayingTitle: ""
    property bool cortexActive: false
    property bool connected: VoiceController.core.connected
    property bool onHomeScreen: false

    signal openClock()
    signal openSentinel()
    signal openEntertainment()
    signal openRelay()
    signal openCortex()
    signal openSearch()
    signal openAstra()
    signal openSettings()

    implicitHeight: 50
    color: Theme.chromeBg

    Rectangle {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        height: 1
        color: Qt.rgba(1, 1, 1, 0.08)
    }

    property date now: new Date()
    Timer {
        interval: 1000
        repeat: true
        running: strip.visible
        onTriggered: strip.now = new Date()
    }

    readonly property bool astraActive: VoiceController.recording || VoiceController.busy || VoiceController.stateLabel === "SPEAKING" || VoiceController.handsFreeInteraction
    readonly property string coreHealthState: {
        if (!strip.connected) return "disconnected"
        const status = String(VoiceController.core.connectionStatus || "").toLowerCase()
        if (status.indexOf("reconnect") >= 0 || status.indexOf("degrad") >= 0) return "degraded"
        return "connected"
    }
    readonly property color coreHealthColor: coreHealthState === "connected" ? Theme.success
                                           : coreHealthState === "degraded" ? Theme.warning
                                           : Theme.critical
    readonly property string coreHealthLabel: coreHealthState === "connected" ? "ASTRA-CORE Connected"
                                            : coreHealthState === "degraded" ? "ASTRA-CORE Reconnecting"
                                            : "ASTRA-CORE Offline"

    function formatRemaining(t) {
        if (!t) return ""
        const rem = Math.max(0, Math.round(Number(t.remaining || (t.due ? (t.due - strip.serverNow) : 0))))
        const m = Math.floor(rem / 60)
        const s = rem % 60
        return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0")
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 18
        spacing: 12

        // ==================== LEFT: Terminal · Profile · Mic Toggle · Core Health ====================
        RowLayout {
            spacing: 10

            Text {
                text: strip.terminalName.toUpperCase()
                font.family: Theme.display
                font.pixelSize: 16
                font.weight: Font.DemiBold
                font.letterSpacing: 1.4
                color: Theme.text
            }

            Rectangle {
                implicitHeight: 24
                implicitWidth: profTxt.implicitWidth + 14
                radius: 12
                color: Qt.rgba(1, 1, 1, 0.06)
                border.color: Qt.rgba(1, 1, 1, 0.12)
                Text {
                    id: profTxt
                    anchors.centerIn: parent
                    text: strip.profileLabel
                    font.family: Theme.sans
                    font.pixelSize: 11
                    font.weight: Font.Medium
                    color: Theme.titanium
                }
            }

            // Microphone toggle (Hands-free / Push-to-talk)
            Rectangle {
                id: micPill
                readonly property bool micOn: VoiceController.handsFree.enabled || VoiceController.recording
                implicitHeight: 30
                implicitWidth: micRow.implicitWidth + 16
                radius: 15
                color: VoiceController.recording ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.24)
                     : micOn ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                     : Qt.rgba(1, 1, 1, 0.05)
                border.width: 1
                border.color: VoiceController.recording ? Theme.accent
                            : micOn ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.45)
                            : Qt.rgba(1, 1, 1, 0.12)
                RowLayout {
                    id: micRow
                    anchors.centerIn: parent
                    spacing: 5
                    Glyph { width: 14; height: 14; name: "voice"; ink: VoiceController.recording ? Theme.accent : micPill.micOn ? Theme.cyan : Theme.muted }
                    Text {
                        text: VoiceController.recording ? "Live" : micPill.micOn ? "Mic On" : "Mic Off"
                        font.family: Theme.sans
                        font.pixelSize: 11
                        font.weight: Font.Medium
                        color: VoiceController.recording ? Theme.accent : micPill.micOn ? Theme.cyan : Theme.muted
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: VoiceController.handsFree.enabled = !VoiceController.handsFree.enabled
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Microphone " + (micOn ? "enabled, tap to mute wake listening" : "disabled, tap to enable wake listening")
            }

            // ASTRA-CORE connectivity indicator (Green / Yellow / Red + accessible label)
            RowLayout {
                spacing: 6
                Rectangle {
                    width: 9; height: 9; radius: 5
                    color: strip.coreHealthColor
                }
                Text {
                    text: strip.coreHealthState === "connected" ? "CORE" : strip.coreHealthState === "degraded" ? "SYNC" : "OFFLINE"
                    font.family: Theme.sans
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.0
                    color: strip.coreHealthColor
                }
                Accessible.role: Accessible.StaticText
                Accessible.name: strip.coreHealthLabel
            }
        }

        // ==================== CENTER: Integrated ASTRA Interaction + Transient Status ====================
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // Integrated ASTRA interaction pill when user is on another screen
            Rectangle {
                visible: !strip.onHomeScreen && strip.astraActive
                anchors.centerIn: parent
                width: Math.min(parent.width - 16, 520)
                height: 36
                radius: 18
                color: "#0E1A2A"
                border.width: 1.5
                border.color: VoiceController.recording ? Theme.accent : Theme.cyan

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12; anchors.rightMargin: 8
                    spacing: 10
                    AstraOrb { compact: true; implicitWidth: 24; implicitHeight: 24; stateName: VoiceController.recording ? "listening" : VoiceController.busy ? "reasoning" : "speaking" }
                    Text {
                        Layout.fillWidth: true
                        text: VoiceController.recording ? ("Listening… " + (VoiceController.recognizedCommand || ""))
                            : VoiceController.busy ? (VoiceController.message || "ASTRA is thinking…")
                            : (VoiceController.history.length > 0 ? (VoiceController.history[VoiceController.history.length - 1].response || "ASTRA Speaking") : "ASTRA")
                        font.family: Theme.sans; font.pixelSize: 13; color: Theme.text
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        implicitWidth: 52; implicitHeight: 24; radius: 12
                        color: Qt.rgba(Theme.critical.r, Theme.critical.g, Theme.critical.b, 0.18)
                        border.color: Theme.critical
                        Text { anchors.centerIn: parent; text: "Stop"; font.pixelSize: 11; font.weight: Font.DemiBold; color: Theme.text }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: VoiceController.cancel() }
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    anchors.rightMargin: 64
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openAstra()
                }
            }

            // Transient active timer & SENTINEL badges (when ASTRA center pill is not active)
            RowLayout {
                visible: !(!strip.onHomeScreen && strip.astraActive)
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                Rectangle {
                    visible: strip.relayActive
                    implicitHeight: 28; implicitWidth: relRow.implicitWidth + 18; radius: 14
                    color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22)
                    border.color: Theme.cyan
                    RowLayout {
                        id: relRow; anchors.centerIn: parent; spacing: 6
                        Rectangle { width: 7; height: 7; radius: 4; color: Theme.cyan }
                        Text { text: "RELAY Active"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.text }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: strip.openRelay() }
                }

                Rectangle {
                    visible: strip.activeTimer !== null && strip.activeTimer !== undefined
                    implicitHeight: 28; implicitWidth: timTxt.implicitWidth + 20; radius: 14
                    color: Qt.rgba(Theme.champagne.r, Theme.champagne.g, Theme.champagne.b, 0.16)
                    border.color: Theme.champagne
                    Text {
                        id: timTxt; anchors.centerIn: parent
                        text: (strip.activeTimer?.label || "Timer") + " · " + strip.formatRemaining(strip.activeTimer)
                        font.family: Theme.mono; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.champagne
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: strip.openClock() }
                }

                Rectangle {
                    visible: strip.sentinelArmed || strip.sentinelAlert || strip.sentinelWarning
                    implicitHeight: 28; implicitWidth: senRow.implicitWidth + 18; radius: 14
                    color: strip.sentinelAlert ? Qt.rgba(Theme.critical.r, Theme.critical.g, Theme.critical.b, 0.24)
                         : strip.sentinelWarning ? Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.20)
                         : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.12)
                    border.color: strip.sentinelAlert ? Theme.critical
                                : strip.sentinelWarning ? Theme.warning
                                : Theme.cyan
                    RowLayout {
                        id: senRow; anchors.centerIn: parent; spacing: 6
                        Rectangle {
                            width: 7; height: 7; radius: 4
                            color: strip.sentinelAlert ? Theme.critical : strip.sentinelWarning ? Theme.warning : Theme.cyan
                        }
                        Text {
                            text: strip.sentinelAlert ? "SENTINEL Alert"
                                : strip.sentinelWarning ? ("SENTINEL · " + (strip.sentinelStatus || "Reconnecting"))
                                : "SENTINEL Armed"
                            font.pixelSize: 12; font.weight: Font.DemiBold
                            color: strip.sentinelWarning && !strip.sentinelAlert ? Theme.warning : Theme.text
                        }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: strip.openSentinel() }
                }
            }
        }

        // ==================== RIGHT: Authoritative 12/24-hour Clock + Instant Settings ====================
        RowLayout {
            spacing: 12

            Text {
                text: ClockPreferences.formatTime(strip.now, false, true)
                font.family: Theme.display
                font.pixelSize: 18
                font.weight: Font.DemiBold
                color: Theme.text
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openClock()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Current time " + text + ", open Clock Studio"
            }

            Rectangle {
                id: topSettingsBtn
                width: 34; height: 34; radius: 17
                color: topSettingsTap.pressed
                       ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24)
                       : Qt.rgba(1, 1, 1, 0.06)
                border.width: 1
                border.color: topSettingsTap.pressed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                Glyph {
                    anchors.centerIn: parent
                    width: 17; height: 17
                    name: "settings"
                    ink: topSettingsTap.pressed ? Theme.cyan : Theme.titanium
                }
                MouseArea {
                    id: topSettingsTap
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openSettings()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Open Settings"
            }
        }
    }
}
