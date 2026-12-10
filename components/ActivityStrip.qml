pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// Persistent top active-activity strip: terminal/room identity, 1-touch clock,
// live timer countdown pill, Now Playing pill, SENTINEL badge, audio output, search, RELAY.
Rectangle {
    id: strip
    property string terminalName: VoiceController.core.terminalName || "ASTRA"
    property string profileLabel: VoiceController.core.adultBrowserEnabled ? "Adult" : "Family"
    property bool sentinelArmed: false
    property bool sentinelAlert: false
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
    signal openAudioOutput()

    implicitHeight: 50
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

        // Left: Terminal identity + 1-touch Clock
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
                height: 24
                radius: 12
                implicitWidth: profTxt.implicitWidth + 16
                color: Theme.elevated
                Text {
                    id: profTxt
                    anchors.centerIn: parent
                    text: strip.profileLabel
                    font.family: Theme.sans
                    font.pixelSize: 13
                    color: Theme.titanium
                }
            }
            Rectangle {
                height: 34
                radius: 10
                implicitWidth: clockRow.implicitWidth + 18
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

        // Right: Persistent Active Activity Pills
        RowLayout {
            spacing: 8

            // Active Timer pill (Champagne)
            Rectangle {
                visible: strip.activeTimer !== null
                height: 34
                radius: 17
                implicitWidth: timerPillText.implicitWidth + 24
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

            // Active CORTEX Plan pill (Violet)
            Rectangle {
                visible: strip.cortexActive
                height: 34
                radius: 17
                implicitWidth: cortexPillText.implicitWidth + 22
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

            // Now Playing pill
            Rectangle {
                visible: strip.nowPlayingTitle.length > 0
                height: 34
                radius: 17
                implicitWidth: Math.min(200, mediaPillText.implicitWidth + 24)
                color: Theme.elevated
                border.width: 1
                border.color: Theme.border
                Text {
                    id: mediaPillText
                    anchors.centerIn: parent
                    width: parent.width - 20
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

            // SENTINEL indicator pill
            Rectangle {
                height: 34
                radius: 17
                implicitWidth: sentinelRow.implicitWidth + 22
                color: strip.sentinelAlert ? "#3B1219" : Theme.elevated
                border.width: 1
                border.color: strip.sentinelAlert ? Theme.critical : strip.sentinelArmed ? Theme.glacier : Theme.border
                RowLayout {
                    id: sentinelRow
                    anchors.centerIn: parent
                    spacing: 7
                    Rectangle {
                        width: 8; height: 8; radius: 4
                        color: strip.sentinelAlert ? Theme.critical : strip.sentinelArmed ? Theme.glacier : Theme.titanium
                    }
                    Text {
                        text: strip.sentinelAlert ? "SENTINEL Alert" : strip.sentinelArmed ? "SENTINEL Armed" : "SENTINEL"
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
                Accessible.name: strip.sentinelArmed ? "SENTINEL Armed, open cameras" : "Open SENTINEL cameras"
            }

            // 1-touch RELAY Intercom pill
            Rectangle {
                height: 34
                radius: 17
                implicitWidth: relayLabel.implicitWidth + 24
                color: Theme.elevated
                border.width: 1
                border.color: Theme.champagne
                Text {
                    id: relayLabel
                    anchors.centerIn: parent
                    text: "Intercom"
                    font.family: Theme.sans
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
                Accessible.name: "Open RELAY Intercom"
            }

            // 1-touch Search pill
            Rectangle {
                width: 36; height: 34; radius: 17
                color: Theme.elevated
                border.width: 1; border.color: Theme.border
                Glyph { anchors.centerIn: parent; name: "search"; width: 16; height: 16; ink: Theme.titanium }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.openSearch()
                }
                Accessible.role: Accessible.Button
                Accessible.name: "Global search"
            }
        }
    }
}
