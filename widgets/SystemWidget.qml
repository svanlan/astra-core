import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id: tile
    heading: "SYSTEM"
    RowLayout {
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignTop
        spacing: Theme.small
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 6
            TerminalText { Layout.fillWidth: true; text: "Core: " + (tile.core.connected ? "Connected" : "Offline"); font.pixelSize: 18; color: tile.core.connected ? Theme.success : Theme.warning; elide: Text.ElideRight }
            TerminalText { Layout.fillWidth: true; text: "HA: " + (tile.core.home.status || "Unavailable"); font.pixelSize: 18; color: Theme.muted; elide: Text.ElideRight }
            TerminalText { Layout.fillWidth: true; text: "Media: " + (tile.media.state || "Idle"); font.pixelSize: 18; color: Theme.muted; elide: Text.ElideRight }
        }
        IconControl {
            Layout.alignment: Qt.AlignTop
            glyphName: "settings"
            Accessible.name: "Open Settings"
            onClicked: tile.navigate("settings")
        }
    }
}
