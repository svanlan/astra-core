pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Rectangle {
    id: root
    required property var media
    required property var core
    signal closed

    gradient: Gradient {
        GradientStop { position: 0.0; color: "#050912" }
        GradientStop { position: 1.0; color: "#03050A" }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                TerminalText {
                    Layout.fillWidth: true
                    text: (root.media.current.classification || "MEDIA").toUpperCase()
                    color: Theme.cyan
                    font.pixelSize: 12
                    font.letterSpacing: 1.8
                    textFormat: Text.PlainText
                }
                TerminalText {
                    Layout.fillWidth: true
                    text: root.media.current.title || "Primary Media"
                    textFormat: Text.PlainText
                    font.family: Theme.display
                    font.pixelSize: 26
                    font.weight: Font.Medium
                    elide: Text.ElideRight
                }
            }
            TerminalButton { text: "Favorite"; glyphName: "favorite"; Accessible.name: "Toggle current media favorite"; onClicked: root.media.favorite(root.media.current) }
            TerminalButton { id: close; text: "Exit Fullscreen"; primary: true; Accessible.name: text; onClicked: root.closed() }
        }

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
            color: Theme.muted
            font.pixelSize: Theme.caption
        }

        MediaControls { Layout.fillWidth: true; media: root.media }

        TerminalText {
            Layout.fillWidth: true
            visible: (root.media.current.credits || "") !== ""
            text: "Credit: " + (root.media.current.credits || "")
            textFormat: Text.PlainText
            color: Theme.muted
            wrapMode: Text.Wrap
            font.pixelSize: 12
        }
    }
    Component.onCompleted: close.forceActiveFocus()
}
