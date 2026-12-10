pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Item {
    id: screen
    component RecommendationPoster: Item {
        id: poster
        property string path: ""
        property string thumbnail: ""
        onPathChanged: {
            thumbnail = ""
            if (path && (path.startsWith("file://") || path.startsWith("qrc:"))) { thumbnail = path; return }
            if (path) VoiceController.core.fetchCinemaArtwork(path)
        }
        Component.onCompleted: {
            if (path && (path.startsWith("file://") || path.startsWith("qrc:"))) thumbnail = path
        }
        Connections {
            target: VoiceController.core
            ignoreUnknownSignals: true
            function onCinemaArtworkReady(path, url) {
                if (path === poster.path) poster.thumbnail = url
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: 8
            color: "#09121C"
            clip: true
            Image {
                anchors.fill: parent
                source: poster.thumbnail
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
            }
        }
    }

    signal openVoiceSettings
    signal cinemaRequested(var item, bool play)

    readonly property var ai: VoiceController.core.ai
    readonly property bool canSend: !VoiceController.recording && !VoiceController.busy && !VoiceController.requesting && !VoiceController.core.aiBusy
    readonly property bool cloudAllowed: !!(ai.cloud_available && ai.preferences?.cloud_allowed && ai.preferences.mode !== "LOCAL_ONLY")
    readonly property string orbState: !VoiceController.core.connected ? "offline"
        : VoiceController.recording ? "listening"
        : VoiceController.stateLabel === "SPEAKING" ? "speaking"
        : (VoiceController.busy || VoiceController.core.aiBusy) ? "thinking"
        : "idle"

    function send(cloud) {
        if (canSend && composer.text.trim()) {
            VoiceController.sendText(composer.text, cloud)
            composer.clear()
        }
    }

    // Continuous atmospheric Obsidian/Violet backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.background }
            GradientStop { position: 0.6; color: "#070C17" }
            GradientStop { position: 1.0; color: "#050710" }
        }
    }

    // Soft ambient Glacier aura behind ASTRA intelligence presence
    Rectangle {
        width: 420; height: 420; radius: 210
        x: 30; y: parent.height * 0.12
        color: screen.orbState === "listening" ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.08)
             : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.06)
        visible: AppearanceSettings.decorations
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 28
        anchors.rightMargin: 28
        anchors.topMargin: 18
        anchors.bottomMargin: 14
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 28

            // LEFT INTELLIGENCE PRESENCE COLUMN (wide landscape)
            ColumnLayout {
                Layout.fillWidth: false
                Layout.preferredWidth: 270
                Layout.minimumWidth: 250
                Layout.maximumWidth: 280
                Layout.fillHeight: true
                visible: screen.width >= 900
                spacing: 10

                // Interactive live ASTRA orb
                Item {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: screen.height < 850 ? 112 : 140
                    Layout.preferredHeight: screen.height < 850 ? 112 : 140

                    AstraOrb {
                        anchors.fill: parent
                        state: screen.orbState
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        enabled: !VoiceController.requesting && (!VoiceController.busy || VoiceController.stateLabel === "SPEAKING") && !VoiceController.core.aiBusy
                        onClicked: VoiceController.pushToTalk()
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    TerminalText {
                        Layout.alignment: Qt.AlignHCenter
                        text: "ASTRA"
                        font.family: Theme.display
                        font.pixelSize: 28
                        font.weight: Font.Light
                        font.letterSpacing: 4.0
                    }
                    TerminalText {
                        Layout.alignment: Qt.AlignHCenter
                        text: VoiceController.recording ? ("LISTENING · " + VoiceController.elapsed)
                            : VoiceController.stateLabel === "SPEAKING" ? "SPEAKING"
                            : VoiceController.busy ? "THINKING"
                            : VoiceController.core.connected ? "READY · TAP ORB TO SPEAK"
                            : "CORE OFFLINE"
                        font.pixelSize: 12
                        font.letterSpacing: 1.4
                        color: VoiceController.recording ? Theme.accent : Theme.cyan
                    }
                }

                Waveform {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    visible: VoiceController.recording || VoiceController.stateLabel === "SPEAKING"
                    active: VoiceController.recording
                    level: VoiceController.level
                }

                TerminalText {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: VoiceController.message || ""
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    font.pixelSize: 13
                    color: Theme.muted
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    TerminalText { text: "ROUTING"; font.pixelSize: 11; font.letterSpacing: 1.6; color: Theme.muted }
                    TerminalText {
                        Layout.fillWidth: true
                        text: (screen.ai.preferences?.mode || "LOCAL_FIRST").replace(/_/g, " ")
                        font.pixelSize: 15
                        font.weight: Font.Medium
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        text: screen.ai.local_model || "Qwen3 4B · Local"
                        font.pixelSize: 13
                        color: Theme.muted
                        elide: Text.ElideRight
                    }
                }

                Item { Layout.fillHeight: true }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    TerminalButton { Layout.fillWidth: true; implicitHeight: 40; subtle: true; alignLeft: true; glyphName: "search"; text: "Memory & Recall"; enabled: screen.canSend; onClicked: { VoiceController.core.searchMemory(); memoryDialog.open() } }
                    TerminalButton { Layout.fillWidth: true; implicitHeight: 40; subtle: true; alignLeft: true; glyphName: "voice"; text: "Voice & AI Settings"; onClicked: screen.openVoiceSettings() }
                    TerminalButton { Layout.fillWidth: true; implicitHeight: 40; subtle: true; alignLeft: true; glyphName: "refresh"; text: "New Session"; enabled: screen.canSend && VoiceController.core.connected; onClicked: VoiceController.core.aiOperation("reset") }
                    TerminalButton { Layout.fillWidth: true; implicitHeight: 40; subtle: true; alignLeft: true; glyphName: "stop"; text: "Clear History"; enabled: screen.canSend && VoiceController.core.connected; onClicked: clearHistory.open() }
                }
            }

            // Hairline vertical separator
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                visible: screen.width >= 900
                color: Qt.rgba(1, 1, 1, 0.08)
            }

            // RIGHT CONTINUOUS INTELLIGENCE STREAM
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ListView {
                    id: conversation
                    anchors.fill: parent
                    clip: true
                    spacing: 22
                    model: VoiceController.history
                    property bool followLatest: true
                    function showLatest() { if (followLatest && !moving) Qt.callLater(() => { forceLayout(); positionViewAtEnd() }) }
                    onCountChanged: showLatest()
                    onContentHeightChanged: showLatest()
                    onMovementStarted: followLatest = false
                    onMovementEnded: followLatest = atYEnd
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    delegate: ColumnLayout {
                        id: turn
                        required property int index
                        required property var modelData
                        width: conversation.width
                        spacing: 14

                        // User prompt — sleek right-aligned glass pill
                        Rectangle {
                            Layout.alignment: Qt.AlignRight
                            Layout.preferredWidth: Math.min(conversation.width * 0.78, 680)
                            implicitHeight: userText.implicitHeight + 24
                            radius: 16
                            color: Qt.rgba(1, 1, 1, 0.06)
                            border.color: Qt.rgba(1, 1, 1, 0.10)
                            TerminalText {
                                id: userText
                                anchors.fill: parent
                                anchors.margins: 12
                                text: turn.modelData.heard || ""
                                font.pixelSize: 17
                                wrapMode: Text.Wrap
                            }
                        }

                        // ASTRA intelligence response — continuous borderless editorial block with Glacier hairline
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 14

                            Rectangle {
                                Layout.preferredWidth: 3
                                Layout.fillHeight: true
                                radius: 2
                                color: Theme.cyan
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    TerminalText {
                                        text: "ASTRA · " + (turn.modelData.provider === "ollama" ? "LOCAL" : turn.modelData.provider === "openai" ? "CLOUD" : turn.modelData.provider === "local_tool" ? "ACTION" : (turn.modelData.provider || "CORE").toUpperCase())
                                            + (turn.modelData.model ? (" · " + turn.modelData.model) : "")
                                        font.pixelSize: 12
                                        font.letterSpacing: 1.2
                                        color: Theme.cyan
                                    }
                                    Item { Layout.fillWidth: true }
                                    IconControl {
                                        glyphName: "audio"
                                        Accessible.name: "Play ASTRA reply"
                                        enabled: screen.canSend
                                        onClicked: VoiceController.speakResponse(turn.modelData.response)
                                    }
                                }

                                TerminalText {
                                    Layout.fillWidth: true
                                    text: turn.modelData.response || ""
                                    font.pixelSize: 19
                                    lineHeight: 1.32
                                    wrapMode: Text.Wrap
                                }

                                TerminalText {
                                    Layout.fillWidth: true
                                    visible: !!turn.modelData.tool
                                    text: turn.modelData.tool ? ("ACTION · " + turn.modelData.tool.name.toUpperCase() + " · " + turn.modelData.tool.status.replace(/_/g, " ").toUpperCase()) : ""
                                    font.pixelSize: 12
                                    font.letterSpacing: 1.0
                                    color: Theme.accent
                                }

                                RowLayout {
                                    visible: turn.modelData.tool?.status === "confirmation_required"
                                    spacing: 10
                                    TerminalButton { objectName: "confirmAssistantAction"; primary: true; text: "Confirm"; enabled: screen.canSend; onClicked: VoiceController.confirmAction(turn.modelData.tool.confirmation.id, true) }
                                    TerminalButton { text: "Cancel"; enabled: screen.canSend; onClicked: VoiceController.confirmAction(turn.modelData.tool.confirmation.id, false) }
                                }

                                Repeater {
                                    model: turn.modelData.tool?.name === "cinema" ? turn.modelData.tool.items || [] : []
                                    delegate: Rectangle {
                                        id: recCard
                                        required property var modelData
                                        Layout.fillWidth: true
                                        implicitHeight: recRow.implicitHeight + 20
                                        radius: 14
                                        color: Qt.rgba(1, 1, 1, 0.035)
                                        border.color: Qt.rgba(1, 1, 1, 0.08)
                                        RowLayout {
                                            id: recRow
                                            anchors.fill: parent
                                            anchors.margins: 10
                                            spacing: 14
                                            RecommendationPoster {
                                                Layout.preferredWidth: 66
                                                Layout.preferredHeight: 98
                                                path: recCard.modelData.artwork_url || ""
                                            }
                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 6
                                                TerminalText {
                                                    Layout.fillWidth: true
                                                    text: [recCard.modelData.name, recCard.modelData.year,
                                                           recCard.modelData.duration ? Math.round(recCard.modelData.duration / 60000) + " min" : ""].filter(Boolean).join(" · ")
                                                    font.pixelSize: 17
                                                    font.weight: Font.DemiBold
                                                    textFormat: Text.PlainText
                                                    wrapMode: Text.Wrap
                                                }
                                                TerminalText {
                                                    Layout.fillWidth: true
                                                    text: recCard.modelData.reason || ""
                                                    font.pixelSize: 14
                                                    textFormat: Text.PlainText
                                                    wrapMode: Text.Wrap
                                                    visible: !!text
                                                    color: Theme.muted
                                                }
                                                RowLayout {
                                                    spacing: 8
                                                    TerminalButton {
                                                        text: "Details"
                                                        Accessible.name: "Details for " + recCard.modelData.name
                                                        onClicked: screen.cinemaRequested(recCard.modelData, false)
                                                    }
                                                    TerminalButton {
                                                        primary: true
                                                        visible: ["movie", "episode"].includes(recCard.modelData.type)
                                                        text: recCard.modelData.position > 0 && recCard.modelData.position < recCard.modelData.duration ? "Resume" : "Play"
                                                        Accessible.name: text + " " + recCard.modelData.name
                                                        onClicked: screen.cinemaRequested(recCard.modelData, true)
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }

                                TerminalButton {
                                    text: "More matches"
                                    visible: !!turn.modelData.tool?.more && turn.index === conversation.count - 1
                                    enabled: screen.canSend
                                    onClicked: VoiceController.sendText("Show me more", false)
                                }
                            }
                        }
                    }

                    // Empty state — clean intelligence prompt suggestions
                    ColumnLayout {
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 40, 520)
                        visible: conversation.count === 0
                        spacing: 14

                        TerminalText {
                            Layout.fillWidth: true
                            text: "How can I help?"
                            font.family: Theme.display
                            font.pixelSize: 32
                            font.weight: Font.Light
                            horizontalAlignment: Text.AlignHCenter
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: "Say ASTRA, tap the orb, or type a household command, question, or media request."
                            horizontalAlignment: Text.AlignHCenter
                            color: Theme.muted
                            wrapMode: Text.WordWrap
                        }
                        Flow {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 8
                            Repeater {
                                model: ["Turn off living room lights", "Set a 10 minute timer", "What's on the schedule today?", "Recommend a sci-fi movie"]
                                delegate: TerminalButton {
                                    required property string modelData
                                    text: modelData
                                    enabled: screen.canSend && VoiceController.core.connected
                                    onClicked: VoiceController.sendText(modelData, screen.cloudAllowed)
                                }
                            }
                        }
                    }
                }
            }
        }

        // Error / live status line
        TerminalText {
            Layout.fillWidth: true
            visible: VoiceController.lastError !== "" || !VoiceController.core.connected
            text: VoiceController.lastError || VoiceController.core.connectionStatus
            color: VoiceController.lastError ? Theme.warning : Theme.muted
            wrapMode: Text.Wrap
        }

        // Bottom floating command bar
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            TerminalField {
                id: composer
                objectName: "aiComposer"
                Layout.fillWidth: true
                maximumLength: 3000
                placeholderText: "Ask ASTRA anything..."
                Accessible.name: "Message to ASTRA"
                enabled: screen.canSend && VoiceController.core.connected
                onAccepted: screen.send(screen.cloudAllowed)
            }
            TerminalButton {
                glyphName: "voice"
                primary: VoiceController.recording
                text: VoiceController.recording ? "Listening" : "Speak"
                Accessible.name: VoiceController.recording ? "Stop recording" : "Start voice capture"
                enabled: !VoiceController.requesting && (!VoiceController.busy || VoiceController.stateLabel === "SPEAKING") && !VoiceController.core.aiBusy
                onClicked: VoiceController.pushToTalk()
            }
            TerminalButton {
                glyphName: "arrow"
                primary: composer.text.trim().length > 0
                Accessible.name: "Send using saved AI mode"
                enabled: composer.enabled && composer.text.trim().length > 0
                onClicked: screen.send(screen.cloudAllowed)
            }
            TerminalButton { text: "Stop"; visible: VoiceController.recording || VoiceController.busy; onClicked: VoiceController.cancel() }
            TerminalButton { text: "Retry"; visible: VoiceController.retryAvailable; onClicked: VoiceController.retry() }
        }
    }

    TerminalDialog {
        id: memoryDialog
        objectName: "assistantMemory"
        anchors.centerIn: Overlay.overlay
        width: Math.min(screen.width - 24, 820)
        height: Math.min(screen.height - 24, 560)
        modal: true
        title: "Memory & Saved Preferences"
        standardButtons: Dialog.Close
        ColumnLayout {
            anchors.fill: parent
            spacing: 10
            RowLayout {
                Layout.fillWidth: true
                TerminalField { id: memoryQuery; Layout.fillWidth: true; maximumLength: 200; placeholderText: "Search conversations"; Accessible.name: "Search saved conversation history"; onAccepted: VoiceController.core.searchMemory(text) }
                TerminalButton { text: "Search"; onClicked: VoiceController.core.searchMemory(memoryQuery.text) }
            }
            TerminalText { Layout.fillWidth: true; text: VoiceController.core.memory?.error || VoiceController.core.aiStatus; wrapMode: Text.Wrap; color: Theme.muted }
            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 8
                model: memoryQuery.text.trim() ? (VoiceController.core.memory?.matches || []) : (VoiceController.core.memory?.conversations || [])
                ScrollBar.vertical: ScrollBar {}
                delegate: RowLayout {
                    required property var modelData
                    width: ListView.view.width
                    TerminalText { Layout.fillWidth: true; text: modelData.content || modelData.title || "New conversation"; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight }
                    TerminalButton { text: "Open"; enabled: screen.canSend; onClicked: { VoiceController.core.manageMemory("select", modelData.conversation_id || modelData.id); memoryDialog.close() } }
                    TerminalButton { text: "Delete"; enabled: screen.canSend; onClicked: { deleteConversation.key = modelData.conversation_id || modelData.id; deleteConversation.open() } }
                }
            }
            TerminalText { text: "SAVED PREFERENCES"; font.pixelSize: 12; font.letterSpacing: 1.4; color: Theme.muted }
            ListView {
                Layout.fillWidth: true; Layout.preferredHeight: 100; clip: true
                model: VoiceController.core.memory?.facts || []
                delegate: RowLayout {
                    required property var modelData
                    width: ListView.view.width
                    TerminalText { Layout.fillWidth: true; text: modelData.value; wrapMode: Text.Wrap }
                    TerminalButton { text: "Forget"; enabled: screen.canSend; onClicked: { VoiceController.core.manageMemory("forget_fact", "", modelData.name); memoryDialog.close() } }
                }
            }
        }
    }
    TerminalDialog { id: deleteConversation; property string key; anchors.centerIn: Overlay.overlay; modal: true; title: "Delete this conversation?"; standardButtons: Dialog.Ok | Dialog.Cancel; onAccepted: { VoiceController.core.manageMemory("delete", key); memoryDialog.close() } }
    TerminalDialog { id: clearHistory; anchors.centerIn: Overlay.overlay; modal: true; title: "Delete stored conversations for this terminal?"; standardButtons: Dialog.Ok | Dialog.Cancel; onAccepted: VoiceController.core.aiOperation("clear_history") }
}
