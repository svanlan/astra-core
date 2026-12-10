pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Adaptive Home
// Continuous asymmetric 2-column composition (no generic rectangular dashboard grid):
// Left 60%: Featured SENTINEL camera preview + active room lighting dimmer ribbon + pinned favorites
// Right 40%: Prominent ASTRA visual identity + functional prompt chips + contextual adaptive card
Item {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool watchingHome: true

    signal navigate(string section)
    signal expandRequested
    signal editRequested

    readonly property var areas: core.home?.areas || []
    readonly property var lights: core.home?.lights || []
    readonly property var activeTimers: core.timers || []
    readonly property string nowPlaying: media.current?.title || ""
    readonly property string astraState: assistant.recording ? "listening"
                                       : assistant.speaking ? "speaking"
                                       : assistant.busy ? "reasoning"
                                       : "idle"

    Component.onCompleted: {
        if (core.watchHome) core.watchHome(true)
        if (core.connected) {
            if (core.refreshHome) core.refreshHome()
            if (core.refreshCameras) core.refreshCameras()
            if (core.refreshClock) core.refreshClock()
        }
    }
    Component.onDestruction: if (core.watchHome) core.watchHome(false)

    Rectangle {
        anchors.fill: parent
        color: Theme.obsidian
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 18

        // LEFT 60%: Featured SENTINEL Camera + Relevant Room Lighting + Pinned Favorites
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.59
            spacing: 14

            // Featured Live Camera / SENTINEL Surface
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 240
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: core.cameraMonitoring ? Theme.glacier : Theme.hairline
                clip: true

                FeaturedWidget {
                    anchors.fill: parent
                    anchors.margins: 6
                    core: screen.core
                    media: screen.media
                    assistant: screen.assistant
                    compact: false
                    onNavigate: section => screen.navigate(section)
                    onExpandRequested: screen.expandRequested()
                }
            }

            // Relevant Room Lighting Dimmer Ribbon
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 112
                radius: Theme.radius
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12

                    ColumnLayout {
                        spacing: 2
                        Layout.preferredWidth: 148
                        Text {
                            text: "ROOM LIGHTS"
                            font.family: Theme.sans
                            font.pixelSize: 13
                            font.letterSpacing: 1.4
                            color: Theme.titanium
                        }
                        Text {
                            readonly property int onCount: screen.lights.filter(l => l.on).length
                            text: screen.lights.length > 0 ? (onCount + " of " + screen.lights.length + " on") : "Lighting"
                            font.family: Theme.display
                            font.pixelSize: 21
                            font.weight: Font.DemiBold
                            color: Theme.text
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Repeater {
                            model: screen.areas.slice(0, 3)
                            delegate: Rectangle {
                                id: roomPill
                                required property var modelData
                                readonly property bool isOn: (modelData.on_count || 0) > 0
                                Layout.fillWidth: true
                                height: 68
                                radius: 14
                                color: isOn ? Theme.accentFill : Theme.elevated
                                border.width: 1
                                border.color: isOn ? Theme.champagne : Theme.border

                                ColumnLayout {
                                    anchors.centerIn: parent
                                    width: parent.width - 16
                                    spacing: 2
                                    Text {
                                        text: roomPill.modelData.name || "Room"
                                        font.family: Theme.display
                                        font.pixelSize: 17
                                        font.weight: Font.DemiBold
                                        color: Theme.text
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                    Text {
                                        text: roomPill.isOn ? "On" : "Off"
                                        font.family: Theme.sans
                                        font.pixelSize: 13
                                        color: roomPill.isOn ? Theme.champagne : Theme.titanium
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: screen.core.controlLight({ area: roomPill.modelData.id, on: !roomPill.isOn })
                                }

                                Accessible.role: Accessible.Button
                                Accessible.name: (roomPill.modelData.name || "Room") + " lights, " + (roomPill.isOn ? "on" : "off")
                            }
                        }

                        // Pinned quick jump to full Environment rooms
                        Rectangle {
                            width: 112
                            height: 68
                            radius: 14
                            color: Theme.elevated
                            border.width: 1
                            border.color: Theme.border
                            Text {
                                anchors.centerIn: parent
                                text: "All Rooms"
                                font.family: Theme.display
                                font.pixelSize: 17
                                font.weight: Font.DemiBold
                                color: Theme.glacier
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: screen.navigate("lighting")
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: "Open all rooms and lights"
                        }
                    }
                }
            }

            // Pinned Household Favorites (1-touch)
            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Repeater {
                    model: [
                        { label: "Clock Studio", route: "clock", accent: Theme.champagne },
                        { label: "Agenda", route: "agenda", accent: Theme.glacier },
                        { label: "Cinema", route: "cinema", accent: Theme.violet },
                        { label: "Music", route: "audio", accent: Theme.champagne }
                    ]
                    delegate: Rectangle {
                        id: favBtn
                        required property var modelData
                        Layout.fillWidth: true
                        height: 56
                        radius: 14
                        color: Theme.midnight
                        border.width: 1
                        border.color: favArea.pressed ? favBtn.modelData.accent : Theme.hairline

                        Text {
                            anchors.centerIn: parent
                            text: favBtn.modelData.label
                            font.family: Theme.display
                            font.pixelSize: 18
                            font.weight: Font.DemiBold
                            color: Theme.text
                        }

                        MouseArea {
                            id: favArea
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: screen.navigate(favBtn.modelData.route)
                        }

                        Accessible.role: Accessible.Button
                        Accessible.name: "Open " + favBtn.modelData.label
                    }
                }
            }
        }

        // RIGHT 40%: Prominent ASTRA Presence + Prompt Chips + Contextual Adaptive Card
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.39
            spacing: 14

            // Prominent ASTRA Presence Card
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 240
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: Theme.hairline

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 16

                        AstraOrb {
                            id: homeOrb
                            stateName: screen.astraState
                            implicitWidth: 84
                            implicitHeight: 84
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                text: "ASTRA"
                                font.family: Theme.display
                                font.pixelSize: 28
                                font.weight: Font.DemiBold
                                color: Theme.text
                            }
                            Text {
                                text: screen.assistant.stateLabel || homeOrb.statusText
                                font.family: Theme.sans
                                font.pixelSize: 16
                                color: Theme.glacier
                            }
                        }
                    }

                    // Functional 1-touch action chips (no slogans)
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8

                        Repeater {
                            model: [
                                { label: "Ask ASTRA", action: "voice" },
                                { label: "Start 10m timer", action: "timer10" },
                                { label: "Lights off", action: "lightsOff" },
                                { label: "Cameras", action: "cameras" }
                            ]
                            delegate: Rectangle {
                                id: chip
                                required property var modelData
                                height: 44
                                radius: 22
                                implicitWidth: chipTxt.implicitWidth + 28
                                color: Theme.elevated
                                border.width: 1
                                border.color: Theme.border

                                Text {
                                    id: chipTxt
                                    anchors.centerIn: parent
                                    text: chip.modelData.label
                                    font.family: Theme.sans
                                    font.pixelSize: 15
                                    font.weight: Font.Medium
                                    color: Theme.text
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (chip.modelData.action === "voice") screen.navigate("voice")
                                        else if (chip.modelData.action === "cameras") screen.navigate("cameras")
                                        else if (chip.modelData.action === "timer10") screen.core.clockCommand("timer_create", { label: "Timer", seconds: 600 })
                                        else if (chip.modelData.action === "lightsOff") screen.core.controlLight({ all: true, on: false })
                                    }
                                }

                                Accessible.role: Accessible.Button
                                Accessible.name: chip.modelData.label
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 54
                        radius: 27
                        color: Theme.elevated
                        border.width: 1
                        border.color: Theme.violet

                        Text {
                            anchors.centerIn: parent
                            text: "Open ASTRA Conversation & CORTEX"
                            font.family: Theme.display
                            font.pixelSize: 18
                            font.weight: Font.DemiBold
                            color: Theme.text
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: screen.navigate("voice")
                        }

                        Accessible.role: Accessible.Button
                        Accessible.name: "Open ASTRA Conversation and CORTEX"
                    }
                }
            }

            // Contextual Adaptive Slot (Active Timer -> Now Playing -> Daily Agenda)
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 168
                radius: Theme.radiusLg
                color: Theme.midnight
                border.width: 1
                border.color: screen.activeTimers.length > 0 ? Theme.champagne : Theme.hairline

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 8

                    Text {
                        text: screen.activeTimers.length > 0 ? "ACTIVE TIMER"
                            : screen.nowPlaying.length > 0 ? "NOW PLAYING"
                            : "HOUSEHOLD BRIEFING"
                        font.family: Theme.sans
                        font.pixelSize: 13
                        font.letterSpacing: 1.4
                        color: screen.activeTimers.length > 0 ? Theme.champagne : Theme.glacier
                    }

                    Text {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        font.family: Theme.display
                        font.pixelSize: 24
                        font.weight: Font.DemiBold
                        color: Theme.text
                        text: {
                            if (screen.activeTimers.length > 0) {
                                const t = screen.activeTimers[0]
                                return (t.label || "Timer") + " · " + (t.state === "due" ? "Complete" : ClockPreferences.duration(t.state === "paused" ? t.remaining : Math.max(0, t.due - (Date.now() / 1000 + (screen.core.clockState?.client_offset || 0)))))
                            }
                            if (screen.nowPlaying.length > 0) return screen.nowPlaying
                            return Qt.formatDate(new Date(), "dddd, MMMM d")
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        font.family: Theme.sans
                        font.pixelSize: 15
                        color: Theme.titanium
                        text: screen.activeTimers.length > 0
                              ? "Shared timer active across household terminals. Tap to manage in Clock Studio."
                              : screen.nowPlaying.length > 0
                                ? "Tap to open full playback controls."
                                : "Open Agenda for Central Primary School updates and household schedule."
                    }

                    Item { Layout.fillHeight: true }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: screen.navigate(screen.activeTimers.length > 0 ? "clock"
                                             : screen.nowPlaying.length > 0 ? (screen.media.current?.engine === "music" ? "audio" : "cinema")
                                             : "agenda")
                }

                Accessible.role: Accessible.Button
                Accessible.name: screen.activeTimers.length > 0 ? "Open active timer in Clock Studio"
                               : screen.nowPlaying.length > 0 ? "Open Now Playing"
                               : "Open Household Agenda"
            }
        }
    }
}
