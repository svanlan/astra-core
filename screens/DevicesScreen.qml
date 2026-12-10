import QtQuick
import QtQuick.Layouts
import Astra
ScreenPage {
    heading: "Terminals"
    description: "This installation / persistent terminal identity"
    Panel {
        Layout.fillWidth: true
        ColumnLayout {
            anchors.fill: parent; spacing: Theme.gap
            TerminalText { text: VoiceController.core.terminalName; font.pixelSize: 28 }
            StatusTag { text: VoiceController.core.connected ? "CORE CONNECTED" : "CORE OFFLINE"; indicator: VoiceController.core.connected ? Theme.success : Theme.warning }
            TerminalText { Layout.fillWidth: true; text: "Profile / " + VoiceController.core.profile + "\nIdentity / " + VoiceController.core.terminalId; technical: true; wrapMode: Text.Wrap }
            TerminalText { Layout.fillWidth: true; text: "Open RELAY to send conversations or displayed content, move supported playback, call another terminal or send an announcement. Receiving terminals confirm handoffs."; color: Theme.muted; wrapMode: Text.Wrap }
        }
    }
}
