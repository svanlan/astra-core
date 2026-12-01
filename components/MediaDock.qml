pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Rectangle {
    id: root
    required property var media
    required property var core
    signal expandRequested
    color: Theme.panel
    implicitHeight: body.implicitHeight + 16
    ColumnLayout {
        id: body
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6
        RowLayout {
            Layout.fillWidth: true
            MusicArt {
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                core: root.core
                artKey: root.media.current.artwork_key || ""
                decodeWidth: 96
                visible: !!artKey
            }
            TerminalText { Layout.fillWidth: true; text: root.media.current.title || ""; textFormat: Text.PlainText; elide: Text.ElideRight }
            TerminalButton { text: "Fullscreen"; Accessible.name: "Expand primary media player"; onClicked: root.expandRequested() }
            TerminalButton { text: "Close"; Accessible.name: "Stop and dismiss primary media player"; onClicked: root.media.dismiss() }
        }
        MediaSurface {
            Layout.fillWidth: true
            Layout.preferredHeight: 220
            visible: root.media.current.engine === "youtube"
            media: root.media
            core: root.core
        }
        MediaControls { Layout.fillWidth: true; media: root.media }
    }
}
