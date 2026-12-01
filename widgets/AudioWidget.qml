import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id: tile
    heading: "NOW PLAYING"
    readonly property var current: media.current
    readonly property int artworkSize: height < 200 ? 46 : compact ? 92 : 110
    RowLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
        Rectangle {
            Layout.preferredWidth: tile.artworkSize
            Layout.preferredHeight: tile.artworkSize
            color: "#030A0F"; radius: 8; border.color: "#3A5260"
            MusicArt { anchors.fill: parent; anchors.margins: 2; visible: !!tile.current.artwork_key; core: tile.core; artKey: tile.current.artwork_key || ""; decodeWidth: 240 }
            ObservationImage { anchors.fill: parent; anchors.margins: 2; visible: !tile.current.artwork_key && !!tile.current.thumbnail; core: tile.core; mediaKey: tile.current.thumbnail || "" }
            Glyph { anchors.centerIn: parent; width: 32; height: 32; name: "audio"; ink: Theme.muted; visible: !tile.current.artwork_key && !tile.current.thumbnail }
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 2
            TerminalText { Layout.fillWidth: true; text: tile.current.title || "No source selected"; font.pixelSize: 23; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
            TerminalText { Layout.fillWidth: true; text: tile.current.source_name || ""; color: Theme.muted; font.pixelSize: 17; elide: Text.ElideRight; visible: text!=="" }
            TerminalText { Layout.fillWidth: true; text: tile.current.id ? tile.media.state : "Idle"; font.pixelSize: 17; color: Theme.muted; elide: Text.ElideRight }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        IconControl { glyphName: "previous"; Accessible.name: "Previous source"; enabled: (tile.media.queue || []).length>1; onClicked: tile.media.next(-1) }
        IconControl { glyphName: tile.media.playing ? "pause" : "play"; ring: true; Accessible.name: tile.media.playing ? "Pause media" : "Resume media"; enabled: !!tile.current.id; onClicked: tile.media.playing ? tile.media.pause() : tile.media.resume() }
        IconControl { glyphName: "next"; Accessible.name: "Next source"; enabled: (tile.media.queue || []).length>1; onClicked: tile.media.next(1) }
        Item { Layout.fillWidth: true }
        IconControl { glyphName: "audio"; Accessible.name: "Open Audio"; onClicked: tile.navigate("audio") }
    }
}
