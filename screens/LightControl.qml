pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// PROJECT HORIZON 2051 — Chromatic Spectrum & Kelvin Plasma Control
Item {
    id: card
    required property var light
    required property bool controlsEnabled
    signal change(var action)

    readonly property bool adjustable: controlsEnabled && light.available !== false
    implicitHeight: specCol.implicitHeight + 12

    readonly property var colors: [
        { name: "Red", color: "#FF3B5C" },
        { name: "Orange", color: "#FF7A2F" },
        { name: "Yellow", color: "#FFD147" },
        { name: "Green", color: "#2EE59D" },
        { name: "Cyan", color: "#38E8FF" },
        { name: "Blue", color: "#3B82F6" },
        { name: "Purple", color: "#A855F7" },
        { name: "Pink", color: "#F43F9E" },
        { name: "White", color: "#F8FAFC" }
    ]
    readonly property var temperatures: [
        { label: "Warm", tone: "warm white", tint: "#FFB36B" },
        { label: "Soft", tone: "soft white", tint: "#FFD29E" },
        { label: "Neutral", tone: "neutral white", tint: "#FFF1DC" },
        { label: "Cool", tone: "cool white", tint: "#D8ECFF" },
        { label: "Daylight", tone: "daylight", tint: "#B3DCFF" }
    ]

    ColumnLayout {
        id: specCol
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.topMargin: 6
        spacing: 12

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        // Floating Luminous RGB Color Orbs
        ColumnLayout {
            Layout.fillWidth: true
            visible: !!card.light.can_color
            spacing: 8
            TerminalText { text: "CHROMATIC SPECTRUM"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.cyan }
            Flow {
                Layout.fillWidth: true
                spacing: 10
                Repeater {
                    model: card.colors
                    delegate: Item {
                        id: orbBtn
                        required property var modelData
                        width: 42; height: 42
                        Rectangle {
                            anchors.centerIn: parent; width: 42; height: 42; radius: 21
                            color: Qt.rgba(Qt.color(orbBtn.modelData.color).r, Qt.color(orbBtn.modelData.color).g, Qt.color(orbBtn.modelData.color).b, orbTap.pressed ? 0.42 : 0.20)
                        }
                        Rectangle {
                            anchors.centerIn: parent; width: 30; height: 30; radius: 15
                            color: orbBtn.modelData.color
                            border.width: orbTap.pressed ? 2.5 : 1.5
                            border.color: Theme.text
                            scale: orbTap.pressed ? 0.90 : 1.0
                            Behavior on scale { NumberAnimation { duration: 90 } }
                        }
                        MouseArea {
                            id: orbTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            enabled: card.adjustable
                            onClicked: card.change({ action: "color", color: orbBtn.modelData.name.toLowerCase() })
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Set color " + orbBtn.modelData.name
                    }
                }
            }
        }

        // Tactile Kelvin Plasma Bar
        ColumnLayout {
            Layout.fillWidth: true
            visible: !!card.light.can_temperature
            spacing: 8
            TerminalText {
                text: "KELVIN TEMPERATURE" + (card.light.color_temp_kelvin ? (" · " + card.light.color_temp_kelvin + " K") : "")
                font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.accent
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: card.temperatures
                    delegate: Rectangle {
                        id: kPill
                        required property var modelData
                        Layout.fillWidth: true; height: 34; radius: 17
                        color: kTap.pressed ? Qt.rgba(Qt.color(modelData.tint).r, Qt.color(modelData.tint).g, Qt.color(modelData.tint).b, 0.35) : Qt.rgba(1, 1, 1, 0.05)
                        border.width: 1; border.color: Qt.rgba(Qt.color(modelData.tint).r, Qt.color(modelData.tint).g, Qt.color(modelData.tint).b, 0.55)
                        RowLayout {
                            anchors.centerIn: parent; spacing: 5
                            Rectangle { width: 8; height: 8; radius: 4; color: kPill.modelData.tint }
                            TerminalText { text: kPill.modelData.label; font.pixelSize: 11; font.weight: Font.DemiBold }
                        }
                        MouseArea {
                            id: kTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            enabled: card.adjustable
                            onClicked: card.change({ action: "temperature", white_tone: kPill.modelData.tone })
                        }
                    }
                }
            }
        }
    }
}
