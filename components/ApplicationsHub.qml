pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// Complete HORIZON 2051 Applications Launcher — scrollable unified grid including RELAY & CORTEX.
Popup {
    id: hub
    property bool adultEnabled: false
    signal openRoute(string routeKey)
    signal openRelay()
    signal openCortex()
    signal openKidsMessage()

    width: Math.min(980, parent ? parent.width - 48 : 980)
    height: Math.min(600, parent ? parent.height - 110 : 600)
    anchors.centerIn: parent
    padding: 26
    modal: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    Overlay.modal: Rectangle { color: Qt.rgba(0.02, 0.04, 0.08, 0.78) }

    background: Rectangle {
        color: "#09101B"
        radius: 22
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)
    }

    readonly property var apps: {
        const list = [
            { key: "__relay", label: "RELAY Intercom", sub: "Instant room-to-room push-to-talk", icon: "signal", accent: Theme.cyan },
            { key: "__kidsmsg", label: "Message Jensen", sub: "Send voice or text to ASTRA-KIDS", icon: "audio", accent: Theme.accent },
            { key: "__cortex", label: "CORTEX Tasks", sub: "Multi-step planning & saved routines", icon: "orbit", accent: Theme.violet },
            { key: "clock", label: "Clock Studio", sub: "Clock, timers, alarms, stopwatch", icon: "clock", accent: Theme.champagne },
            { key: "agenda", label: "Agenda", sub: "Calendar & Central Primary School", icon: "orbit", accent: Theme.cyan },
            { key: "media", label: "Observatory", sub: "NASA EPIC, GOES, Webb & Space Radio", icon: "orbit", accent: Theme.violet },
            { key: "downloads", label: "Downloads", sub: "qBittorrent queue, Radarr & Sonarr", icon: "queue", accent: Theme.cyan },
            { key: "audio", label: "Music & Radio", sub: "Music Assistant, YouTube Music, Loveline", icon: "audio", accent: Theme.champagne },
            { key: "cameras", label: "Cameras & SENTINEL", sub: "Live multi-camera grid & monitoring", icon: "camera", accent: Theme.cyan },
            { key: "devices", label: "Terminals", sub: "Household fleet & room status", icon: "devices", accent: Theme.titanium },
            { key: "settings", label: "Settings", sub: "Themes, Home layout, Display & System", icon: "settings", accent: Theme.titanium }
        ]
        if (adultEnabled) {
            list.push({ key: "adult", label: "Adult", sub: "Private authorized media lounge", icon: "media", accent: Theme.accent })
        }
        return list
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                TerminalText {
                    text: "APPLICATIONS"
                    font.family: Theme.display
                    font.pixelSize: 24
                    font.weight: Font.Light
                    font.letterSpacing: 3.0
                }
                TerminalText {
                    text: hub.apps.length + " household modules"
                    font.pixelSize: 12
                    color: Theme.muted
                }
            }
            TerminalButton {
                text: "Close"
                subtle: true
                onClicked: hub.close()
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            GridLayout {
                width: parent.width
                columns: hub.width >= 780 ? 3 : 2
                rowSpacing: 14
                columnSpacing: 14

                Repeater {
                    model: hub.apps
                    delegate: Rectangle {
                        id: tile
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 104
                        Layout.minimumHeight: 104
                        radius: 16
                        color: tileArea.pressed ? Qt.rgba(1, 1, 1, 0.09)
                             : tileArea.containsMouse ? Qt.rgba(1, 1, 1, 0.06)
                             : Qt.rgba(1, 1, 1, 0.025)
                        border.width: 1
                        border.color: tileArea.containsMouse
                                    ? Qt.rgba(tile.modelData.accent.r, tile.modelData.accent.g, tile.modelData.accent.b, 0.55)
                                    : Qt.rgba(1, 1, 1, 0.08)

                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 14

                            Rectangle {
                                width: 46; height: 46; radius: 23
                                color: Qt.rgba(tile.modelData.accent.r, tile.modelData.accent.g, tile.modelData.accent.b, 0.14)
                                border.width: 1
                                border.color: Qt.rgba(tile.modelData.accent.r, tile.modelData.accent.g, tile.modelData.accent.b, 0.45)
                                Glyph {
                                    anchors.centerIn: parent
                                    name: tile.modelData.icon
                                    width: 21; height: 21
                                    ink: tile.modelData.accent
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                spacing: 3
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: tile.modelData.label
                                    font.family: Theme.display
                                    font.pixelSize: 18
                                    font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: tile.modelData.sub
                                    font.pixelSize: 12
                                    color: Theme.muted
                                    wrapMode: Text.WordWrap
                                    maximumLineCount: 2
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        MouseArea {
                            id: tileArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                hub.close()
                                if (tile.modelData.key === "__relay") hub.openRelay()
                                else if (tile.modelData.key === "__kidsmsg") hub.openKidsMessage()
                                else if (tile.modelData.key === "__cortex") hub.openCortex()
                                else hub.openRoute(tile.modelData.key)
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: tile.modelData.label + ", " + tile.modelData.sub
                    }
                }
            }
        }
    }
}
