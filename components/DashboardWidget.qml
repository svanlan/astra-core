import QtQuick
import QtQuick.Layouts
import Astra
Panel {
    id: tile
    default property alias contents: body.data
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    property bool compact: false
    property bool showHeading: true
    property string heading: ""
    property string status: ""
    signal navigate(string section)
    signal expandRequested
    padding: compact ? 14 : 18
    ColumnLayout {
        id: body
        anchors.fill: parent
        spacing: tile.compact ? 7 : 12
        RowLayout {
            visible: tile.showHeading
            Layout.fillWidth: true
            TerminalText { Layout.fillWidth: true; text: tile.heading; font.weight: Font.DemiBold; font.pixelSize: tile.compact ? 22 : Theme.body; elide: Text.ElideRight }
            TerminalText { Layout.maximumWidth: tile.width * 0.4; elide: Text.ElideRight; text: tile.status; micro: true; color: Theme.muted; visible: text !== "" }
        }
    }
}
