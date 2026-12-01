pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

DashboardWidget {
    id: tile
    required property string kind
    readonly property var prefs: DashboardRegistry.settings(core.terminalId || "local")
    readonly property var lights: Array.from(core.home?.areas || []).reduce((all, area) => all.concat(Array.from(area.lights || [])), [])
    readonly property var quickLights: (prefs.quickLights || []).slice(0, 3)
    readonly property var favorites: (prefs.favorites || []).slice(0, 4)
    property NavigationState routes: NavigationState {}
    heading: DashboardRegistry.modules.find(module => module.key === kind)?.label || ""
    TerminalText {
        Layout.fillWidth: true
        visible: tile.kind === "clock" || tile.kind === "monitor"
            || (tile.kind === "favorites" && !tile.favorites.length)
            || (tile.kind === "quickLights" && (!tile.quickLights.length || tile.core.home?.status !== "connected"))
        text: tile.kind === "clock" ? tabletStatus.longClock
            : tile.kind === "monitor" ? (!tile.core.connected ? "Core offline" : tile.core.cameraMonitoring ? "Sound monitoring armed" : "Sound monitoring off")
            : tile.kind === "favorites" ? "Pin destinations in Customize COMMAND."
            : !tile.quickLights.length ? "Choose lights in Customize COMMAND." : "Lighting unavailable"
        wrapMode: Text.Wrap
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.small
        Repeater {
            model: tile.kind === "favorites" ? tile.favorites : []
            delegate: TerminalButton {
                required property string modelData
                readonly property var destination: tile.routes.sections.find(route => route.key === modelData)
                visible: !!destination
                text: destination?.label || ""
                onClicked: tile.navigate(modelData)
            }
        }
        Repeater {
            model: tile.kind === "quickLights" ? tile.quickLights : []
            delegate: TerminalButton {
                required property string modelData
                readonly property var light: tile.lights.find(row => row.entity_id === modelData)
                text: (light?.name || modelData) + (light?.available ? (light.state === "on" ? " · On" : " · Off") : " · Unavailable")
                Accessible.name: light?.available ? "Turn " + light.name + (light.state === "on" ? " off" : " on") : text
                enabled: !!light?.available && tile.core.connected && !tile.core.homeBusy && tile.core.home?.status === "connected"
                onClicked: tile.core.changeLights({entities: [modelData]}, {action: light.state === "on" ? "off" : "on"})
            }
        }
        TerminalButton { visible: tile.kind === "monitor"; text: "Open cameras"; onClicked: tile.navigate("cameras") }
    }
    TerminalText {
        Layout.fillWidth: true
        visible: tile.kind === "quickLights" && !!tile.core.homeFeedback
        text: tile.core.homeFeedback || ""
        elide: Text.ElideRight
    }
}
