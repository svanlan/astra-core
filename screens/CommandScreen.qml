pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — 2051 Cinematic Adaptive Home
// Continuous atmospheric surface: zero generic rectangular boxes, zero duplicated info,
// prominent animated ASTRA centerpiece, across-the-room legibility, graceful fallback.
Item {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool watchingHome: true

    signal navigate(string section)
    signal expandRequested
    signal editRequested

    property date now: new Date()
    Timer { interval: 1000; repeat: true; running: screen.visible; onTriggered: screen.now = new Date() }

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

    // Continuous atmospheric backdrop with subtle radial intelligence aura
    Canvas {
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return

            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, "#050910")
            bg.addColorStop(0.5, "#080F1A")
            bg.addColorStop(1.0, "#0B1524")
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            // Soft Neural Violet / Glacier aura behind ASTRA presence (left-center)
            const ox = w * 0.28, oy = h * 0.40, r = Math.min(w, h) * 0.52
            const aura = ctx.createRadialGradient(ox, oy, 10, ox, oy, r)
            aura.addColorStop(0.0, "rgba(168,153,237,0.18)")
            aura.addColorStop(0.45, "rgba(128,222,244,0.08)")
            aura.addColorStop(1.0, "rgba(5,9,16,0.0)")
            ctx.fillStyle = aura
            ctx.fillRect(0, 0, w, h)

            // Subtle architectural horizon line
            ctx.strokeStyle = "rgba(181,197,210,0.08)"
            ctx.lineWidth = 1
            ctx.beginPath()
            ctx.moveTo(w * 0.54, h * 0.08)
            ctx.lineTo(w * 0.54, h * 0.92)
            ctx.stroke()
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Math.round(parent.width * 0.045)
        anchors.rightMargin: Math.round(parent.width * 0.045)
        anchors.topMargin: Math.round(parent.height * 0.05)
        anchors.bottomMargin: Math.round(parent.height * 0.04)
        spacing: Math.round(parent.width * 0.06)

        // LEFT 52%: PROMINENT ASTRA INTELLIGENCE FOCAL STAGE + ACROSS-THE-ROOM TIME
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.48
            spacing: 18

            Item { Layout.fillHeight: true; Layout.maximumHeight: 24 }

            // Across-the-room readable time & date
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: Qt.formatTime(screen.now, ClockPreferences.clock24h ? "HH:mm" : "h:mm")
                    font.family: Theme.display
                    font.pixelSize: Math.min(116, Math.max(76, Math.round(screen.width * 0.072)))
                    font.weight: Font.DemiBold
                    color: Theme.text
                }
                Text {
                    text: Qt.formatDate(screen.now, "dddd · MMMM d").toUpperCase()
                    font.family: Theme.sans
                    font.pixelSize: 18
                    font.letterSpacing: 2.0
                    color: Theme.titanium
                }
            }

            // Centerpiece Animated ASTRA Presence
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 10
                spacing: 26

                Item {
                    width: 156; height: 156
                    AstraOrb {
                        id: heroOrb
                        anchors.centerIn: parent
                        stateName: screen.astraState
                        implicitWidth: 148
                        implicitHeight: 148
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.navigate("voice")
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: "Talk to ASTRA. Status: " + heroOrb.statusText
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "ASTRA"
                        font.family: Theme.display
                        font.pixelSize: 34
                        font.letterSpacing: 3.0
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }
                    Text {
                        text: screen.assistant.stateLabel || (heroOrb.statusText + " · Local GPU")
                        font.family: Theme.sans
                        font.pixelSize: 18
                        color: Theme.glacier
                    }
                    Text {
                        text: "Say ASTRA or tap to speak"
                        font.family: Theme.sans
                        font.pixelSize: 15
                        color: "#7C93AA"
                    }
                }
            }

            Item { Layout.fillHeight: true }

            // Sleek borderless quick-command strip
            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Repeater {
                    model: [
                        { label: "Ask ASTRA", action: "voice", tint: Theme.violet },
                        { label: "Lights Off", action: "lightsOff", tint: Theme.champagne },
                        { label: "10m Timer", action: "timer10", tint: Theme.glacier },
                        { label: "Cameras", action: "cameras", tint: Theme.glacier }
                    ]
                    delegate: Rectangle {
                        id: cmdPill
                        required property var modelData
                        height: 48
                        radius: 24
                        Layout.fillWidth: true
                        color: cmdArea.pressed ? "#1E3046" : "#12FFFFFF"
                        border.width: 1
                        border.color: cmdArea.pressed ? cmdPill.modelData.tint : "#24B5C5D2"

                        Text {
                            anchors.centerIn: parent
                            text: cmdPill.modelData.label
                            font.family: Theme.display
                            font.pixelSize: 17
                            font.weight: Font.DemiBold
                            color: Theme.text
                        }
                        MouseArea {
                            id: cmdArea
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (cmdPill.modelData.action === "voice") screen.navigate("voice")
                                else if (cmdPill.modelData.action === "cameras") screen.navigate("cameras")
                                else if (cmdPill.modelData.action === "timer10") screen.core.clockCommand("timer_create", { label: "Timer", seconds: 600 })
                                else if (cmdPill.modelData.action === "lightsOff") screen.core.controlLight({ all: true, on: false })
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: cmdPill.modelData.label
                    }
                }
            }
        }

        // RIGHT 46%: CONTINUOUS ROOM ATMOSPHERE, SENTINEL STATUS & CONTEXTUAL STREAM (No boxy cards)
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: screen.width * 0.44
            spacing: 22

            // Section 1: Room Illumination Strips (graceful if HA unavailable)
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "ENVIRONMENT"
                        font.family: Theme.sans
                        font.pixelSize: 13
                        font.letterSpacing: 2.2
                        color: Theme.titanium
                        Layout.fillWidth: true
                    }
                    Text {
                        readonly property int onCount: screen.lights.filter(l => l.on).length
                        text: screen.lights.length > 0 ? (onCount + " / " + screen.lights.length + " lit  ·  All Rooms →") : "All Rooms →"
                        font.family: Theme.sans
                        font.pixelSize: 14
                        color: Theme.glacier
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: screen.navigate("lighting")
                        }
                    }
                }

                // Luminous horizontal room bars (no boxy grid)
                Repeater {
                    model: screen.areas.length > 0 ? screen.areas.slice(0, 3) : [{ id: "", name: "Lighting offline", on_count: 0, offline: true }]
                    delegate: Item {
                        id: roomStrip
                        required property var modelData
                        readonly property bool isOn: (modelData.on_count || 0) > 0
                        readonly property real fillRatio: modelData.offline ? 0 : isOn ? Math.min(1.0, 0.35 + (modelData.on_count || 1) * 0.25) : 0.0
                        Layout.fillWidth: true
                        height: 58

                        // Atmospheric track
                        Rectangle {
                            anchors.fill: parent
                            radius: 14
                            color: "#0F1A28"
                            clip: true

                            // Luminous Champagne illumination bar
                            Rectangle {
                                visible: roomStrip.isOn
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                width: parent.width * roomStrip.fillRatio
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: "#44DFB981" }
                                    GradientStop { position: 1.0; color: "#14DFB981" }
                                }
                            }

                            // Crisp left luminance bar
                            Rectangle {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                width: 4
                                height: 28
                                radius: 2
                                color: roomStrip.isOn ? Theme.champagne : "#2E4054"
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 20
                                anchors.rightMargin: 18
                                Text {
                                    text: roomStrip.modelData.name || "Room"
                                    font.family: Theme.display
                                    font.pixelSize: 21
                                    font.weight: Font.DemiBold
                                    color: roomStrip.modelData.offline ? Theme.titanium : Theme.text
                                    Layout.fillWidth: true
                                }
                                Text {
                                    text: roomStrip.modelData.offline ? "Unavailable"
                                        : roomStrip.isOn ? (roomStrip.modelData.on_count + " active") : "Off"
                                    font.family: Theme.sans
                                    font.pixelSize: 15
                                    font.weight: Font.Medium
                                    color: roomStrip.isOn ? Theme.champagne : "#7C93AA"
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                enabled: !roomStrip.modelData.offline
                                cursorShape: Qt.PointingHandCursor
                                onClicked: screen.core.controlLight({ area: roomStrip.modelData.id, on: !roomStrip.isOn })
                            }
                        }

                        Accessible.role: Accessible.Button
                        Accessible.name: (roomStrip.modelData.name || "Room") + ", " + (roomStrip.isOn ? "on" : "off")
                    }
                }
            }

            // Hairline separator
            Rectangle { Layout.fillWidth: true; height: 1; color: "#1AB5C5D2" }

            // Section 2: SENTINEL Bedroom Monitoring Status (clean, compact — never an empty black box)
            RowLayout {
                Layout.fillWidth: true
                spacing: 14

                Rectangle {
                    width: 12; height: 12; radius: 6
                    color: screen.core.cameraMonitoring ? Theme.glacier : "#5E7287"
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: screen.core.cameraMonitoring ? "SENTINEL · Bedroom Armed" : "SENTINEL · Standby"
                        font.family: Theme.display
                        font.pixelSize: 21
                        font.weight: Font.DemiBold
                        color: Theme.text
                    }
                    Text {
                        text: "Sound monitoring active · Volume preserved"
                        font.family: Theme.sans
                        font.pixelSize: 15
                        color: Theme.titanium
                    }
                }

                Text {
                    text: "Open Feed →"
                    font.family: Theme.display
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    color: Theme.glacier
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: screen.navigate("cameras")
                    }
                }
            }

            // Hairline separator
            Rectangle { Layout.fillWidth: true; height: 1; color: "#1AB5C5D2" }

            // Section 3: Contextual Household Feed (Now Playing OR Morning Agenda — never duplicates active timer in top strip!)
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    text: screen.nowPlaying.length > 0 ? "NOW PLAYING" : "TODAY · HOUSEHOLD BRIEFING"
                    font.family: Theme.sans
                    font.pixelSize: 13
                    font.letterSpacing: 2.2
                    color: screen.nowPlaying.length > 0 ? Theme.champagne : Theme.violet
                }

                Text {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    font.family: Theme.display
                    font.pixelSize: 24
                    font.weight: Font.DemiBold
                    color: Theme.text
                    text: screen.nowPlaying.length > 0 ? screen.nowPlaying : "Central Primary · Regular Schedule"
                }

                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font.family: Theme.sans
                    font.pixelSize: 15
                    color: Theme.titanium
                    text: screen.nowPlaying.length > 0
                          ? "Tap to open full Entertainment playback controls."
                          : "Tap for full Agenda, school notices, and upcoming events."
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: screen.navigate(screen.nowPlaying.length > 0 ? "cinema" : "agenda")
                }
            }

            Item { Layout.fillHeight: true }

            // Understated typographic pinned destinations (no boxy card row)
            RowLayout {
                Layout.fillWidth: true
                spacing: 24

                Repeater {
                    model: [
                        { label: "Clock Studio", route: "clock" },
                        { label: "Agenda", route: "agenda" },
                        { label: "Cinema", route: "cinema" },
                        { label: "Music", route: "audio" }
                    ]
                    delegate: Text {
                        id: quickLink
                        required property var modelData
                        text: modelData.label
                        font.family: Theme.display
                        font.pixelSize: 18
                        font.weight: Font.DemiBold
                        color: qlArea.pressed ? Theme.glacier : Theme.titanium
                        MouseArea {
                            id: qlArea
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: screen.navigate(quickLink.modelData.route)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Open " + quickLink.modelData.label
                    }
                }
            }
        }
    }
}
