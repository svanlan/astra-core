import QtQuick
import QtQuick.Layouts
import QtCore as Core
import Astra

Panel {
    id: panel
    implicitHeight: controls.implicitHeight + topPadding + bottomPadding
    Core.Settings {
        id: voiceExtras
        category: "VoiceExtras"
        property bool chimes: true
        property int followUpSeconds: 0
        property bool audioDucking: true
    }

    ColumnLayout {
        id: controls
        anchors.fill: parent
        spacing: 8
        TerminalText { micro: true; text: "MICROPHONE INPUT" }
        TerminalSelect {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Accessible.name: "Microphone device"
            model: VoiceController.inputOptions
            currentIndex: VoiceController.inputIndex
            enabled: VoiceController.available && !VoiceController.recording && !VoiceController.requesting
            onActivated: index => VoiceController.selectInput(index)
        }
        ToggleRow {
            Layout.fillWidth: true
            text: "Fast English transcription"
            checked: VoiceController.core.fastEnglish
            onToggled: VoiceController.core.fastEnglish = checked
        }
        TerminalText { micro: true; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Turn off for automatic language detection. Fast mode uses a preinstalled local English model; Core falls back to its configured model if unavailable." }
        TerminalText { micro: true; text: "SPEECH OUTPUT" }
        TerminalSelect {
            Layout.fillWidth: true
            Accessible.name: "Speech output device"
            model: VoiceController.outputOptions
            currentIndex: VoiceController.outputIndex
            enabled: !VoiceController.busy && !VoiceController.recording
            onActivated: index => VoiceController.selectOutput(index)
        }
        TerminalText { micro: true; text: "SYNTHESIZED VOICE" }
        TerminalSelect {
            Layout.fillWidth: true
            Accessible.name: "Synthesized voice"
            model: VoiceController.core.voices.length ? VoiceController.core.voices : ["Connect to ASTRA Core"]
            currentIndex: Math.max(0, VoiceController.core.voices.indexOf(VoiceController.core.selectedVoice))
            enabled: VoiceController.core.voices.length > 0 && !VoiceController.busy
            onActivated: VoiceController.core.chooseVoice(currentText)
        }
        TerminalText { micro: true; text: "SPEAKING RATE  /  " + VoiceController.speechRate.toFixed(2) + "×" }
        TerminalSlider {
            Layout.fillWidth: true
            Accessible.name: "Speaking rate"
            from: 0.65
            to: 1.5
            stepSize: 0.05
            value: VoiceController.speechRate
            onMoved: VoiceController.speechRate = value
        }
        TerminalText { micro: true; text: "VOICE VOLUME  /  " + VoiceController.speechVolume + "%" }
        TerminalSlider {
            Layout.fillWidth: true
            Accessible.name: "Voice volume"
            from: 0
            to: 100
            stepSize: 1
            value: VoiceController.speechVolume
            onMoved: VoiceController.speechVolume = value
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        ToggleRow {
            Layout.fillWidth: true
            text: "Hands-free listening / ASTRA"
            checked: VoiceController.handsFree.enabled
            onToggled: VoiceController.handsFree.enabled = checked
        }
        TerminalText { Layout.fillWidth: true; text: VoiceController.handsFree.status; color: VoiceController.handsFree.active ? Theme.cyan : Theme.muted; wrapMode: Text.Wrap }
        TerminalText { Layout.fillWidth: true; text: "Listens on this tablet while ASTRA is visible. Ambient audio stays on the tablet. Say ASTRA, stop talking to interrupt speech."; micro: true; wrapMode: Text.Wrap }
        TerminalText { micro: true; text: "HANDS-FREE MICROPHONE PROCESSING" }
        TerminalSelect {
            Layout.fillWidth: true
            Accessible.name: "Hands-free microphone processing"
            model: ["Speech recognition", "Communication / echo control", "Rear microphone"]
            currentIndex: VoiceController.handsFree.microphoneMode
            onActivated: index => VoiceController.handsFree.microphoneMode = index
        }
        TerminalText { micro: true; text: "WAKE SENSITIVITY / " + VoiceController.handsFree.sensitivity }
        TerminalSlider { Layout.fillWidth: true; from: 0; to: 100; stepSize: 5; value: VoiceController.handsFree.sensitivity; Accessible.name: "ASTRA wake sensitivity"; onMoved: VoiceController.handsFree.sensitivity = value }
        TerminalText { micro: true; text: "TERMINAL PRIORITY / " + VoiceController.handsFree.priority }
        TerminalSlider { Layout.fillWidth: true; from: 0; to: 10; stepSize: 1; value: VoiceController.handsFree.priority; Accessible.name: "Wake response priority"; onMoved: VoiceController.handsFree.priority = value }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        TerminalText { micro: true; text: "CONVERSATION & AUDIO BEHAVIOR" }
        ToggleRow {
            Layout.fillWidth: true
            text: "Wake and stop confirmation chimes"
            checked: voiceExtras.chimes
            onToggled: voiceExtras.chimes = checked
        }
        ToggleRow {
            Layout.fillWidth: true
            text: "Duck media volume during voice responses"
            checked: voiceExtras.audioDucking
            onToggled: voiceExtras.audioDucking = checked
        }
        TerminalText { micro: true; text: "FOLLOW-UP LISTENING WINDOW" }
        TerminalSelect {
            Layout.fillWidth: true
            readonly property var windows: [0, 5, 10]
            model: ["Off (require wake word)", "5 seconds after reply", "10 seconds after reply"]
            currentIndex: Math.max(0, windows.indexOf(voiceExtras.followUpSeconds))
            Accessible.name: "Follow-up listening window"
            onActivated: index => voiceExtras.followUpSeconds = windows[index]
        }
    }
}
