pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// Complete HORIZON native Applications launcher (preserves every route with zero lost capabilities).
Popup {
    id: hub
    property bool adultEnabled: false
    signal openRoute(string routeKey)
    signal openRelay()
    signal openCortex()

    width: Math.min(920, parent ? parent.width - 48 : 920)
    height: Math.min(540, parent ? parent.height - 140 : 540)
    anchors.centerIn: parent
    padding: 24
    modal: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    background: Rectangle {
        color: Theme.midnight
        radius: Theme.radiusLg
        border.width: 1.5
        border.color: Theme.border
    }

    readonly property var apps: {
        const list = [
            { key: "clock", label: "Clock Studio", sub: "Clock, timers, alarms, stopwatch", icon: "clock", accent: Theme.champagne },
            { key: "agenda", label: "Agenda", sub: "Calendar & Central Primary School", icon: "orbit", accent: Theme.glacier },
            { key: "media", label: "Observatory", sub: "NASA EPIC, GOES, Webb & Space Radio", icon: "orbit", accent: Theme.violet },
            { key: "downloads", label: "Downloads", sub: "qBittorrent queue, Radarr & Sonarr", icon: "queue", accent: Theme.glacier },
            { key: "audio", label: "Music & Radio", sub: "Music Assistant, YouTube Music, Loveline", icon: "audio", accent: Theme.champagne },
            { key: "cameras", label: "Cameras & SENTINEL", sub: "Live room feeds & sound monitoring", icon: "camera", accent: Theme.glacier },
            { key: "devices", label: "Terminals", sub: "Household fleet & room status", icon: "devices", accent: Theme.titanium },
            { key: "settings", label: "Settings", sub: "8 organized categories & themes", icon: "settings", accent: Theme.titanium }
        ]
        if (adultEnabled) {
            list.push({ key: "adult", label: "Adult", sub: "Authorized adult browser", icon: "media", accent: Theme.champagne })
        }
        return list
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "Applications"
                font.family: Theme.display
                font.pixelSize: 28
                font.weight: Font.DemiBold
                color: Theme.text
                Layout.fillWidth: true
            }
            TerminalButton {
                text: "RELAY Intercom"
                onClicked: { hub.close(); hub.openRelay() }
            }
            TerminalButton {
                text: "CORTEX Plans"
                onClicked: { hub.close(); hub.openCortex() }
            }
            TerminalButton {
                text: "Close"
                onClicked: hub.close()
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 3
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: hub.apps
                delegate: Rectangle {
                    id: tile
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 112
                    radius: Theme.radius
                    color: tileArea.pressed ? Theme.obsidian : Theme.elevated
                    border.width: 1
                    border.color: tileArea.containsMouse ? tile.modelData.accent : Theme.border

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 14

                        Rectangle {
                            width: 48; height: 48; radius: 14
                            color: Theme.obsidian
                            border.width: 1
                            border.color: tile.modelData.accent
                            Glyph {
                                anchors.centerIn: parent
                                name: tile.modelData.icon
                                width: 22; height: 22
                                ink: tile.modelData.accent
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                text: tile.modelData.label
                                font.family: Theme.display
                                font.pixelSize: 20
                                font.weight: Font.DemiBold
                                color: Theme.text
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                            }
                            Text {
                                text: tile.modelData.sub
                                font.family: Theme.sans
                                font.pixelSize: 14
                                color: Theme.titanium
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                maximumLineCount: 2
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
                            hub.openRoute(tile.modelData.key)
                        }
                    }

                    Accessible.role: Accessible.Button
                    Accessible.name: tile.modelData.label + ". " + tile.modelData.sub
                }
            }
        }
    }
}
