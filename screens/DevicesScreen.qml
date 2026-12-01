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
            TerminalText { Layout.fillWidth: true; text: "Terminal handoff is upcoming. No remote terminals or transfer progress are simulated."; color: Theme.muted; wrapMode: Text.Wrap }
        }
    }
}
