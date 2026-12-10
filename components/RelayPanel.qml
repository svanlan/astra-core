import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Dedicated Immersive RELAY Intercom
// When an intercom call is active, becomes a full-screen, child-intuitive stage:
// - Prominent speaker/room identity
// - Massive unmistakable TALK button (mic stays HARD-OFF until physically held)
// - One obvious End Intercom button
// - Zero redundant mute buttons, zero handoff tabs, zero technical jargon during live calls.
Popup {
    id: panel
    objectName: "relayPanel"
    property var relay: VoiceController.relay
    property bool sentinel: false
    property var sessions: relay.state.sessions || []
    property var peers: relay.state.peers || []
    property var seen: []
    property var returnFocus: null
    property string selectedPeerId: ""
    property bool pendingHoldTalk: false
    readonly property var onlinePeers: peers.filter(p => p.online)
    readonly property var activePeer: {
        if (selectedPeerId) {
            const match = peers.find(p => p.id === selectedPeerId)
            if (match) return match
        }
        return onlinePeers.length > 0 ? onlinePeers[0] : (peers.length > 0 ? peers[0] : null)
    }
    readonly property var call: sessions.find(s => s.kind === "intercom" && s.status === "active") || null
    readonly property bool isMuted: (call?.muted || []).includes(VoiceController.core.terminalId)
    readonly property bool canTalk: call !== null && !isMuted && (!call.talker || call.talker === VoiceController.core.terminalId)
    signal acceptRequest(string id)

    onCallChanged: {
        if (call !== null && pendingHoldTalk && canTalk) {
            panel.relay.talk(true)
        }
        if (call === null) {
            pendingHoldTalk = false
        }
    }

    // Full-bleed immersive screen when a call is active; clean centered sheet when initiating/handoffs
    width: call !== null ? (parent ? parent.width : 1280) : Math.min(820, parent ? parent.width - 48 : 820)
    height: call !== null ? (parent ? parent.height : 800) : Math.min(600, parent ? parent.height - 48 : 600)
    x: call !== null ? 0 : (parent ? (parent.width - width) / 2 : 0)
    y: call !== null ? 0 : (parent ? (parent.height - height) / 2 : 0)
    padding: call !== null ? 0 : 28
    modal: call !== null
    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: panel.call !== null ? "#050910" : "#0B1420"
        radius: panel.call !== null ? 0 : 22
        border.width: panel.call !== null ? 0 : 1
        border.color: "#28B5C5D2"
    }

    function requestTitle(s) {
        const kind = ({conversation: "Conversation", content: "Displayed content", playback: "Playback", intercom: "Intercom", announcement: "Announcement"})[s.kind] || "Request"
        const direction = s.incoming ? " from " + s.source_name : " to " + s.target_name
        const status = ({offered: "Waiting for acceptance", preparing: "Preparing", delivering: "Opening", active: "Live", completed: "Completed", declined: "Declined", disconnected: "Ended", failed: "Failed", expired: "Expired", interrupted: "Interrupted"})[s.status] || s.status
        return kind + direction + " · " + status
    }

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
                    if (s.kind === "intercom" && s.status === "active" && typeof tabletStatus !== "undefined" && tabletStatus.playRelayChime) {
                        tabletStatus.playRelayChime()
                    }
                    panel.open()
                }
            }
        }
    }

    // =========================================================================
    // FULL-SCREEN IMMERSIVE ACTIVE INTERCOM (Outside Repeaters so PTT never drops)
    // =========================================================================
    Item {
        visible: panel.call !== null
        anchors.fill: parent

        // Atmospheric radial illumination behind TALK button
        Canvas {
            anchors.fill: parent
            property bool talking: panel.relay.talking
            onTalkingChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const w = width, h = height
                if (w <= 0 || h <= 0) return
                const g = ctx.createRadialGradient(w * 0.5, h * 0.52, 20, w * 0.5, h * 0.52, Math.min(w, h) * 0.65)
                g.addColorStop(0.0, talking ? "rgba(223,185,129,0.28)" : "rgba(128,222,244,0.18)")
                g.addColorStop(0.55, "rgba(10,18,30,0.45)")
                g.addColorStop(1.0, "rgba(5,9,16,0.0)")
                ctx.fillStyle = g
                ctx.fillRect(0, 0, w, h)
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 36
            spacing: 20

            // Top: Prominent Who / Which Room Is Speaking
            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignHCenter
                spacing: 6

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: panel.call
                          ? (panel.relay.talking
                              ? "SPEAKING TO " + (panel.call.incoming ? panel.call.source_name : panel.call.target_name).toUpperCase()
                              : (panel.call.incoming ? panel.call.source_name : panel.call.target_name).toUpperCase())
                          : ""
                    font.family: Theme.display
                    font.pixelSize: Math.min(62, Math.max(40, panel.width * 0.045))
                    font.letterSpacing: 3.0
                    font.weight: Font.Bold
                    color: Theme.text
                }

                // Clear, child-friendly live status pill
                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    height: 38
                    radius: 19
                    implicitWidth: liveStateTxt.implicitWidth + 32
                    color: panel.relay.talking ? Theme.champagne : "#1A80DEF4"
                    border.width: 1
                    border.color: panel.relay.talking ? Theme.champagne : Theme.glacier

                    Text {
                        id: liveStateTxt
                        anchors.centerIn: parent
                        font.family: Theme.display
                        font.pixelSize: 18
                        font.letterSpacing: 1.0
                        font.weight: Font.DemiBold
                        color: panel.relay.talking ? Theme.darkInk : Theme.glacier
                        text: panel.relay.talking
                              ? "YOUR MIC IS ON — SPEAK NOW"
                              : "LISTENING · YOUR MIC IS OFF"
                    }
                }
            }

            // Fluid horizontal acoustic waveform
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 10
                Layout.preferredHeight: 68

                Repeater {
                    model: 19
                    delegate: Rectangle {
                        required property int index
                        width: 7
                        radius: 4
                        height: panel.relay.talking
                                ? 22 + ((index * 19) % 44)
                                : (panel.call && panel.call.talker && panel.call.talker !== VoiceController.core.terminalId)
                                  ? 18 + ((index * 23) % 48)
                                  : 10 + ((index * 7) % 12)
                        color: panel.relay.talking ? Theme.champagne : Theme.glacier
                        Behavior on height { NumberAnimation { duration: Theme.fast } }
                    }
                }
            }

            // Center: MASSIVE, UNMISTAKABLE, HIGH-CONTRAST TALK BUTTON
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Button {
                    id: talkButton
                    objectName: "relayTalk"
                    anchors.centerIn: parent
                    readonly property real btnSize: Math.min(290, Math.max(220, panel.height * 0.36))
                    width: btnSize
                    height: btnSize
                    enabled: panel.canTalk
                    onPressedChanged: panel.relay.talk(pressed)

                    background: Rectangle {
                        radius: width / 2
                        color: panel.relay.talking ? Theme.champagne
                             : talkButton.enabled ? "#1E2D40" : "#121D2B"
                        border.width: panel.relay.talking ? 6 : 5
                        border.color: panel.relay.talking ? Theme.text
                                    : talkButton.enabled ? Theme.champagne : "#4A6480"
                    }

                    contentItem: ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 8

                        Glyph {
                            Layout.alignment: Qt.AlignHCenter
                            name: "voice"
                            width: 56; height: 56
                            ink: panel.relay.talking ? Theme.darkInk : Theme.champagne
                        }

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: panel.relay.talking ? "SPEAKING" : "TALK"
                            font.family: Theme.display
                            font.pixelSize: 40
                            font.letterSpacing: 3.0
                            font.weight: Font.Bold
                            color: panel.relay.talking ? Theme.darkInk : Theme.text
                        }

                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: panel.relay.talking ? "Release when done"
                                : talkButton.enabled ? "Hold to reply" : "Wait for turn"
                            font.family: Theme.sans
                            font.pixelSize: 17
                            color: panel.relay.talking ? Theme.darkInk : Theme.titanium
                        }
                    }

                    Accessible.role: Accessible.Button
                    Accessible.name: panel.relay.talking ? "Speaking, release to stop" : "Hold to talk"
                }
            }

            // Bottom: ONE single obvious End Intercom action
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 240
                height: 60
                radius: 30
                color: endArea.pressed ? "#521A22" : "#24F87171"
                border.width: 1.5
                border.color: Theme.critical

                Text {
                    anchors.centerIn: parent
                    text: "End Intercom"
                    font.family: Theme.display
                    font.pixelSize: 22
                    font.weight: Font.DemiBold
                    color: Theme.text
                }

                MouseArea {
                    id: endArea
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: if (panel.call) panel.relay.control(panel.call.id, "disconnect")
                }

                Accessible.role: Accessible.Button
                Accessible.name: "End Intercom"
            }
        }
    }

    // =========================================================================
    // IDLE / INITIATE INTERCOM & HANDOFFS SHEET (when no live call is active)
    // =========================================================================
    ColumnLayout {
        visible: panel.call === null
        anchors.fill: parent
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "RELAY"
                font.family: Theme.display
                font.pixelSize: 28
                font.letterSpacing: 2.0
                font.weight: Font.DemiBold
                color: Theme.text
                Layout.fillWidth: true
            }
            TerminalButton { text: "Close"; onClicked: panel.close() }
        }

        TerminalText {
            text: panel.relay.message
            visible: text.length > 0
            wrapMode: Text.WordWrap
            color: Theme.champagne
            Layout.fillWidth: true
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            ColumnLayout {
                width: panel.availableWidth
                spacing: 14

                // Pending incoming offers (private calls / handoffs)
                Repeater {
                    model: panel.sessions
                    delegate: ColumnLayout {
                        id: offerRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 8
                        TerminalText { text: panel.requestTitle(offerRow.modelData); wrapMode: Text.WordWrap; Layout.fillWidth: true }
                        RowLayout {
                            visible: offerRow.modelData.status === "offered" && offerRow.modelData.incoming
                            TerminalButton { text: "Accept"; enabled: !panel.relay.active; onClicked: panel.acceptRequest(offerRow.modelData.id) }
                            TerminalButton { text: "Decline"; onClicked: panel.relay.control(offerRow.modelData.id, "decline") }
                        }
                        TerminalButton { visible: !offerRow.modelData.incoming && offerRow.modelData.status === "offered"; text: "Cancel"; onClicked: panel.relay.control(offerRow.modelData.id, "disconnect") }
                        Rectangle { Layout.fillWidth: true; height: 1; color: "#18B5C5D2" }
                    }
                }

                // ALWAYS-AVAILABLE PUSH-TO-TALK INTERCOM (Select destination + Hold TALK)
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    visible: panel.peers.length > 0

                    TerminalText {
                        text: "INSTANT HOUSEHOLD INTERCOM"
                        font.pixelSize: 12; font.letterSpacing: 1.8; color: Theme.cyan
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 10
                        Repeater {
                            model: panel.peers
                            delegate: TerminalButton {
                                required property var modelData
                                text: modelData.name + (modelData.room ? " · " + modelData.room : "") + (modelData.online ? "" : " (Offline)")
                                selected: panel.activePeer && panel.activePeer.id === modelData.id
                                enabled: modelData.online
                                onClicked: panel.selectedPeerId = modelData.id
                            }
                        }
                    }

                    // Massive instant Hold-to-Talk button (initiates instant session + transmits immediately!)
                    Rectangle {
                        id: quickTalkBtn
                        Layout.fillWidth: true
                        Layout.preferredHeight: 112
                        radius: 24
                        readonly property bool canInstantTalk: !!(panel.activePeer && panel.activePeer.online && !panel.sentinel)
                        color: quickTalkArea.pressed
                               ? Theme.champagne
                               : canInstantTalk ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.16) : Qt.rgba(1, 1, 1, 0.04)
                        border.width: 2
                        border.color: quickTalkArea.pressed ? Theme.champagne : canInstantTalk ? Theme.cyan : Qt.rgba(1, 1, 1, 0.12)
                        opacity: canInstantTalk ? 1.0 : 0.45

                        RowLayout {
                            anchors.centerIn: parent
                            spacing: 16
                            Glyph {
                                width: 34; height: 34; name: "voice"
                                ink: quickTalkArea.pressed ? "#050A12" : Theme.cyan
                            }
                            ColumnLayout {
                                spacing: 2
                                Text {
                                    text: quickTalkArea.pressed
                                          ? ("TALKING TO " + (panel.activePeer?.name || "").toUpperCase())
                                          : ("HOLD TO TALK TO " + (panel.activePeer?.name || "TERMINAL").toUpperCase())
                                    font.family: Theme.display; font.pixelSize: 24; font.weight: Font.Bold; font.letterSpacing: 1.4
                                    color: quickTalkArea.pressed ? "#050A12" : Theme.text
                                }
                                Text {
                                    text: quickTalkArea.pressed ? "Release to stop transmitting" : "Instant two-way intercom · Receiving mic stays off until they reply"
                                    font.family: Theme.sans; font.pixelSize: 13
                                    color: quickTalkArea.pressed ? "#050A12" : Theme.titanium
                                }
                            }
                        }

                        MouseArea {
                            id: quickTalkArea
                            anchors.fill: parent
                            enabled: quickTalkBtn.canInstantTalk
                            cursorShape: Qt.PointingHandCursor
                            onPressed: {
                                if (!panel.activePeer) return
                                panel.pendingHoldTalk = true
                                if (typeof tabletStatus !== "undefined" && tabletStatus.playRelayChime) tabletStatus.playRelayChime()
                                panel.relay.request("intercom", panel.activePeer.id)
                            }
                            onReleased: {
                                panel.pendingHoldTalk = false
                                panel.relay.talk(false)
                            }
                            onCanceled: {
                                panel.pendingHoldTalk = false
                                panel.relay.talk(false)
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Hold to talk to " + (panel.activePeer?.name || "terminal")
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        visible: !!(panel.activePeer && panel.activePeer.online)
                        TerminalButton { text: "Send chat"; subtle: true; onClicked: if (panel.activePeer) panel.relay.request("conversation", panel.activePeer.id) }
                        TerminalButton { text: "Send screen"; subtle: true; onClicked: if (panel.activePeer) panel.relay.request("content", panel.activePeer.id) }
                        TerminalButton { text: "Move media"; subtle: true; onClicked: if (panel.activePeer) panel.relay.request("playback", panel.activePeer.id) }
                    }
                }
            }
        }
    }
}
