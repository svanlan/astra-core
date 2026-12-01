pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Rectangle {
    id: root
    required property var media
    required property var core
    signal closed
    color: Theme.background
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            TerminalText { Layout.fillWidth: true; text: root.media.current.title || "Primary media"; textFormat: Text.PlainText; font.pixelSize: 20; elide: Text.ElideRight }
            TerminalButton { text: "Favorite"; Accessible.name: "Toggle current media favorite"; onClicked: root.media.favorite(root.media.current) }
            TerminalButton { id: close; text: "Close fullscreen"; Accessible.name: text; onClicked: root.closed() }
        }
        TerminalText { Layout.fillWidth: true; text: root.media.current.classification || ""; color: Theme.accent; textFormat: Text.PlainText }
        MediaSurface { Layout.fillWidth: true; Layout.fillHeight: true; media: root.media; core: root.core }
        TerminalText {
            Layout.fillWidth: true
            visible: text !== ""
            text: root.media.current.engine === "sequence"
                ? "Observed UTC: " + (root.media.current.frames || [])[root.media.frameIndex]?.observed_at
                : root.media.current.engine === "music"
                    ? (root.media.current.source_name || "")
                    : (root.media.current.time_label || "No observation time supplied")
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            font.pixelSize: Theme.caption
        }
        MediaControls { Layout.fillWidth: true; media: root.media }
        TerminalText { Layout.fillWidth: true; text: "Credit: " + (root.media.current.credits || ""); textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 12 }
    }
    Component.onCompleted: close.forceActiveFocus()
}
