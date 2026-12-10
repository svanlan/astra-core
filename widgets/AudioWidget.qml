import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id: tile
    heading: "NOW PLAYING"
    clip: true
    readonly property var current: media.current
    readonly property int artworkSize: Math.max(40, Math.min(compact ? 74 : 96, Math.floor(height - 132)))
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 0
        spacing: 12
        Rectangle {
            Layout.preferredWidth: tile.artworkSize
            Layout.preferredHeight: tile.artworkSize
            Layout.alignment: Qt.AlignVCenter
            color: "#030A0F"; radius: 8; border.color: "#3A5260"
            MusicArt { anchors.fill: parent; anchors.margins: 2; visible: !!tile.current.artwork_key; core: tile.core; artKey: tile.current.artwork_key || ""; decodeWidth: 240 }
            ObservationImage { anchors.fill: parent; anchors.margins: 2; visible: !tile.current.artwork_key && !!tile.current.thumbnail; core: tile.core; mediaKey: tile.current.thumbnail || "" }
            Glyph { anchors.centerIn: parent; width: 28; height: 28; name: "audio"; ink: Theme.muted; visible: !tile.current.artwork_key && !tile.current.thumbnail }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.alignment: Qt.AlignVCenter
            spacing: 2
            TerminalText {
                Layout.fillWidth: true
                text: tile.current.title || "No source selected"
                font.pixelSize: tile.height < 220 ? 18 : 21
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }
            TerminalText {
                Layout.fillWidth: true
                text: tile.current.source_name || ""
                color: Theme.muted
                font.pixelSize: tile.height < 220 ? 14 : 16
                elide: Text.ElideRight
                visible: text !== ""
            }
            TerminalText {
                Layout.fillWidth: true
                text: tile.current.id ? tile.media.state : "Idle"
                font.pixelSize: tile.height < 220 ? 14 : 16
                color: Theme.muted
                elide: Text.ElideRight
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.preferredHeight: Theme.touch
        Layout.maximumHeight: Theme.touch
        Item { Layout.fillWidth: true }
        IconControl { glyphName: "previous"; Accessible.name: "Previous source"; enabled: (tile.media.queue || []).length>1; onClicked: tile.media.next(-1) }
        IconControl { glyphName: tile.media.playing ? "pause" : "play"; ring: true; Accessible.name: tile.media.playing ? "Pause media" : "Resume media"; enabled: !!tile.current.id; onClicked: tile.media.playing ? tile.media.pause() : tile.media.resume() }
        IconControl { glyphName: "next"; Accessible.name: "Next source"; enabled: (tile.media.queue || []).length>1; onClicked: tile.media.next(1) }
        Item { Layout.fillWidth: true }
        IconControl { glyphName: "audio"; Accessible.name: "Open Audio"; onClicked: tile.navigate("audio") }
    }
}
