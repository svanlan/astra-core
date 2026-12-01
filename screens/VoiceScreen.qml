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
            if (path) VoiceController.core.fetchCinemaArtwork(path)
        }
        Connections {
            target: VoiceController.core
            ignoreUnknownSignals: true
            function onCinemaArtworkReady(path, url) {
                if (path === poster.path) poster.thumbnail = url
            }
        }
        Image {
            anchors.fill: parent
            source: poster.thumbnail
            fillMode: Image.PreserveAspectFit
            asynchronous: true
        }
    }
    signal openVoiceSettings
    signal cinemaRequested(var item, bool play)
    readonly property var ai: VoiceController.core.ai
    readonly property bool canSend: !VoiceController.recording && !VoiceController.busy && !VoiceController.requesting && !VoiceController.core.aiBusy
    readonly property bool cloudAllowed: !!(ai.cloud_available && ai.preferences?.cloud_allowed && ai.preferences.mode !== "LOCAL_ONLY")
    function send(cloud) {
        if (canSend && composer.text.trim()) { VoiceController.sendText(composer.text,cloud); composer.clear() }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 10
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
            Panel {
                Layout.fillWidth: true; Layout.fillHeight: true
                padding: 10
                ListView {
                    id: conversation
                    anchors.fill: parent
                    clip: true; spacing: 16
                    model: VoiceController.history
                    property bool followLatest: true
                    function showLatest() { if (followLatest && !moving) Qt.callLater(() => { forceLayout(); positionViewAtEnd() }) }
                    onCountChanged: showLatest()
                    onContentHeightChanged: showLatest()
                    onMovementStarted: followLatest = false
                    onMovementEnded: followLatest = atYEnd
                    ScrollBar.vertical: ScrollBar {}
                    delegate: ColumnLayout {
                        id: turn
                        required property int index
                        required property var modelData
                        width: conversation.width
                        spacing: 12
                        Rectangle {
                            Layout.alignment: Qt.AlignRight
                            Layout.preferredWidth: Math.min(conversation.width * 0.85, 740)
                            implicitHeight: userText.implicitHeight + 28
                            color: "#172630"; radius: 13; border.color: "#3B5261"
                            TerminalText { id: userText; anchors.fill: parent; anchors.margins: 14; text: turn.modelData.heard || ""; wrapMode: Text.Wrap }
                        }
                        RowLayout {
                            Layout.fillWidth: true; Layout.alignment: Qt.AlignLeft; spacing: 12
                            Glyph { Layout.preferredWidth: 28; Layout.preferredHeight: 28; Layout.alignment: Qt.AlignTop; name: "mark"; ink: Theme.accent }
                            Panel {
                                Layout.fillWidth: true
                            ColumnLayout {
                                anchors.fill: parent; spacing: 8
                                TerminalText { Layout.fillWidth: true; text: "ASTRA / " + (turn.modelData.provider === "ollama" ? "LOCAL" : turn.modelData.provider === "openai" ? "GPT" : turn.modelData.provider === "local_tool" ? "LOCAL TOOL" : turn.modelData.provider || "") + (turn.modelData.model ? " / " + turn.modelData.model : ""); font.pixelSize: Theme.caption; color: Theme.cyan; wrapMode: Text.Wrap }
                                TerminalText { Layout.fillWidth: true; text: turn.modelData.response || ""; wrapMode: Text.Wrap }
                                TerminalText { Layout.fillWidth: true; visible: !!turn.modelData.route_reason; text: turn.modelData.route_reason || ""; color: Theme.muted; font.pixelSize: Theme.caption; wrapMode: Text.Wrap }
                                TerminalText { Layout.fillWidth: true; visible: !!turn.modelData.tool; text: turn.modelData.tool ? "TOOL / " + turn.modelData.tool.name + " / " + turn.modelData.tool.status.replace(/_/g," ").toUpperCase() : ""; color: Theme.cyan; wrapMode: Text.Wrap }
                                RowLayout {
                                    visible: turn.modelData.tool?.status === "confirmation_required"
                                    TerminalButton { objectName: "confirmAssistantAction"; text: "Confirm"; enabled: screen.canSend; onClicked: VoiceController.confirmAction(turn.modelData.tool.confirmation.id,true) }
                                    TerminalButton { text: "Cancel action"; enabled: screen.canSend; onClicked: VoiceController.confirmAction(turn.modelData.tool.confirmation.id,false) }
                                }
                                Repeater {
                                    model: turn.modelData.tool?.name === "cinema" ? turn.modelData.tool.items || [] : []
                                    delegate: RowLayout {
                                        id: card
                                        required property var modelData
                                        Layout.fillWidth: true
                                        RecommendationPoster {
                                            Layout.preferredWidth: 62
                                            Layout.preferredHeight: 92
                                            path: card.modelData.artwork_url || ""
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            TerminalText {
                                                Layout.fillWidth: true
                                                text: [card.modelData.name, card.modelData.year,
                                                       card.modelData.duration ? Math.round(card.modelData.duration / 60000) + " min" : "",
                                                       card.modelData.watched ? "Watched" : card.modelData.position ? "In progress" : "Unwatched"].filter(Boolean).join(" · ")
                                                textFormat: Text.PlainText; wrapMode: Text.Wrap
                                            }
                                            TerminalText {
                                                Layout.fillWidth: true
                                                text: card.modelData.reason || ""
                                                textFormat: Text.PlainText; wrapMode: Text.Wrap
                                                visible: !!text; color: Theme.muted
                                            }
                                            RowLayout {
                                                TerminalButton {
                                                    text: "Details"
                                                    Accessible.name: "Details for " + card.modelData.name
                                                    onClicked: screen.cinemaRequested(card.modelData, false)
                                                }
                                                TerminalButton {
                                                    visible: ["movie", "episode"].includes(card.modelData.type)
                                                    text: card.modelData.position > 0 && card.modelData.position < card.modelData.duration ? "Resume" : "Play"
                                                    Accessible.name: text + " " + card.modelData.name
                                                    onClicked: screen.cinemaRequested(card.modelData, true)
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
                                IconControl { glyphName: "audio"; Accessible.name: "Play ASTRA reply"; enabled: screen.canSend; onClicked: VoiceController.speakResponse(turn.modelData.response) }
                            }
                            }
                        }
                    }
                    ColumnLayout {
                        anchors.centerIn: parent; width: parent.width-40
                        visible: conversation.count === 0
                        Glyph { Layout.preferredWidth: 36; Layout.preferredHeight: 36; Layout.alignment: Qt.AlignHCenter; name: "mark"; ink: Theme.accent }
                        TerminalText { Layout.fillWidth: true; text: "No conversation history"; horizontalAlignment: Text.AlignHCenter; color: Theme.muted }
                    }
                }
            }
            Panel {
                Layout.preferredWidth: 230; Layout.fillHeight: true
                visible: screen.width >= 950
                ScrollView {
                    id: statusScroll
                    anchors.fill: parent
                    contentWidth: availableWidth
                    contentHeight: statusControls.implicitHeight
                    clip: true
                ColumnLayout {
                    id: statusControls
                    width: statusScroll.availableWidth
                    spacing: 14
                    TerminalText { text: "AI CORE"; micro: true }
                    StatusTag { text: VoiceController.stateLabel; indicator: VoiceController.recording ? Theme.accent : Theme.cyan }
                    Waveform { Layout.fillWidth: true; Layout.preferredHeight: 48; active: VoiceController.recording; level: VoiceController.level }
                    TerminalText { Layout.fillWidth: true; text: VoiceController.message; wrapMode: Text.Wrap; color: Theme.muted }
                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                    TerminalText { text: "PROCESSING MODE"; micro: true }
                    TerminalText { Layout.fillWidth: true; text: screen.ai.preferences?.mode || "Not configured"; wrapMode: Text.Wrap }
                    TerminalText { Layout.fillWidth: true; text: screen.ai.local_model || "Local model not reported"; wrapMode: Text.Wrap; color: Theme.muted }
                    Item { Layout.fillHeight: true }
                    TerminalButton { Layout.fillWidth: true; text: "AI / voice settings"; onClicked: screen.openVoiceSettings() }
                    TerminalButton { Layout.fillWidth: true; text: "Memory"; enabled: screen.canSend; onClicked: {VoiceController.core.searchMemory();memoryDialog.open()} }
                    TerminalButton { Layout.fillWidth: true; text: "New conversation"; enabled: screen.canSend && VoiceController.core.connected; onClicked: VoiceController.core.aiOperation("reset") }
                    TerminalButton { Layout.fillWidth: true; text: "Clear history"; enabled: screen.canSend && VoiceController.core.connected; onClicked: clearHistory.open() }
                }
                }
            }
        }
        TerminalText {
            Layout.fillWidth: true
            visible: VoiceController.lastError !== "" || !VoiceController.core.connected || VoiceController.busy || VoiceController.recording
            text: VoiceController.lastError || (VoiceController.recording ? "Listening / " + VoiceController.elapsed : VoiceController.busy ? VoiceController.message : VoiceController.core.connectionStatus)
            color: VoiceController.lastError ? Theme.warning : Theme.muted; wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            TerminalField { id: composer; objectName: "aiComposer"; Layout.fillWidth: true; maximumLength: 3000; placeholderText: "Ask ASTRA"; Accessible.name: "Message to ASTRA"; enabled: screen.canSend && VoiceController.core.connected; onAccepted: screen.send(screen.cloudAllowed) }
            TerminalButton { glyphName: "voice"; primary: VoiceController.recording; Accessible.name: VoiceController.recording ? "Stop recording" : "Start voice capture"; enabled: !VoiceController.requesting && (!VoiceController.busy || VoiceController.stateLabel === "SPEAKING") && !VoiceController.core.aiBusy; onClicked: VoiceController.pushToTalk() }
            TerminalButton { glyphName: "arrow"; Accessible.name: "Send using saved AI mode"; enabled: composer.enabled && composer.text.trim().length > 0; onClicked: screen.send(screen.cloudAllowed) }
            TerminalButton { text: "Stop"; visible: VoiceController.recording || VoiceController.busy; onClicked: VoiceController.cancel() }
            TerminalButton { text: "Retry"; visible: VoiceController.retryAvailable; onClicked: VoiceController.retry() }
        }
        Flow {
            Layout.fillWidth: true; spacing: 8; visible: screen.width < 950
            TerminalButton { text: "Memory"; enabled: screen.canSend; onClicked: {VoiceController.core.searchMemory();memoryDialog.open()} }
            TerminalButton { text: "Settings"; onClicked: screen.openVoiceSettings() }
            TerminalButton { text: "New conversation"; enabled: screen.canSend && VoiceController.core.connected; onClicked: VoiceController.core.aiOperation("reset") }
            TerminalButton { text: "Clear history"; enabled: screen.canSend && VoiceController.core.connected; onClicked: clearHistory.open() }
        }
    }
    TerminalDialog {
        id: memoryDialog
        objectName: "assistantMemory"
        anchors.centerIn: Overlay.overlay
        width: Math.min(screen.width-20,800)
        height: Math.min(screen.height-20,560)
        modal: true; title: "Memory / this terminal"; standardButtons: Dialog.Close
        ColumnLayout {
            anchors.fill: parent
            RowLayout {
                Layout.fillWidth: true
                TerminalField {id: memoryQuery; Layout.fillWidth: true; maximumLength: 200; placeholderText: "Search conversations"; Accessible.name: "Search saved conversation history"; onAccepted: VoiceController.core.searchMemory(text)}
                TerminalButton {text: "Search"; onClicked: VoiceController.core.searchMemory(memoryQuery.text)}
            }
            TerminalText {Layout.fillWidth: true; text: VoiceController.core.memory?.error || VoiceController.core.aiStatus; wrapMode: Text.Wrap; color: Theme.muted}
            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 8
                model: memoryQuery.text.trim() ? (VoiceController.core.memory?.matches || []) : (VoiceController.core.memory?.conversations || [])
                ScrollBar.vertical: ScrollBar {}
                delegate: RowLayout {
                    required property var modelData
                    width: ListView.view.width
                    TerminalText {Layout.fillWidth: true; text: modelData.content || modelData.title || "New conversation"; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight}
                    TerminalButton {text: "Open"; enabled: screen.canSend; onClicked: {VoiceController.core.manageMemory("select", modelData.conversation_id || modelData.id);memoryDialog.close()}}
                    TerminalButton {text: "Delete"; enabled: screen.canSend; onClicked: {deleteConversation.key=modelData.conversation_id || modelData.id;deleteConversation.open()}}
                }
            }
            TerminalText {text: "EXPLICITLY SAVED PREFERENCES"; micro: true}
            ListView {
                Layout.fillWidth: true; Layout.preferredHeight: 100; clip: true
                model: VoiceController.core.memory?.facts || []
                delegate: RowLayout {
                    required property var modelData
                    width: ListView.view.width
                    TerminalText {Layout.fillWidth: true; text: modelData.value; wrapMode: Text.Wrap}
                    TerminalButton {text: "Forget"; enabled: screen.canSend; onClicked: {VoiceController.core.manageMemory("forget_fact","",modelData.name);memoryDialog.close()}}
                }
            }
        }
    }
    TerminalDialog { id: deleteConversation; property string key; anchors.centerIn: Overlay.overlay; modal: true; title: "Delete this conversation?"; standardButtons: Dialog.Ok | Dialog.Cancel; onAccepted: {VoiceController.core.manageMemory("delete",key);memoryDialog.close()} }
    TerminalDialog { id: clearHistory; anchors.centerIn: Overlay.overlay; modal: true; title: "Delete stored conversations for this terminal?"; standardButtons: Dialog.Ok | Dialog.Cancel; onAccepted: VoiceController.core.aiOperation("clear_history") }
}
