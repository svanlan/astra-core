import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id: tile
    heading: "AI CORE"
    status: core.ai?.preferences?.mode === "LOCAL_ONLY" ? "LOCAL" : core.ai?.preferences?.mode || ""
    TerminalText { Layout.fillWidth: true; text: tile.assistant.handsFree?.status || "Hands-free off"; color: tile.assistant.handsFree?.active ? Theme.cyan : Theme.muted; font.pixelSize: Theme.caption; elide: Text.ElideRight }
    Waveform { Layout.fillWidth: true; Layout.fillHeight: tile.compact; Layout.minimumHeight: 30; Layout.preferredHeight: 50; active: tile.assistant.recording; level: tile.assistant.level || 0 }
    RowLayout {
        Layout.fillWidth: true
        TerminalText { Layout.fillWidth: true; text: tile.assistant.stateLabel || "Unavailable"; font.pixelSize: 18; color: Theme.text; elide: Text.ElideRight }
        IconControl { glyphName: "voice"; Accessible.name: tile.assistant.recording ? "Stop recording" : "Start voice capture"; enabled: !!tile.assistant.available && (!tile.assistant.busy || tile.assistant.stateLabel === "SPEAKING") && !tile.assistant.requesting; onClicked: tile.assistant.pushToTalk() }
        IconControl { glyphName: "arrow"; Accessible.name: "Open AI console"; onClicked: tile.navigate("voice") }
    }
    RowLayout {
        visible: !tile.compact
        Layout.fillWidth: true
        TerminalField {
            id: prompt; objectName: "homePrompt"; Layout.fillWidth: true
            placeholderText: "Ask ASTRA"; Accessible.name: "Quick message to ASTRA"; maximumLength: 3000
            enabled: tile.core.connected && !tile.assistant.busy && !tile.assistant.recording
            onAccepted: if (text.trim()) { tile.assistant.sendText(text,false); clear() }
        }
        IconControl { glyphName: "arrow"; Accessible.name: "Send using saved AI mode"; enabled: prompt.enabled && prompt.text.trim().length>0; onClicked: {tile.assistant.sendText(prompt.text,false);prompt.clear()} }
    }
}
