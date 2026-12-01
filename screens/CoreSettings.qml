pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Panel {
    id: panel
    property string feedback
    readonly property var profiles: ["Command", "Media", "Lighting", "Bedside", "Primary Command", "Secondary Command"]

    component Field: TerminalField {
        implicitHeight: Theme.touch
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        leftPadding: 11
        rightPadding: 11
        font.family: Theme.mono
        color: Theme.phosphor
        placeholderTextColor: Theme.muted
        selectionColor: Theme.accentEdge
        background: Rectangle {
            color: Theme.rail
            border.color: parent.activeFocus ? Theme.accent : Theme.border
            radius: 2
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8
        TerminalText { micro: true; text: "ASTRA CORE AND TERMINAL" }
        TerminalText {
            Layout.fillWidth: true
            text: VoiceController.core.connectionStatus
            color: VoiceController.core.connected ? Theme.phosphor : Theme.accent
            wrapMode: Text.Wrap
        }
        TerminalText { micro: true; text: "CORE ADDRESS" }
        Field {
            id: url
            Accessible.name: "ASTRA Core address"
            text: VoiceController.core.address
            placeholderText: "http://localhost:8765"
            inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoPredictiveText
        }
        TerminalText { micro: true; text: "TERMINAL NAME" }
        Field {
            id: nameField
            Accessible.name: "Terminal name"
            text: VoiceController.core.terminalName
            maximumLength: 60
        }
        TerminalText { micro: true; text: "TERMINAL PROFILE" }
        TerminalSelect {
            id: profile
            Layout.fillWidth: true
            Accessible.name: "Terminal profile"
            model: panel.profiles
            currentIndex: Math.max(0, panel.profiles.indexOf(VoiceController.core.profile))
        }
        TerminalText { micro: true; text: Qt.platform.os === "android" ? "API TOKEN" : "API TOKEN  /  THIS SESSION" }
        Field {
            id: token
            Accessible.name: "Core API token"
            echoMode: TextInput.Password
            maximumLength: 256
            inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
        }
        TerminalText {
            Layout.fillWidth: true
            text: VoiceController.core.authenticationStatus
            wrapMode: Text.Wrap
            color: VoiceController.core.savedAuthentication ? Theme.phosphor : Theme.accent
        }
        TerminalText {
            Layout.fillWidth: true
            text: "Leave the token blank to reuse authentication for this address. A different address uses its own saved credentials."
            wrapMode: Text.Wrap
            micro: true
        }
        TerminalButton {
            Layout.fillWidth: true
            text: "Save and connect"
            primary: true
            onClicked: {
                panel.feedback = VoiceController.core.configure(url.text, nameField.text, profile.currentText, token.text)
                token.clear()
            }
        }
        TerminalButton {
            Layout.fillWidth: true
            text: "Forget Credentials for saved Core address"
            onClicked: {
                token.clear()
                panel.feedback = VoiceController.core.forgetCredentials()
            }
        }
        TerminalText {
            Layout.fillWidth: true
            visible: panel.feedback !== ""
            text: panel.feedback
            color: Theme.accent
            wrapMode: Text.Wrap
        }
        TerminalText {
            Layout.fillWidth: true
            text: "Terminal ID  /  " + VoiceController.core.terminalId
            micro: true
            wrapMode: Text.WrapAnywhere
        }
    }
}
