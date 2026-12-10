pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — CORTEX Multi-Step Automation & Routine Command
Popup {
    id: panel
    property bool sentinel: false
    property var core: VoiceController.core
    readonly property var state: core.cortexState || ({})
    readonly property var plan: state.plan || ({})
    readonly property bool hasPlan: !!plan.id
    readonly property bool isRunning: plan.status === "running"
    readonly property bool canCancel: hasPlan && !["succeeded", "partial", "failed", "cancelled", "interrupted"].includes(plan.status)
    signal viewResult(var visual)

    width: Math.min(parent ? parent.width - 36 : 1020, 1020)
    height: Math.min(parent ? parent.height - 44 : 680, 680)
    anchors.centerIn: parent
    modal: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    padding: 26
    onSentinelChanged: if (sentinel) close()

    Overlay.modal: Rectangle { color: Qt.rgba(0.02, 0.04, 0.08, 0.82) }

    background: Rectangle {
        radius: 22
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0B1424" }
            GradientStop { position: 1.0; color: "#060B14" }
        }
        border.width: 1
        border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.36)
    }

    contentItem: ColumnLayout {
        spacing: 16

        // Header
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            AstraOrb {
                compact: true
                Layout.preferredWidth: 40; Layout.preferredHeight: 40
                stateName: panel.isRunning ? "executing" : panel.plan.status === "planned" ? "reasoning" : "idle"
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                TerminalText {
                    text: "CORTEX AUTOMATION"
                    font.family: Theme.display
                    font.pixelSize: 22
                    font.weight: Font.Medium
                    font.letterSpacing: 2.4
                }
                TerminalText {
                    text: "Plan, preview, and execute validated multi-step household actions."
                    font.pixelSize: 12
                    color: Theme.muted
                }
            }
            TerminalButton { text: "Close"; subtle: true; onClicked: panel.close() }
        }

        // Prompt composer bar
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 58
            radius: 16
            color: Qt.rgba(1, 1, 1, 0.035)
            border.width: 1
            border.color: instruction.activeFocus ? Theme.cyan : Qt.rgba(1, 1, 1, 0.12)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10; anchors.rightMargin: 10
                spacing: 10
                TerminalField {
                    id: instruction
                    Layout.fillWidth: true
                    placeholderText: "e.g. Dim living room to 40% and start a 15 minute timer"
                    Accessible.name: "Task instructions"
                }
                TerminalButton {
                    text: "Plan Task"
                    primary: true
                    enabled: !panel.sentinel && instruction.text.trim() !== ""
                    onClicked: panel.core.cortexRequest("plan", "", instruction.text)
                }
            }
        }

        TerminalText {
            Layout.fillWidth: true
            text: panel.state.error || (panel.plan.status === "awaiting_admin" ? "Open NEXUS → ASTRA Workspace → CORTEX to authorize this operational step." : (panel.plan.error || ""))
            visible: text !== ""
            wrapMode: Text.Wrap
            color: Theme.warning
            font.pixelSize: 13
        }

        // Main 2-column workspace: Active Plan Timeline (left 62%) + Routines & History (right 38%)
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 18

            // LEFT: Active Plan Stage
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: panel.width * 0.58
                radius: 18
                color: Qt.rgba(1, 1, 1, 0.025)
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.08)

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        TerminalText {
                            Layout.fillWidth: true
                            text: panel.plan.title || "No Active Plan"
                            font.family: Theme.display
                            font.pixelSize: 19
                            font.weight: Font.DemiBold
                            color: panel.hasPlan ? Theme.text : Theme.muted
                            elide: Text.ElideRight
                        }
                        Rectangle {
                            visible: !!panel.plan.status
                            height: 26; implicitWidth: stLbl.implicitWidth + 18; radius: 13
                            color: panel.isRunning ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.20)
                                 : panel.plan.status === "succeeded" ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.20)
                                 : Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.18)
                            border.width: 1
                            border.color: panel.isRunning ? Theme.cyan : panel.plan.status === "succeeded" ? Theme.success : Theme.violet
                            TerminalText {
                                id: stLbl; anchors.centerIn: parent
                                text: (panel.plan.status || "").replace(/_/g, " ").toUpperCase()
                                font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.0
                                color: panel.isRunning ? Theme.cyan : panel.plan.status === "succeeded" ? Theme.success : Theme.text
                            }
                        }
                    }

                    // Contextual plan actions (only show relevant buttons!)
                    RowLayout {
                        Layout.fillWidth: true
                        visible: panel.hasPlan
                        spacing: 8
                        TerminalButton {
                            objectName: "cortexStart"
                            primary: true
                            text: "Start Plan"
                            visible: panel.plan.status === "planned"
                            enabled: !panel.sentinel
                            onClicked: panel.core.cortexRequest("start", panel.plan.id)
                        }
                        TerminalButton {
                            primary: true
                            text: "Confirm Step"
                            visible: panel.plan.status === "awaiting_confirmation"
                            enabled: !panel.sentinel
                            onClicked: panel.core.cortexRequest("confirm", panel.plan.id)
                        }
                        TerminalButton {
                            text: "Modify"
                            subtle: true
                            visible: panel.plan.status === "planned"
                            enabled: instruction.text.trim() !== ""
                            onClicked: panel.core.cortexRequest("modify", panel.plan.id, instruction.text)
                        }
                        Item { Layout.fillWidth: true }
                        TerminalButton {
                            text: "Cancel"
                            subtle: true
                            visible: panel.canCancel
                            onClicked: { panel.core.cortexRequest("cancel", panel.plan.id); VoiceController.cancelCortexAction() }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.07) }

                    // Steps timeline
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentWidth: availableWidth
                        clip: true

                        ColumnLayout {
                            width: parent.width
                            spacing: 12

                            TerminalText {
                                visible: !(panel.plan.steps && panel.plan.steps.length > 0)
                                Layout.fillWidth: true
                                Layout.topMargin: 28
                                horizontalAlignment: Text.AlignHCenter
                                text: "Enter a multi-step instruction above or select a saved routine on the right."
                                color: Theme.muted
                                wrapMode: Text.Wrap
                                font.pixelSize: 14
                            }

                            Repeater {
                                model: panel.plan.steps || []
                                delegate: Rectangle {
                                    required property var modelData
                                    required property int index
                                    Layout.fillWidth: true
                                    implicitHeight: stepRow.implicitHeight + 20
                                    radius: 14
                                    color: Qt.rgba(1, 1, 1, 0.03)
                                    border.width: 1
                                    border.color: modelData.status === "succeeded" ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.45)
                                                : modelData.status === "running" ? Theme.cyan
                                                : Qt.rgba(1, 1, 1, 0.08)

                                    RowLayout {
                                        id: stepRow
                                        anchors.fill: parent; anchors.margins: 10; spacing: 12

                                        Rectangle {
                                            Layout.preferredWidth: 28; Layout.preferredHeight: 28; radius: 14
                                            Layout.alignment: Qt.AlignTop
                                            color: modelData.status === "succeeded" ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.22)
                                                 : modelData.status === "running" ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22)
                                                 : Qt.rgba(1, 1, 1, 0.06)
                                            border.color: modelData.status === "succeeded" ? Theme.success
                                                        : modelData.status === "running" ? Theme.cyan : Qt.rgba(1, 1, 1, 0.16)
                                            TerminalText {
                                                anchors.centerIn: parent
                                                text: modelData.status === "succeeded" ? "✓" : String(index + 1)
                                                font.pixelSize: 12; font.weight: Font.Bold
                                                color: modelData.status === "succeeded" ? Theme.success : Theme.text
                                            }
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            TerminalText {
                                                Layout.fillWidth: true; wrapMode: Text.Wrap
                                                text: modelData.text || ""
                                                font.pixelSize: 14; font.weight: Font.Medium
                                            }
                                            TerminalText {
                                                Layout.fillWidth: true; wrapMode: Text.Wrap
                                                color: Theme.muted; font.pixelSize: 12
                                                text: [
                                                    (modelData.status || "").replace(/_/g, " "),
                                                    modelData.depends_on?.length ? ("after step " + modelData.depends_on.map(i => i + 1).join(", ")) : "",
                                                    modelData.result || ""
                                                ].filter(Boolean).join(" · ")
                                            }
                                            TerminalButton {
                                                text: "View Result"
                                                subtle: true
                                                visible: !!modelData.visual
                                                onClicked: panel.viewResult(modelData.visual)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Save current plan as routine
                    RowLayout {
                        Layout.fillWidth: true
                        visible: panel.hasPlan
                        spacing: 8
                        TerminalField { id: routineName; Layout.fillWidth: true; placeholderText: "Save as routine name…"; Accessible.name: "Routine name" }
                        TerminalButton { text: "Save"; enabled: routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("save", panel.plan.id, routineName.text) }
                        TerminalButton { text: "Delete"; subtle: true; enabled: routineName.text.trim() !== ""; onClicked: panel.core.cortexRequest("delete", panel.plan.id, routineName.text) }
                    }
                }
            }

            // RIGHT: Saved Routines & Recent History
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: panel.width * 0.36
                radius: 18
                color: Qt.rgba(1, 1, 1, 0.025)
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.08)

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 16
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: parent.width
                        spacing: 12

                        TerminalText { text: "SAVED ROUTINES"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.cyan }
                        TerminalText {
                            visible: !(panel.state.routines && panel.state.routines.length > 0)
                            text: "No saved routines yet."
                            font.pixelSize: 13; color: Theme.muted
                        }
                        Repeater {
                            model: panel.state.routines || []
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 48; radius: 12
                                color: Qt.rgba(1, 1, 1, 0.035)
                                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.08)
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 8; spacing: 8
                                    TerminalText { text: modelData.name || "Routine"; Layout.fillWidth: true; font.pixelSize: 14; elide: Text.ElideRight }
                                    TerminalButton { text: "Load"; subtle: true; implicitHeight: 32; onClicked: panel.core.cortexRequest("routine", modelData.id) }
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.07); Layout.topMargin: 4 }

                        TerminalText { text: "RECENT TASKS"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.violet }
                        TerminalText {
                            visible: !(panel.state.history && panel.state.history.length > 0)
                            text: "No recent CORTEX tasks."
                            font.pixelSize: 13; color: Theme.muted
                        }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: panel.state.history || []
                                delegate: TerminalButton {
                                    required property var modelData
                                    subtle: true
                                    text: (modelData.id || "").slice(0, 8) + " · " + (modelData.status || "")
                                    onClicked: panel.core.cortexRequest("state", modelData.id)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
