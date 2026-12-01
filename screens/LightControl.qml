pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Panel {
    id: card
    required property var light
    required property bool controlsEnabled
    signal change(var action)

    readonly property bool adjustable: controlsEnabled && light.available
    readonly property color actualColor: light.rgb_color
        ? Qt.rgba(light.rgb_color[0] / 255, light.rgb_color[1] / 255, light.rgb_color[2] / 255, 1)
        : Theme.border
    readonly property var colors: [
        { name: "Red", color: "#ff0000" }, { name: "Orange", color: "#ff6e00" },
        { name: "Yellow", color: "#ffd700" }, { name: "Green", color: "#00ff00" },
        { name: "Cyan", color: "#00ffff" }, { name: "Blue", color: "#0000ff" },
        { name: "Purple", color: "#9400ff" }, { name: "Pink", color: "#ff3c91" },
        { name: "White", color: "#ffffff" }
    ]
    readonly property var temperatures: ["Warm white", "Soft white", "Neutral white", "Cool white", "Daylight"]

    ColumnLayout {
        anchors.fill: parent
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            ToggleRow {
                id: power
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: card.light.name
                Accessible.name: card.light.name + " power"
                enabled: card.adjustable
                checked: card.light.state === "on"
                onToggled: {
                    card.change({ action: checked ? "on" : "off" })
                    checked = Qt.binding(() => card.light.state === "on")
                }
            }
            StatusTag {
                text: !card.light.available ? "UNAVAILABLE" : card.light.state.toUpperCase()
                indicator: card.light.state === "on" ? Theme.phosphor : Theme.muted
            }
        }

        LightingBrightness {
            Layout.fillWidth: true
            visible: card.light.can_dim
            enabled: card.adjustable
            label: "Brightness"
            confirmedValue: card.light.state === "on" && card.light.brightness_percent !== null
                            ? card.light.brightness_percent : 0
            confirmedLabel: card.light.state === "on" && card.light.brightness_percent === null
                            ? "Unknown" : confirmedValue + "%"
            onCommit: value => card.change({ action: "brightness", brightness: value })
        }

        RowLayout {
            Layout.fillWidth: true
            visible: card.light.can_color
            spacing: 8
            TerminalText {
                text: "RGB COLOR"
                micro: true
                Layout.fillWidth: true
            }
            Rectangle {
                implicitWidth: 22
                implicitHeight: 18
                color: card.actualColor
                border.color: Theme.border
            }
        }
        Flow {
            Layout.fillWidth: true
            visible: card.light.can_color
            spacing: 6
            Repeater {
                model: card.colors
                delegate: TerminalButton {
                    required property var modelData
                    text: modelData.name
                    swatch: modelData.color
                    enabled: card.adjustable
                    onClicked: card.change({ action: "color", color: modelData.name.toLowerCase() })
                }
            }
        }

        TerminalText {
            visible: card.light.can_temperature
            micro: true
            text: "COLOR TEMPERATURE  /  " + (card.light.color_temp_kelvin || "Unknown")
                  + (card.light.color_temp_kelvin ? " K" : "")
        }
        Flow {
            Layout.fillWidth: true
            visible: card.light.can_temperature
            spacing: 6
            Repeater {
                model: card.temperatures
                delegate: TerminalButton {
                    required property string modelData
                    text: modelData
                    enabled: card.adjustable
                    onClicked: card.change({ action: "temperature", white_tone: modelData.toLowerCase() })
                }
            }
        }
    }
}
