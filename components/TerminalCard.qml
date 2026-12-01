import QtQuick
import QtQuick.Layouts
import Astra

Panel {
    id: card
    required property string terminalName
    required property string roleName
    required property string statusText
    property bool activeTerminal: false
    highlighted: activeTerminal

    ColumnLayout {
        anchors.fill: parent
        spacing: 9
        Glyph {
            name: "devices"
            Layout.preferredWidth: 30
            Layout.preferredHeight: 30
            ink: card.activeTerminal ? Theme.accent : Theme.secondary
        }
        TerminalText {
            Layout.fillWidth: true
            text: card.terminalName
            font.pixelSize: 23
            font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
        TerminalText { text: card.roleName; micro: true }
        StatusTag {
            text: card.statusText
            indicator: card.activeTerminal ? Theme.phosphor : Theme.muted
        }
    }
}
