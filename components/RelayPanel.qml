import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — RELAY Instant-Receive Intercom & Handoffs
// Privacy invariant: Authorized incoming intercom audio plays immediately;
// the receiving microphone is NEVER remotely activated and stays HARD-OFF
// until the user physically holds the massive HOLD TO TALK button.
Popup {
    id: panel
    objectName: "relayPanel"
    property var relay: VoiceController.relay
    property bool sentinel: false
    property int modeTab: 0 // 0 = Intercom, 1 = Handoffs & Announcements
    property var sessions: relay.state.sessions || []
    property var peers: relay.state.peers || []
    property var seen: []
    readonly property var call: sessions.find(s => s.kind === "intercom" && s.status === "active") || null
    readonly property bool isMuted: (call?.muted || []).includes(VoiceController.core.terminalId)
    readonly property bool canTalk: call !== null && !isMuted && (!call.talker || call.talker === VoiceController.core.terminalId)
    signal acceptRequest(string id)

    width: Math.min(980, parent ? parent.width - 36 : 980)
    height: Math.min(680, parent ? parent.height - 36 : 680)
    anchors.centerIn: parent
    padding: 24
    modal: false
    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: Theme.obsidian
        radius: Theme.radiusLg
        border.width: 1.5
        border.color: panel.call !== null ? Theme.glacier : Theme.border
    }

    function requestTitle(s) {
        const kind = ({conversation: "Conversation", content: "Displayed content", playback: "Playback", intercom: "Intercom", announcement: "Announcement"})[s.kind] || "Request"
        const direction = s.incoming ? " from " + s.source_name : " to " + s.target_name
        const status = ({offered: "Waiting for acceptance", preparing: "Preparing transfer", delivering: "Opening on receiving terminal", active: "Live", completed: "Completed", declined: "Declined", disconnected: "Ended", failed: "Could not complete", expired: "Expired", interrupted: "Interrupted by Core restart"})[s.status] || s.status
        return kind + direction + " · " + status
    }

    property var returnFocus: null
    onOpened: {
        if (!returnFocus && ApplicationWindow.window) returnFocus = ApplicationWindow.window.activeFocusItem
    }
    onSentinelChanged: if (sentinel) close()
    onClosed: {
        panel.relay.talk(false)
        if (returnFocus && returnFocus.forceActiveFocus) returnFocus.forceActiveFocus()
        returnFocus = null
    }

    Connections {
        target: panel.relay
        function onChanged() {
            for (const s of panel.sessions) {
                const autoOpen = s.incoming && (s.status === "offered" || (s.kind === "intercom" && s.status === "active"))
                if (autoOpen && !panel.seen.includes(s.id) && !panel.sentinel) {
                    panel.seen = panel.seen.concat([s.id]).slice(-128)
                    panel.modeTab = s.kind === "intercom" ? 0 : 1
                    panel.open()
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        // Top Header + Explicit Mic-Off Privacy Pill
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Text {
                text: panel.call !== null ? "RELAY INTERCOM · LIVE" : "RELAY"
                font.family: Theme.display
                font.pixelSize: 28
                font.weight: Font.DemiBold
                color: panel.call !== null ? Theme.glacier : Theme.text
            }

            // High-contrast explicit privacy indicator
            Rectangle {
                height: 36
                radius: 18
                implicitWidth: micStatusLabel.implicitWidth + 28
                color: panel.relay.talking ? "#3D2B12" : Theme.midnight
                border.width: 1.5
                border.color: panel.relay.talking ? Theme.champagne : Theme.glacier

                Text {
                    id: micStatusLabel
                    anchors.centerIn: parent
                    font.family: Theme.sans
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    color: panel.relay.talking ? Theme.champagne : Theme.text
                    text: panel.relay.talking
                          ? "MIC LIVE — RELEASE TO STOP"
                          : panel.relay.requestingTalk
                            ? "REQUESTING MIC…"
                            : "YOUR MIC IS OFF — HOLD TALK TO REPLY"
                }
            }

            Item { Layout.fillWidth: true }

            // Mode Switcher (Intercom vs Handoffs)
            RowLayout {
                spacing: 6
                TerminalButton {
                    text: "Intercom"
                    selected: panel.modeTab === 0
                    onClicked: panel.modeTab = 0
                }
                TerminalButton {
                    text: "Handoffs"
                    selected: panel.modeTab === 1
                    onClicked: panel.modeTab = 1
                }
                TerminalButton {
                    text: panel.call !== null ? "End Call" : "Close"
                    onClicked: {
                        if (panel.call) panel.relay.control(panel.call.id, "disconnect")
                        else panel.close()
                    }
                }
            }
        }

        TerminalText {
            text: panel.relay.message
            visible: text.length > 0
            wrapMode: Text.WordWrap
            color: Theme.champagne
            Layout.fillWidth: true
        }

        // ACTIVE INTERCOM FOCAL STAGE (Kept outside refreshed Repeaters so pointer grab survives polls!)
        Rectangle {
            visible: panel.call !== null
            Layout.fillWidth: true
            Layout.fillHeight: panel.modeTab === 0
            implicitHeight: 330
            radius: Theme.radiusLg
            color: Theme.midnight
            border.width: 1
            border.color: Theme.hairline

            RowLayout {
                anchors.fill: parent
                anchors.margins: 24
                spacing: 28

                // Left 55%: Incoming room status + live acoustic waveform
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 16

                    Text {
                        text: panel.call
                              ? (panel.call.incoming
                                  ? "INCOMING FROM " + (panel.call.source_name || "TERMINAL").toUpperCase()
                                  : "CONNECTED TO " + (panel.call.target_name || "TERMINAL").toUpperCase())
                              : ""
                        font.family: Theme.display
                        font.pixelSize: 24
                        font.weight: Font.DemiBold
                        color: Theme.glacier
                    }

                    // Live Glacier acoustic waveform indicator
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 110
                        radius: Theme.radius
                        color: Theme.obsidian
                        border.width: 1
                        border.color: Theme.hairline

                        RowLayout {
                            anchors.centerIn: parent
                            spacing: 8
                            Repeater {
                                model: 15
                                delegate: Rectangle {
                                    required property int index
                                    width: 8
                                    radius: 4
                                    height: panel.relay.talking
                                            ? 28 + ((index * 17) % 52)
                                            : (panel.call && panel.call.talker && panel.call.talker !== VoiceController.core.terminalId)
                                              ? 22 + ((index * 23) % 56)
                                              : 12 + ((index * 7) % 14)
                                    color: panel.relay.talking ? Theme.champagne : Theme.glacier
                                    Behavior on height { NumberAnimation { duration: Theme.fast } }
                                }
                            }
                        }
                    }

                    Text {
                        text: "Audio plays at your current media volume · RAM-only (never recorded)"
                        font.family: Theme.sans
                        font.pixelSize: 15
                        color: Theme.titanium
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    RowLayout {
                        spacing: 12
                        TerminalButton {
                            text: panel.isMuted ? "Unmute microphone" : "Mute microphone"
                            onClicked: if (panel.call) panel.relay.control(panel.call.id, panel.isMuted ? "unmute" : "mute")
                        }
                        TerminalButton {
                            text: "End call"
                            onClicked: if (panel.call) panel.relay.control(panel.call.id, "disconnect")
                        }
                    }
                }

                // Right 45%: MASSIVE LABELED PUSH-TO-TALK BUTTON (Always outside Repeaters!)
                Item {
                    Layout.preferredWidth: 260
                    Layout.fillHeight: true

                    Button {
                        id: talkButton
                        objectName: "relayTalk"
                        anchors.centerIn: parent
                        width: 236
                        height: 236
                        enabled: panel.canTalk
                        onPressedChanged: panel.relay.talk(pressed)

                        background: Rectangle {
                            radius: width / 2
                            color: panel.relay.talking ? Theme.champagne
                                 : talkButton.enabled ? Theme.elevated : Theme.obsidian
                            border.width: panel.relay.talking ? 5 : 4
                            border.color: panel.relay.talking ? Theme.text
                                        : talkButton.enabled ? Theme.champagne : Theme.border
                            opacity: talkButton.enabled ? 1.0 : 0.45
                        }

                        contentItem: ColumnLayout {
                            anchors.centerIn: parent
                            spacing: 6

                            Glyph {
                                Layout.alignment: Qt.AlignHCenter
                                name: "voice"
                                width: 42; height: 42
                                ink: panel.relay.talking ? Theme.darkInk : Theme.champagne
                            }

                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: panel.relay.talking ? "TRANSMITTING" : "HOLD TO TALK"
                                font.family: Theme.display
                                font.pixelSize: 26
                                font.weight: Font.Bold
                                color: panel.relay.talking ? Theme.darkInk : Theme.text
                            }

                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: panel.relay.talking ? "Release to listen" : "Mic stays off until held"
                                font.family: Theme.sans
                                font.pixelSize: 14
                                color: panel.relay.talking ? Theme.darkInk : Theme.titanium
                            }
                        }

                        Accessible.role: Accessible.Button
                        Accessible.name: panel.relay.talking ? "Transmitting, release to stop" : "Hold to talk"
                    }
                }
            }
        }

        // INTERCOM PEER CALL CARDS (when no call is active and modeTab === 0)
        ScrollView {
            visible: panel.modeTab === 0 && panel.call === null
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            ColumnLayout {
                width: panel.availableWidth
                spacing: 12

                Text {
                    text: "Select a room to start an instant push-to-talk intercom"
                    font.family: Theme.sans
                    font.pixelSize: 17
                    color: Theme.titanium
                }

                Repeater {
                    model: panel.peers
                    delegate: Rectangle {
                        id: peerIntercomCard
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: 92
                        radius: Theme.radius
                        color: Theme.midnight
                        border.width: 1
                        border.color: Theme.hairline

                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Text {
                                    text: peerIntercomCard.modelData.name + (peerIntercomCard.modelData.room ? " · " + peerIntercomCard.modelData.room : "")
                                    font.family: Theme.display
                                    font.pixelSize: 22
                                    font.weight: Font.DemiBold
                                    color: Theme.text
                                }
                                Text {
                                    text: (peerIntercomCard.modelData.online ? "Online" : "Offline")
                                          + (peerIntercomCard.modelData.sentinel ? " · SENTINEL active" : "")
                                          + (peerIntercomCard.modelData.activity ? " · " + peerIntercomCard.modelData.activity : "")
                                    font.family: Theme.sans
                                    font.pixelSize: 15
                                    color: Theme.titanium
                                }
                            }

                            Rectangle {
                                width: 170; height: 56; radius: 28
                                color: peerIntercomCard.modelData.online ? Theme.champagne : Theme.elevated
                                opacity: peerIntercomCard.modelData.online ? 1.0 : 0.45
                                Text {
                                    anchors.centerIn: parent
                                    text: "Start Intercom"
                                    font.family: Theme.display
                                    font.pixelSize: 19
                                    font.weight: Font.DemiBold
                                    color: peerIntercomCard.modelData.online ? Theme.darkInk : Theme.titanium
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: peerIntercomCard.modelData.online
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: panel.relay.request("intercom", peerIntercomCard.modelData.id)
                                }
                                Accessible.role: Accessible.Button
                                Accessible.name: "Start intercom with " + peerIntercomCard.modelData.name
                            }
                        }
                    }
                }
            }
        }

        // HANDOFFS & ANNOUNCEMENTS TAB (modeTab === 1, plus any offered non-intercom sessions)
        ScrollView {
            visible: panel.modeTab === 1 || (panel.call === null && panel.sessions.some(s => s.status === "offered" && s.incoming))
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            ColumnLayout {
                width: panel.availableWidth
                spacing: 12

                Repeater {
                    model: panel.sessions
                    delegate: Rectangle {
                        id: sessCard
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: sessCol.implicitHeight + 24
                        radius: Theme.radius
                        color: Theme.midnight
                        border.width: 1
                        border.color: modelData.status === "offered" ? Theme.glacier : Theme.hairline

                        ColumnLayout {
                            id: sessCol
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 8
                            TerminalText { text: panel.requestTitle(sessCard.modelData); wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            TerminalText { visible: sessCard.modelData.kind === "conversation" && sessCard.modelData.incoming; text: "Accept to open the sending terminal's chat here. This tablet's history setting still applies."; color: Theme.muted; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            TerminalText { visible: sessCard.modelData.kind === "announcement"; text: sessCard.modelData.text || ""; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            RowLayout {
                                visible: sessCard.modelData.status === "offered" && sessCard.modelData.incoming
                                TerminalButton { text: "Accept"; enabled: !panel.relay.active; onClicked: panel.acceptRequest(sessCard.modelData.id) }
                                TerminalButton { text: "Decline"; onClicked: panel.relay.control(sessCard.modelData.id, "decline") }
                            }
                            TerminalButton { visible: !sessCard.modelData.incoming && sessCard.modelData.status === "offered"; text: "Cancel request"; onClicked: panel.relay.control(sessCard.modelData.id, "disconnect") }
                        }
                    }
                }

                Repeater {
                    model: panel.peers
                    delegate: Rectangle {
                        id: handoffPeer
                        required property var modelData
                        visible: panel.modeTab === 1
                        Layout.fillWidth: true
                        implicitHeight: hpCol.implicitHeight + 24
                        radius: Theme.radius
                        color: Theme.midnight
                        border.width: 1
                        border.color: Theme.hairline

                        ColumnLayout {
                            id: hpCol
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 8
                            TerminalText { text: handoffPeer.modelData.name + " · " + (handoffPeer.modelData.online ? "Online" : "Offline") }
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                TerminalButton { text: "Send conversation"; enabled: handoffPeer.modelData.online; onClicked: panel.relay.request("conversation", handoffPeer.modelData.id) }
                                TerminalButton { text: "Send displayed content"; enabled: handoffPeer.modelData.online; onClicked: panel.relay.request("content", handoffPeer.modelData.id) }
                                TerminalButton { text: "Move playback"; enabled: handoffPeer.modelData.online; onClicked: panel.relay.request("playback", handoffPeer.modelData.id) }
                                TerminalButton { text: "Call"; enabled: handoffPeer.modelData.online; onClicked: panel.relay.request("intercom", handoffPeer.modelData.id) }
                            }
                        }
                    }
                }

                ColumnLayout {
                    visible: panel.modeTab === 1
                    Layout.fillWidth: true
                    spacing: 8
                    TerminalText { text: "Announcement"; font.pixelSize: 20 }
                    ComboBox {
                        id: announcementTarget
                        Layout.fillWidth: true
                        model: [{name: "All terminals", id: "all terminals"}].concat(panel.peers).concat(
                            [...new Set(panel.peers.map(p => p.room).filter(r => r))].map(r => ({name: "Room · " + r, id: r})))
                        textRole: "name"
                    }
                    TextField { id: announcementText; placeholderText: "Announcement text"; maximumLength: 600; Layout.fillWidth: true }
                    TerminalButton {
                        text: "Send announcement"
                        enabled: announcementText.text.trim().length > 0
                        onClicked: {
                            panel.relay.request("announcement", announcementTarget.model[announcementTarget.currentIndex].id, announcementText.text)
                            announcementText.clear()
                        }
                    }
                }
            }
        }
    }
}
