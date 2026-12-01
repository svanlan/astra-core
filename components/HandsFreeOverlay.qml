pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Popup {
    id: overlay
    signal recommendationsRequested
    property string startingTurn: ""
    readonly property var latestTurn: VoiceController.history.length ? VoiceController.history[VoiceController.history.length - 1] : null
    readonly property bool hasRecommendations: latestTurn && latestTurn.id !== startingTurn
        && latestTurn.tool?.name === "cinema" && (latestTurn.tool.items || []).length > 0
    onOpened: startingTurn = latestTurn?.id || ""
    objectName: "handsFreeOverlay"
    parent: Overlay.overlay
    width: Math.min(550, parent ? parent.width - 32 : 420)
    height: contentItem.implicitHeight + 24
    x: parent ? (parent.width - width) / 2 : 0
    y: 100
    visible: VoiceController.handsFreeInteraction
    modal: false
    focus: false
    closePolicy: Popup.NoAutoClose
    padding: 12
    background: InstrumentFrame {
        fill: Theme.panel; edge: VoiceController.lastError ? Theme.warning : Theme.accent
        radius: 14; highlighted: true
    }

    contentItem: ColumnLayout {
        spacing: 7
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Glyph { Layout.preferredWidth: 28; Layout.preferredHeight: 28; name: "voice"; ink: Theme.accent }
            TerminalText {
                Layout.fillWidth: true
                text: VoiceController.stateLabel
                color: VoiceController.lastError ? Theme.warning : Theme.success
            }
            TerminalText { visible: VoiceController.recording; text: VoiceController.elapsed; color: Theme.muted }
        }
        TerminalText {
            Layout.fillWidth: true
            text: VoiceController.message
            wrapMode: Text.Wrap
        }
        TerminalText {
            Layout.fillWidth: true
            visible: !!text
            text: VoiceController.recognizedCommand
            textFormat: Text.PlainText
            color: Theme.muted
            wrapMode: Text.Wrap
            maximumLineCount: 4
            elide: Text.ElideRight
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 5
            radius: 2
            color: Theme.border
            visible: VoiceController.recording
            Accessible.name: "Microphone activity"
            Rectangle {
                width: parent.width * VoiceController.level
                height: parent.height
                radius: 2
                color: Theme.success
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            TerminalButton {
                text: "Finish"
                visible: VoiceController.recording
                Accessible.name: "Finish recording"
                onClicked: VoiceController.pushToTalk()
            }
            TerminalButton {
                text: "Send"
                visible: VoiceController.state === VoiceController.Review
                Accessible.name: "Send reviewed transcript"
                onClicked: VoiceController.confirmWakeTranscript()
            }
            TerminalButton {
                text: "Try again"
                visible: VoiceController.retryAvailable || VoiceController.state === VoiceController.Review
                onClicked: VoiceController.retry()
            }
            TerminalButton {
                text: "View recommendations"
                visible: overlay.hasRecommendations
                onClicked: overlay.recommendationsRequested()
            }
            TerminalButton {
                text: "Cancel"
                Accessible.name: "Cancel voice interaction"
                onClicked: VoiceController.cancel()
            }
        }
    }
}
