import QtQuick
import QtQuick.Layouts
import Astra

ColumnLayout {
    id: transport
    required property Playback deck
    property bool allowFullscreen: false
    signal fullscreenRequested
    spacing: 4

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        TerminalText { micro: true; text: transport.deck.timecode(transport.deck.position) }
        TerminalSlider {
            Layout.fillWidth: true
            from: 0
            to: transport.deck.current.duration
            stepSize: 1
            value: transport.deck.position
            Accessible.name: "Playback position"
            onMoved: transport.deck.seek(value)
        }
        TerminalText { micro: true; text: transport.deck.timecode(transport.deck.current.duration) }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6
        TerminalButton {
            text: "|‹"
            Accessible.name: "Previous title"
            onClicked: transport.deck.step(-1)
        }
        TerminalButton {
            Layout.fillWidth: true
            Layout.maximumWidth: 152
            text: transport.deck.playing ? "Pause" : "Play"
            primary: true
            onClicked: transport.deck.toggle()
        }
        TerminalButton {
            text: "›|"
            Accessible.name: "Next title"
            onClicked: transport.deck.step(1)
        }
        Item { Layout.fillWidth: true }
        TerminalButton {
            visible: transport.allowFullscreen
            glyphName: "expand"
            Accessible.name: "Fullscreen playback preview"
            onClicked: transport.fullscreenRequested()
        }
    }
}
