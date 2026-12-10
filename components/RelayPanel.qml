import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Popup {
    id: panel
    objectName: "relayPanel"
    property var relay: VoiceController.relay
    property bool sentinel: false
    property var sessions: relay.state.sessions || []
    property var peers: relay.state.peers || []
    property var seen: []
    readonly property var call: sessions.find(s => s.kind === "intercom" && s.status === "active") || null
    signal acceptRequest(string id)
    width: Math.min(780, parent.width - 40)
    height: Math.min(650, parent.height - 40)
    anchors.centerIn: parent
    padding: 22
    modal: false
    closePolicy: Popup.CloseOnEscape
    background: Rectangle { color: "#10151b"; radius: 16; border.color: "#536272"; border.width: 2 }
    function requestTitle(s) {
        const kind = ({conversation: "Conversation", content: "Displayed content", playback: "Playback", intercom: "Intercom call", announcement: "Announcement"})[s.kind] || "Request"
        const direction = s.incoming ? " from " + s.source_name : " to " + s.target_name
        const status = ({offered: "Waiting for acceptance", preparing: "Preparing transfer", delivering: "Opening on receiving terminal", active: "Connected", completed: "Completed", declined: "Declined", disconnected: "Call ended", failed: "Could not complete", expired: "Request expired", interrupted: "Interrupted by Core restart"})[s.status] || s.status
        return kind + direction + " · " + status
    }
    onSentinelChanged: if (sentinel) close()
    onClosed: panel.relay.talk(false)
    Connections {
        target: panel.relay
        function onChanged() {
            for (const s of panel.sessions) {
                if (s.incoming && s.status === "offered" && !panel.seen.includes(s.id) && !panel.sentinel) {
                    panel.seen = panel.seen.concat([s.id]).slice(-128)
                    panel.open()
                }
            }
        }
    }
    ColumnLayout {
        anchors.fill: parent
        RowLayout {
            TerminalText { text: "RELAY"; font.family: Theme.display; font.pixelSize: 28; Layout.fillWidth: true }
            TerminalButton { text: "Close"; onClicked: panel.close() }
        }
        TerminalText { text: "Send from " + (VoiceController.core.terminalName || "this terminal") + ". Choose a destination below; accept the request on that tablet."; color: Theme.muted; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        TerminalText { text: panel.relay.message; visible: text.length > 0; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        TerminalText { visible: panel.call !== null; text: panel.relay.talking ? "Microphone transmitting — release to stop." : panel.relay.requestingTalk ? "Requesting microphone…" : "Connected. Microphone off. Hold to talk; release to listen."; color: Theme.muted; Layout.fillWidth: true }
        // Keep held controls outside the refreshed session model so their pointer grab survives polls.
        RowLayout {
            visible: panel.call !== null
            TerminalButton {
                objectName: "relayTalk"
                enabled: panel.call !== null && !(panel.call.muted || []).includes(VoiceController.core.terminalId)
                    && (!panel.call.talker || panel.call.talker === VoiceController.core.terminalId)
                text: panel.relay.talking ? "Transmitting" : "Hold to talk"
                onPressedChanged: panel.relay.talk(pressed)
            }
            TerminalButton {
                text: (panel.call?.muted || []).includes(VoiceController.core.terminalId) ? "Unmute microphone" : "Mute microphone"
                onClicked: if (panel.call) panel.relay.control(panel.call.id,
                    (panel.call.muted || []).includes(VoiceController.core.terminalId) ? "unmute" : "mute")
            }
            TerminalButton { text: "End call"; onClicked: if (panel.call) panel.relay.control(panel.call.id, "disconnect") }
        }
        ScrollView {
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            ColumnLayout {
                width: panel.availableWidth
                Repeater {
                    model: panel.sessions
                    delegate: Frame {
                        required property var modelData
                        Layout.fillWidth: true
                        ColumnLayout {
                            width: parent.width
                            TerminalText { text: panel.requestTitle(modelData); wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            TerminalText { visible: modelData.kind === "conversation" && modelData.incoming; text: "Accept to open the sending terminal’s chat here. This tablet’s history setting still applies."; color: Theme.muted; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            TerminalText { visible: modelData.kind === "announcement"; text: modelData.text || ""; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            RowLayout {
                                visible: modelData.status === "offered" && modelData.incoming
                                TerminalButton { text: "Accept"; enabled: !panel.relay.active; onClicked: panel.acceptRequest(modelData.id) }
                                TerminalButton { text: "Decline"; onClicked: panel.relay.control(modelData.id, "decline") }
                            }
                            TerminalButton { visible: !modelData.incoming && modelData.status === "offered"; text: "Cancel request"; onClicked: panel.relay.control(modelData.id, "disconnect") }
                        }
                    }
                }
                Repeater {
                    model: panel.peers
                    delegate: Frame {
                        required property var modelData
                        Layout.fillWidth: true
                        ColumnLayout {
                            width: parent.width
                            TerminalText { text: modelData.name + " · " + (modelData.online ? "Online" : "Offline / update required") + (modelData.sentinel ? " · SENTINEL active" : "") }
                            TerminalText { text: (modelData.room || "") + " " + (modelData.activity || ""); color: Theme.muted }
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                TerminalButton { text: "Send conversation"; enabled: modelData.online; onClicked: panel.relay.request("conversation", modelData.id) }
                                TerminalButton { text: "Send displayed content"; enabled: modelData.online; onClicked: panel.relay.request("content", modelData.id) }
                                TerminalButton { text: "Move playback"; enabled: modelData.online; onClicked: panel.relay.request("playback", modelData.id) }
                                TerminalButton { text: "Call"; enabled: modelData.online; onClicked: panel.relay.request("intercom", modelData.id) }
                            }
                            Repeater {
                                model: modelData.timers || []
                                delegate: TerminalText { required property var modelData; text: "Timer · " + modelData.label + " · " + (modelData.state === "due" ? "Due" : modelData.state === "paused" ? "Paused · " + Math.ceil(modelData.remaining) + "s" : Math.max(0, Math.ceil(modelData.due - Date.now()/1000)) + "s remaining"); color: Theme.muted }
                            }
                        }
                    }
                }
                TerminalText { text: "Announcement"; font.pixelSize: 20 }
                ComboBox {
                    id: announcementTarget
                    Layout.fillWidth: true
                    model: [{name: "All terminals", id: "all terminals"}].concat(panel.peers).concat(
                        [...new Set(panel.peers.map(p => p.room).filter(r => r))].map(r => ({name: "Room · " + r, id: r})))
                    textRole: "name"
                }
                TextField { id: announcementText; placeholderText: "Announcement text"; maximumLength: 600; Layout.fillWidth: true }
                TerminalButton { text: "Send announcement"; enabled: announcementText.text.trim().length > 0; onClicked: { panel.relay.request("announcement", announcementTarget.model[announcementTarget.currentIndex].id, announcementText.text); announcementText.clear() } }
            }
        }
    }
}
