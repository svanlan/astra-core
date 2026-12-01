pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

ColumnLayout {
    id: root
    required property var sources
    required property var core
    required property var media
    signal playRequested
    Repeater {
        model: root.sources
        Panel {
            id: card
            required property var modelData
            Layout.fillWidth: true
            ColumnLayout {
                anchors.fill: parent
                spacing: 9
                TerminalText { Layout.fillWidth: true; text: card.modelData.title; textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 20 }
                RowLayout {
                    Layout.fillWidth: true
                    ObservationImage {
                        Layout.preferredWidth: Math.min(240, root.width * 0.36)
                        Layout.preferredHeight: Math.min(160, root.width * 0.24)
                        core: root.core
                        mediaKey: card.modelData.thumbnail || ""
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        TerminalText { Layout.fillWidth: true; text: card.modelData.classification || ""; color: Theme.accent; textFormat: Text.PlainText; wrapMode: Text.Wrap }
                        TerminalText { Layout.fillWidth: true; text: card.modelData.status || ""; color: Theme.muted; textFormat: Text.PlainText; wrapMode: Text.Wrap }
                        TerminalText { Layout.fillWidth: true; text: card.modelData.time_label || "No acquisition timestamp supplied"; textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 12 }
                    }
                }
                TerminalText { Layout.fillWidth: true; text: "Metadata checked UTC: " + (card.modelData.checked_at || card.modelData.fetched_at || "not verified"); textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 12 }
                TerminalText { Layout.fillWidth: true; text: card.modelData.description; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 13 }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    TerminalButton {
                        objectName: "mediaSourcePlay_" + card.modelData.id
                        text: card.modelData.available ? "Play" : card.modelData.stream_url ? "Try published stream" : "Unavailable"
                        Accessible.name: text + " " + card.modelData.title
                        enabled: !!(card.modelData.available || card.modelData.stream_url) && card.modelData.engine !== "pending"
                        onClicked: { root.media.play(card.modelData); root.playRequested() }
                    }
                    TerminalButton { text: "Queue"; Accessible.name: "Add " + card.modelData.title + " to playback queue"; enabled: card.modelData.engine !== "pending"; onClicked: root.media.enqueue(card.modelData) }
                    TerminalButton { text: "Favorite"; Accessible.name: "Toggle favorite for " + card.modelData.title; enabled: card.modelData.engine !== "pending"; onClicked: root.media.favorite(card.modelData) }
                    TerminalButton {
                        text: "Source info"
                        Accessible.name: "Open public source information in external browser for " + card.modelData.title
                        onClicked: { const url = card.modelData.provider_url || ""; if (url.startsWith("https://")) Qt.openUrlExternally(url) }
                    }
                }
                TerminalText { Layout.fillWidth: true; text: "Credit: " + (card.modelData.credits || ""); textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 12 }
            }
        }
    }
}
