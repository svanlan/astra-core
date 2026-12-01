pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

DashboardWidget {
    id: tile
    heading: "HOME"
    readonly property var home: core.home || ({})
    readonly property var areas: home.areas || []
    readonly property bool homeReady: core.connected && home.status === "connected" && !core.homeBusy

    Core.Settings {
        id: homeWidgetPrefs
        category: "HomeWidget"
        property string slot0: ""
        property string slot1: ""
        property string slot2: ""
        property string slot3: ""
    }

    readonly property var switchRooms: {
        const list = []
        const seen = new Set()
        const picks = [homeWidgetPrefs.slot0, homeWidgetPrefs.slot1, homeWidgetPrefs.slot2, homeWidgetPrefs.slot3]
        for (const id of picks) {
            if (!id) continue
            const match = areas.find(area => (area.id || "__unassigned") === id)
            if (match && !seen.has(id)) {
                seen.add(id)
                list.push(match)
            }
        }
        for (const area of areas) {
            if (list.length >= 4) break
            const key = area.id || "__unassigned"
            if (!seen.has(key)) {
                seen.add(key)
                list.push(area)
            }
        }
        return list.slice(0, 4)
    }

    function roomColor(area) {
        if (!area || !(area.on > 0)) return Theme.muted
        const lights = area.lights || []
        for (const light of lights) {
            if (light.state === "on" && light.rgb_color && light.rgb_color.length >= 3)
                return Qt.rgba(light.rgb_color[0] / 255, light.rgb_color[1] / 255, light.rgb_color[2] / 255, 1)
        }
        for (const light of lights) {
            if (light.state === "on" && light.color_temp_kelvin) {
                const k = Math.max(2200, Math.min(6500, Number(light.color_temp_kelvin)))
                const t = (k - 2200) / (6500 - 2200)
                return Qt.rgba(1.0 - 0.19 * t, 0.72 + 0.19 * t, 0.42 + 0.58 * t, 1)
            }
        }
        return Theme.accent
    }

    function toggleRoom(area) {
        if (!homeReady || !area) return
        const isOn = (area.on || 0) > 0
        const target = area.id ? { area: area.id }
            : { entities: (area.lights || []).filter(l => l.available).map(l => l.entity_id) }
        core.changeLights(target, { action: isOn ? "off" : "on" })
    }

    Component.onCompleted: if (core.refreshCameras) core.refreshCameras()
    Connections {
        target: tile.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { if (tile.core.connected && tile.core.refreshCameras) tile.core.refreshCameras() }
    }
    Timer {
        interval: 30000
        running: tile.visible && !!tile.core.homeCamera && tile.core.connected
        repeat: true
        onTriggered: tile.core.refreshCameras()
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        TerminalText {
            Layout.fillWidth: true
            text: tile.home.status === "connected"
                ? ("Lights: " + (tile.home.on || 0) + " on  ·  " + tile.areas.length + " rooms")
                : ("HA: " + (tile.home.status || "unavailable"))
            micro: true
            color: tile.home.status === "connected" ? Theme.success : Theme.muted
            elide: Text.ElideRight
        }
        IconControl {
            glyphName: "arrow"
            Accessible.name: "Open home controls"
            onClicked: tile.navigate("lighting")
        }
    }

    GridLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        columns: 2
        columnSpacing: 6
        rowSpacing: 6
        visible: tile.switchRooms.length > 0

        Repeater {
            model: tile.switchRooms
            delegate: AbstractButton {
                id: sw
                required property var modelData
                readonly property bool isOn: (modelData.on || 0) > 0
                readonly property color switchColor: tile.roomColor(modelData)
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 44
                enabled: tile.homeReady
                Accessible.name: modelData.name + ", " + (isOn ? "on" : "off") + ", toggle room lights"
                onClicked: tile.toggleRoom(modelData)

                background: Rectangle {
                    radius: 5
                    color: sw.down ? Theme.accentFill : sw.isOn ? Theme.surface : Theme.rail
                    border.width: sw.visualFocus ? 2 : 1
                    border.color: sw.visualFocus ? Theme.cyan
                        : sw.isOn ? Qt.rgba(sw.switchColor.r, sw.switchColor.g, sw.switchColor.b, 0.72)
                        : Theme.border
                }

                contentItem: RowLayout {
                    spacing: 8
                    Glyph {
                        Layout.preferredWidth: 20
                        Layout.preferredHeight: 20
                        name: "light"
                        ink: sw.switchColor
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        spacing: 0
                        TerminalText {
                            Layout.fillWidth: true
                            text: sw.modelData.name
                            font.family: Theme.display
                            font.weight: Font.Medium
                            font.pixelSize: Theme.caption - 1
                            elide: Text.ElideRight
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: sw.isOn ? (sw.modelData.on + " ON") : "OFF"
                            micro: true
                            color: sw.isOn ? sw.switchColor : Theme.muted
                        }
                    }
                }
            }
        }
    }

    TerminalText {
        Layout.fillWidth: true
        Layout.fillHeight: true
        visible: tile.switchRooms.length === 0
        text: (tile.core.cameras?.cameras || []).length + " cameras · No rooms loaded"
        color: Theme.muted
        micro: true
    }
}
