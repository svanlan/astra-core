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

    width: Math.min(parent.width - 32, 980)
    height: Math.min(parent.height - 32, 720)
    anchors.centerIn: parent
    modal: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    padding: 24
    onSentinelChanged: if (sentinel) close()

    Overlay.modal: Rectangle { color: Qt.rgba(0.02, 0.04, 0.08, 0.78) }

    background: Rectangle {
        radius: 20
        color: "#09101B"
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)
    }

    contentItem: ColumnLayout {
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            AstraOrb { Layout.preferredWidth: 34; Layout.preferredHeight: 34; state: panel.plan.status === "running" ? "thinking" : "idle" }
            TerminalText {
                text: "CORTEX AUTOMATION"
                font.family: Theme.display
                font.pixelSize: 22
                font.letterSpacing: 2.0
                Layout.fillWidth: true
            }
            TerminalButton { text: "Close"; subtle: true; onClicked: panel.close() }
        }

        TerminalText {
            Layout.fillWidth: true
            text: "Review multi-step actions before execution. Cancelling halts remaining steps while preserving completed changes."
            wrapMode: Text.Wrap
            font.pixelSize: 14
            color: Theme.muted
        }

        TerminalText {
            Layout.fillWidth: true
            text: panel.state.error || ""
            visible: text !== ""
            wrapMode: Text.Wrap
            color: Theme.warning
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            TerminalField {
                id: instruction
                Layout.fillWidth: true
                placeholderText: "Describe a multi-step task, e.g. dim living room to 40% then start a 15 minute timer"
                Accessible.name: "Task instructions"
            }
            TerminalButton {
                text: "Plan Task"
                primary: true
                enabled: !panel.sentinel && instruction.text.trim() !== ""
                onClicked: panel.core.cortexRequest("plan", "", instruction.text)
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: 8
            TerminalButton { text: "Modify Plan"; enabled: panel.plan.status === "planned" && instruction.text.trim() !== ""; onClicked: panel.core.cortexRequest("modify", panel.plan.id, instruction.text) }
            TerminalButton { objectName: "cortexStart"; primary: true; text: "Start Plan"; enabled: panel.plan.status === "planned" && !panel.sentinel; onClicked: panel.core.cortexRequest("start", panel.plan.id) }
            TerminalButton { primary: true; text: "Confirm Step"; enabled: panel.plan.status === "awaiting_confirmation" && !panel.sentinel; onClicked: panel.core.cortexRequest("confirm", panel.plan.id) }
            TerminalButton { text: "Cancel Task"; enabled: !!panel.plan.id && !["succeeded", "partial", "failed", "cancelled", "interrupted"].includes(panel.plan.status); onClicked: { panel.core.cortexRequest("cancel", panel.plan.id); VoiceController.cancelCortexAction() } }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        RowLayout {
            Layout.fillWidth: true
            TerminalText {
                Layout.fillWidth: true
                text: (panel.plan.title || "No active plan") + (panel.plan.status ? " · " + panel.plan.status.replace(/_/g, " ").toUpperCase() : "")
                wrapMode: Text.Wrap
                font.pixelSize: 18
                font.weight: Font.DemiBold
                color: panel.plan.status ? Theme.cyan : Theme.muted
            }
        }

        TerminalText {
            text: panel.plan.status === "awaiting_admin" ? "Open NEXUS → ASTRA Workspace → CORTEX to authorize this operational step." : (panel.plan.error || "")
            visible: text !== ""
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.accent
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ColumnLayout {
                width: parent.width
                spacing: 12

                Repeater {
                    model: panel.plan.steps || []
                    delegate: RowLayout {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        spacing: 12

                        Rectangle {
                            Layout.preferredWidth: 26; Layout.preferredHeight: 26; radius: 13
                            Layout.alignment: Qt.AlignTop
                            color: modelData.status === "succeeded" ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.2)
                                 : modelData.status === "running" ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.2)
                                 : Qt.rgba(1, 1, 1, 0.06)
                            border.color: modelData.status === "succeeded" ? Theme.success
                                        : modelData.status === "running" ? Theme.cyan : Qt.rgba(1, 1, 1, 0.16)
                            TerminalText {
                                anchors.centerIn: parent
                                text: String(index + 1)
                                font.pixelSize: 12
                                color: modelData.status === "succeeded" ? Theme.success : Theme.text
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            TerminalText { Layout.fillWidth: true; wrapMode: Text.Wrap; text: modelData.text + " · " + modelData.status.replace(/_/g, " ") }
                            TerminalText {
                                Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 13
                                visible: text !== ""
                                text: (modelData.depends_on?.length ? "After steps " + modelData.depends_on.map(i => i + 1).join(", ") + ". " : "")
                                    + (modelData.if_step != null ? "If step " + (modelData.if_step + 1) + " " + modelData.if_status + ". " : "")
                                    + (modelData.result || "")
                            }
                            TerminalButton { text: "View result"; visible: !!modelData.visual; onClicked: panel.viewResult(modelData.visual) }
                        }
                    }
                }

                TerminalText { text: "SAVED ROUTINES"; font.pixelSize: 12; font.letterSpacing: 1.6; color: Theme.muted; Layout.topMargin: 8 }
                Repeater {
                    model: panel.state.routines || []
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        TerminalText { text: modelData.name; Layout.fillWidth: true }
                        TerminalButton { text: "Review"; onClicked: panel.core.cortexRequest("routine", modelData.id) }
                    }
                }

                TerminalText { text: "RECENT TASKS"; font.pixelSize: 12; font.letterSpacing: 1.6; color: Theme.muted; Layout.topMargin: 6 }
                Flow {
                    Layout.fillWidth: true; spacing: 8
                    Repeater {
                        model: panel.state.history || []
                        delegate: TerminalButton {
                            required property var modelData
                            text: modelData.id.slice(0, 8) + " · " + modelData.status
                            onClicked: panel.core.cortexRequest("state", modelData.id)
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            TerminalField { id: routineName; Layout.fillWidth: true; placeholderText: "Routine name"; Accessible.name: "Routine name" }
            TerminalButton { text: "Save Routine"; enabled: !!panel.plan.id && routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("save", panel.plan.id, routineName.text) }
            TerminalButton { text: "Delete"; enabled: !!panel.plan.id && routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("delete", panel.plan.id, routineName.text) }
        }
    }
}
