pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Popup {
    id: panel
    property bool sentinel: false
    property var core: VoiceController.core
    readonly property var state: core.cortexState || ({})
    readonly property var plan: state.plan || ({})
    signal viewResult(var visual)
    width: Math.min(parent.width - 24, 1000)
    height: Math.min(parent.height - 24, 760)
    anchors.centerIn: parent
    modal: false
    closePolicy: Popup.CloseOnEscape
    padding: 20
    onSentinelChanged: if (sentinel) close()
    background: InstrumentFrame { fill: "#09121A"; edge: "#506475" }
    contentItem: ColumnLayout {
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            TerminalText { text: "CORTEX TASKS"; font.pixelSize: 26; Layout.fillWidth: true }
            TerminalButton { text: "Close"; onClicked: panel.close() }
        }
        TerminalText { Layout.fillWidth: true; text: "Review actions before starting. Cancellation prevents further actions; completed changes remain."; wrapMode: Text.Wrap; color: Theme.muted }
        TerminalText { Layout.fillWidth: true; text: panel.state.error || ""; visible: text !== ""; wrapMode: Text.Wrap; color: Theme.amber }
        TerminalField { id: instruction; Layout.fillWidth: true; placeholderText: "Plan actions, for example: turn on garage lights then start a 5 minute timer"; Accessible.name: "Task instructions" }
        Flow {
            Layout.fillWidth: true; spacing: 8
            TerminalButton { text: "Plan task"; enabled: !panel.sentinel && instruction.text.trim() !== ""; onClicked: panel.core.cortexRequest("plan", "", instruction.text) }
            TerminalButton { text: "Modify plan"; enabled: panel.plan.status === "planned" && instruction.text.trim() !== ""; onClicked: panel.core.cortexRequest("modify", panel.plan.id, instruction.text) }
            TerminalButton { objectName: "cortexStart"; text: "Start reviewed plan"; enabled: panel.plan.status === "planned" && !panel.sentinel; onClicked: panel.core.cortexRequest("start", panel.plan.id) }
            TerminalButton { text: "Confirm displayed step"; enabled: panel.plan.status === "awaiting_confirmation" && !panel.sentinel; onClicked: panel.core.cortexRequest("confirm", panel.plan.id) }
            TerminalButton { text: "Cancel task"; enabled: !!panel.plan.id && !["succeeded","partial","failed","cancelled","interrupted"].includes(panel.plan.status); onClicked: { panel.core.cortexRequest("cancel", panel.plan.id); VoiceController.cancelCortexAction() } }
        }
        TerminalText { Layout.fillWidth: true; text: (panel.plan.title || "No plan selected") + (panel.plan.status ? " · " + panel.plan.status.replace(/_/g," ") : ""); wrapMode: Text.Wrap; font.pixelSize: 21 }
        TerminalText { text: panel.plan.status === "awaiting_admin" ? "Open NEXUS → ASTRA Workspace → CORTEX to authorize the operational step." : (panel.plan.error || ""); visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap }
        ScrollView {
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            ColumnLayout {
                width: parent.width; spacing: 10
                Repeater {
                    model: panel.plan.steps || []
                    delegate: ColumnLayout {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        TerminalText { Layout.fillWidth: true; wrapMode: Text.Wrap; text: (index+1)+". "+modelData.text+" · "+modelData.status.replace(/_/g," ") }
                        TerminalText { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; text: (modelData.depends_on?.length ? "After steps " + modelData.depends_on.map(i => i+1).join(", ") + ". " : "") + (modelData.if_step != null ? "If step " + (modelData.if_step+1) + " " + modelData.if_status + ". " : "") + (modelData.result || "") }
                        TerminalButton { text: "View result"; visible: !!modelData.visual; onClicked: panel.viewResult(modelData.visual) }
                    }
                }
                TerminalText { text: "Saved routines"; font.pixelSize: 20 }
                Repeater {
                    model: panel.state.routines || []
                    delegate: RowLayout {
                        required property var modelData
                        TerminalText { text: modelData.name; Layout.fillWidth: true }
                        TerminalButton { text: "Review routine"; onClicked: panel.core.cortexRequest("routine", modelData.id) }
                    }
                }
                TerminalText { text: "Recent tasks"; font.pixelSize: 20 }
                Repeater {
                    model: panel.state.history || []
                    delegate: TerminalButton {
                        required property var modelData
                        text: modelData.id.slice(0,8) + " · " + modelData.status
                        onClicked: panel.core.cortexRequest("state", modelData.id)
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalField { id: routineName; Layout.fillWidth: true; placeholderText: "Routine name"; Accessible.name: "Routine name" }
            TerminalButton { text: "Save / replace routine"; enabled: !!panel.plan.id && routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("save", panel.plan.id, routineName.text) }
            TerminalButton { text: "Delete routine"; enabled: !!panel.plan.id && routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("delete", panel.plan.id, routineName.text) }
        }
    }
}
