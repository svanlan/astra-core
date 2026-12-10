import QtQuick
import QtQuick.Layouts
import Astra

ScreenPage {
    heading: "Terminals"
    description: "Persistent terminal identity and household mesh status"

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 22

        RowLayout {
            Layout.fillWidth: true
            spacing: 20

            AstraOrb {
                Layout.preferredWidth: 72
                Layout.preferredHeight: 72
                state: VoiceController.core.connected ? "idle" : "offline"
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                TerminalText {
                    text: VoiceController.core.terminalName || "Terminal"
                    font.family: Theme.display
                    font.pixelSize: 34
                    font.weight: Font.Light
                    font.letterSpacing: 1.4
                }
                StatusTag {
                    text: VoiceController.core.connected ? "CORE CONNECTED" : "CORE OFFLINE"
                    indicator: VoiceController.core.connected ? Theme.success : Theme.warning
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 28
            rowSpacing: 14

            ColumnLayout {
                spacing: 4
                TerminalText { text: "ACTIVE PROFILE"; font.pixelSize: 12; font.letterSpacing: 1.6; color: Theme.muted }
                TerminalText { text: VoiceController.core.profile || "Family"; font.pixelSize: 20; font.weight: Font.Medium }
            }
            ColumnLayout {
                spacing: 4
                TerminalText { text: "TERMINAL IDENTITY"; font.pixelSize: 12; font.letterSpacing: 1.6; color: Theme.muted }
                TerminalText { text: VoiceController.core.terminalId || "Unassigned"; technical: true; font.pixelSize: 16; color: Theme.cyan }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        TerminalText {
            Layout.fillWidth: true
            text: "Open RELAY to send conversations or displayed content, transfer playback, start an instant intercom, or broadcast a household announcement."
            color: Theme.muted
            wrapMode: Text.WordWrap
        }
    }
}
