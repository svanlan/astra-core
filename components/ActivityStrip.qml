pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// De-cluttered persistent top activity strip: prioritizes active household state
// (active timers, active intercom, active media, active CORTEX plan, SENTINEL status)
// over permanent utility buttons.
Rectangle {
    id: strip
    property string terminalName: VoiceController.core.terminalName || "ASTRA"
    property string profileLabel: VoiceController.core.adultBrowserEnabled ? "Adult" : "Family"
    property bool sentinelArmed: false
    property bool sentinelAlert: false
    property bool relayActive: false
    property var activeTimer: null
    property real serverNow: Date.now() / 1000
    property string nowPlayingTitle: ""
    property bool cortexActive: false
    property bool connected: VoiceController.core.connected

    signal openClock()
    signal openSentinel()
    signal openEntertainment()
    signal openRelay()
    signal openCortex()
    signal openSearch()

    implicitHeight: 48
    color: Theme.rail

    Rectangle {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        height: 1
        color: Theme.hairline
    }

    property date now: new Date()
    Timer {
        interval: 1000
        repeat: true
        running: strip.visible
        onTriggered: strip.now = new Date()
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 18
        spacing: 12

        // Left: Terminal identity + 1-touch live Clock
        RowLayout {
            spacing: 10
            Rectangle {
                width: 8; height: 8; radius: 4
                color: strip.connected ? Theme.glacier : Theme.critical
            }
            Text {
                text: strip.terminalName.toUpperCase()
                font.family: Theme.display
                font.pixelSize: 17
                font.weight: Font.DemiBold
                color: Theme.text
            }
            Rectangle {
                height: 22
                radius: 11
                implicitWidth: profTxt.implicitWidth + 14
                color: Theme.elevated
                Text {
                    id: profTxt
                    anchors.centerIn: parent
                    text: strip.profileLabel
                    font.family: Theme.sans
                    font.pixelSize: 12
                    color: Theme.titanium
                }
            }
            Rectangle {
                height: 34
                radius: 10
                implicitWidth: clockRow.implicitWidth + 16
                color: "transparent"
                RowLayout {
                    id: clockRow
                    anchors.centerIn: parent
                    spacing: 8
                    Text {
                        text: Qt.formatTime(strip.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm AP")
                        font.family: Theme.display
                        font.pixelSize: 18
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }
                    Text {
                        text: Qt.formatDate(strip.now, "ddd, MMM d")
                        font.family: Theme.sans
                        font.pixelSize: 15
                        color: Theme.titanium
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openClock()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Open Clock Studio"
            }
        }

        Item { Layout.fillWidth: true }

        // Right: Active-only household status pills (zero idle button clutter)
        RowLayout {
            spacing: 8

            // Active RELAY Intercom pill (only shown when live)
            Rectangle {
                visible: strip.relayActive
                height: 32
                radius: 16
                implicitWidth: relayLiveText.implicitWidth + 22
                color: Theme.accentFill
                border.width: 1
                border.color: Theme.champagne
                Text {
                    id: relayLiveText
                    anchors.centerIn: parent
                    text: "Intercom Live"
                    font.family: Theme.display
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    color: Theme.champagne
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openRelay()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Return to active RELAY intercom"
            }

            // Active Timer pill (only shown when a timer is running/due)
            Rectangle {
                visible: strip.activeTimer !== null
                height: 32
                radius: 16
                implicitWidth: timerPillText.implicitWidth + 22
                color: Theme.accentFill
                border.width: 1
                border.color: Theme.champagne
                Text {
                    id: timerPillText
                    anchors.centerIn: parent
                    font.family: Theme.display
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    color: Theme.champagne
                    text: {
                        if (!strip.activeTimer) return ""
                        const t = strip.activeTimer
                        const rem = t.state === "due" ? "Due"
                                  : ClockPreferences.duration(t.state === "paused" ? t.remaining : Math.max(0, t.due - strip.serverNow))
                        return (t.label || "Timer") + " · " + rem
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openClock()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Active timer: " + timerPillText.text
            }

            // Active CORTEX Plan pill (only shown when a plan is active)
            Rectangle {
                visible: strip.cortexActive
                height: 32
                radius: 16
                implicitWidth: cortexPillText.implicitWidth + 20
                color: Theme.elevated
                border.width: 1
                border.color: Theme.violet
                Text {
                    id: cortexPillText
                    anchors.centerIn: parent
                    text: "CORTEX Plan"
                    font.family: Theme.sans
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    color: Theme.violet
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openCortex()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Open active CORTEX plan"
            }

            // Active Now Playing pill (only shown when media is playing)
            Rectangle {
                visible: strip.nowPlayingTitle.length > 0
                height: 32
                radius: 16
                implicitWidth: Math.min(200, mediaPillText.implicitWidth + 22)
                color: Theme.elevated
                border.width: 1
                border.color: Theme.border
                Text {
                    id: mediaPillText
                    anchors.centerIn: parent
                    width: parent.width - 18
                    elide: Text.ElideRight
                    text: strip.nowPlayingTitle
                    font.family: Theme.sans
                    font.pixelSize: 14
                    color: Theme.text
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openEntertainment()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Now playing: " + strip.nowPlayingTitle
            }

            // SENTINEL status indicator (always visible when armed or alerting)
            Rectangle {
                visible: strip.sentinelArmed || strip.sentinelAlert
                height: 32
                radius: 16
                implicitWidth: sentinelRow.implicitWidth + 20
                color: strip.sentinelAlert ? "#3B1219" : Theme.elevated
                border.width: 1
                border.color: strip.sentinelAlert ? Theme.critical : Theme.glacier
                RowLayout {
                    id: sentinelRow
                    anchors.centerIn: parent
                    spacing: 7
                    Rectangle {
                        width: 8; height: 8; radius: 4
                        color: strip.sentinelAlert ? Theme.critical : Theme.glacier
                    }
                    Text {
                        text: strip.sentinelAlert ? "SENTINEL Alert" : "SENTINEL Armed"
                        font.family: Theme.sans
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        color: strip.sentinelAlert ? Theme.critical : Theme.text
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openSentinel()
                }
                Accessible.role: Accessible.Button
                Accessible.name: strip.sentinelAlert ? "SENTINEL Alert active" : "SENTINEL Armed"
            }
        }
    }
}
