pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Panel {
    id: panel
    readonly property var core: VoiceController.core
    readonly property var preferences: core.ai.preferences || ({})
    readonly property var cloudModels: core.ai.cloud_models || []
    readonly property var modes: ["AUTO", "LOCAL_ONLY", "GPT_ONLY"]
    readonly property bool ready: core.connected && !!core.ai.preferences && !core.aiBusy
                                  && !VoiceController.busy && !VoiceController.recording

    ColumnLayout {
        anchors.fill: parent
        spacing: 10
        TerminalText { text: "AI Settings"; font.pixelSize: 23; font.weight: Font.DemiBold }
        TerminalText { micro: true; text: "INTELLIGENCE MODE" }
        TerminalSelect {
            id: mode
            Layout.fillWidth: true
            Accessible.name: "Intelligence mode"
            model: ["Auto / local first", "Local Only", "GPT Only"]
            currentIndex: Math.max(0, panel.modes.indexOf(panel.preferences.mode || "AUTO"))
            enabled: panel.ready
        }
        ToggleRow {
            id: cloud
            Layout.fillWidth: true
            text: "Allow automatic GPT routing"
            checked: panel.preferences.cloud_allowed === true
            enabled: panel.ready
        }
        ToggleRow {
            id: cloudContext
            Layout.fillWidth: true
            text: "Include bounded conversation context in GPT requests"
            checked: panel.preferences.cloud_context === true
            enabled: panel.ready && cloud.checked
        }
        ToggleRow {
            id: memory
            Layout.fillWidth: true
            text: "Keep conversation history on Core"
            checked: panel.preferences.memory_enabled !== false
            enabled: panel.ready
        }
        TerminalText { micro: true; text: "RESPONSE VERBOSITY" }
        TerminalSelect {
            id: verbosity
            Layout.fillWidth: true
            Accessible.name: "AI response verbosity"
            model: ["Concise", "Balanced", "Detailed"]
            currentIndex: Math.max(0, ["Concise", "Balanced", "Detailed"].indexOf(panel.preferences.verbosity || "Balanced"))
            enabled: panel.ready
        }
        TerminalText { micro: true; text: "SAVED SCENE NAMES  /  COMMA SEPARATED" }
        TerminalField {
            id: scenes
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            implicitHeight: Theme.touch
            maximumLength: 1000
            Accessible.name: "Named scenes"
            text: (panel.preferences.named_scenes || []).join(", ")
            color: Theme.phosphor
            padding: 10
            background: Rectangle { color: Theme.rail; border.color: Theme.border }
            enabled: panel.ready
        }
        TerminalText {
            Layout.fillWidth: true
            color: Theme.muted
            wrapMode: Text.Wrap
            text: "Voice and output are saved with these preferences. Scene names are labels only."
        }
        TerminalButton {
            Layout.fillWidth: true
            text: "Save AI preferences"
            primary: true
            enabled: panel.ready
            onClicked: panel.core.saveAiPreferences({
                mode: panel.modes[mode.currentIndex],
                cloud_allowed: cloud.checked,
                cloud_context: cloudContext.checked,
                cloud_model: panel.cloudModels.length > 0 ? cloudModel.currentText : "",
                memory_enabled: memory.checked,
                verbosity: verbosity.currentText,
                voice: panel.core.selectedVoice,
                audio_output: VoiceController.outputOptions[VoiceController.outputIndex],
                named_scenes: scenes.text.split(",").map(name => name.trim()).filter(name => name.length > 0)
            })
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        TerminalText { micro: true; text: "PROVIDERS CONFIGURED ON CORE" }
        TerminalText {
            Layout.fillWidth: true
            wrapMode: Text.WrapAnywhere
            text: "Ollama  /  " + (panel.core.ai.local_model || "No model configured")
                  + "\n" + (panel.core.ai.ollama_url || "Core address unavailable")
        }
        TerminalText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: (panel.core.ai.cloud_provider || "Cloud") + (panel.core.ai.cloud_available ? "" : "  /  unavailable")
        }
        TerminalSelect {
            id: cloudModel
            Layout.fillWidth: true
            Accessible.name: "Cloud model"
            model: panel.cloudModels.length > 0 ? panel.cloudModels : ["No model configured"]
            currentIndex: Math.max(0, panel.cloudModels.indexOf(panel.preferences.cloud_model || ""))
            enabled: panel.ready && panel.cloudModels.length > 1
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalButton {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: "Test local AI"
                enabled: panel.ready
                onClicked: panel.core.aiOperation("test_local")
            }
            TerminalButton {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: "Test cloud AI"
                enabled: panel.ready && panel.preferences.cloud_allowed === true
                         && panel.preferences.mode !== "LOCAL_ONLY"
                onClicked: panel.core.aiOperation("test_cloud")
            }
        }
        TerminalText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: panel.core.aiBusy ? "Contacting Core…" : panel.core.aiStatus
            color: Theme.muted
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalButton {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: "Clear history"
                enabled: panel.ready
                onClicked: clearHistory.open()
            }
            TerminalButton {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: "Clear preferences"
                enabled: panel.ready
                onClicked: clearPrefs.open()
            }
        }
    }
    TerminalDialog {
        id: clearHistory
        anchors.centerIn: Overlay.overlay
        modal: true
        title: "Delete stored conversations for this terminal?"
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: panel.core.aiOperation("clear_history")
    }
    TerminalDialog {
        id: clearPrefs
        anchors.centerIn: Overlay.overlay
        modal: true
        title: "Clear this terminal’s stored AI preferences?"
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: panel.core.aiOperation("clear_preferences")
    }
}
