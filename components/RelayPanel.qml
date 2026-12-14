import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Full-Screen Immersive RELAY Intercom
// Always edge-to-edge full screen (never a boxed dialog) whether initiating or receiving.
// - Prominent speaker/room identity + destination selector when idle
// - Massive unmistakable circular TALK button (mic stays HARD-OFF until physically held)
// - One obvious End Intercom / Exit RELAY button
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
    readonly property var pendingOffers: sessions.filter(s => s.status === "offered" && s.incoming)
    readonly property bool isMuted: (call?.muted || []).includes(VoiceController.core.terminalId)
    readonly property bool canTalk: call !== null
                                  ? (!isMuted && (!call.talker || call.talker === VoiceController.core.terminalId))
                                  : !!(activePeer && activePeer.online && !sentinel)
    readonly property string targetLabel: call !== null
                                        ? (call.incoming ? call.source_name : call.target_name)
                                        : (activePeer ? activePeer.name : "No Terminals Online")
    signal acceptRequest(string id)
    signal openKidsMessage()

    onCallChanged: {
        if (call !== null && pendingHoldTalk && talkButton.pressed && canTalk && !panel.relay.talking && !panel.relay.requestingTalk) {
            pendingHoldTalk = false
            panel.relay.talk(true)
        }
        if (call === null) {
            pendingHoldTalk = false
        }
    }

    // ALWAYS edge-to-edge full-screen immersive RELAY stage
    width: parent ? parent.width : 1280
    height: parent ? parent.height : 800
    x: 0
    y: 0
    padding: 0
    modal: true
    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: "#050910"
        radius: 0
        border.width: 0
    }

    function requestTitle(s) {
        const kind = ({conversation: "Conversation", content: "Displayed content", playback: "Playback", intercom: "Intercom", announcement: "Announcement"})[s.kind] || "Request"
        const direction = s.incoming ? " from " + s.source_name : " to " + s.target_name
        return kind + direction
    }

    onOpened: {
        if (!returnFocus && ApplicationWindow.window) returnFocus = ApplicationWindow.window.activeFocusItem
    }
    onSentinelChanged: if (sentinel) close()
    onClosed: {
        pendingHoldTalk = false
        panel.relay.talk(false)
        if (returnFocus && returnFocus.forceActiveFocus) returnFocus.forceActiveFocus()
        returnFocus = null
    }

    Connections {
        target: panel.relay
        function onChanged() {
            if (panel.relay.active && panel.pendingHoldTalk && talkButton.pressed && !panel.relay.talking && !panel.relay.requestingTalk) {
                panel.pendingHoldTalk = false
                panel.relay.talk(true)
            }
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

    // Full-screen atmospheric radial illumination behind TALK button
    Canvas {
        anchors.fill: parent
        property bool talking: panel.relay.talking || panel.pendingHoldTalk
        property bool liveCall: panel.call !== null
        onTalkingChanged: requestPaint()
        onLiveCallChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return
            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, "#040810")
            bg.addColorStop(1.0, "#09111E")
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            const g = ctx.createRadialGradient(w * 0.5, h * 0.52, 24, w * 0.5, h * 0.52, Math.min(w, h) * 0.65)
            g.addColorStop(0.0, talking ? "rgba(240,74,90,0.30)" : liveCall ? "rgba(128,222,244,0.22)" : "rgba(240,74,90,0.14)")
            g.addColorStop(0.55, "rgba(10,18,30,0.45)")
            g.addColorStop(1.0, "rgba(5,9,16,0.0)")
            ctx.fillStyle = g
            ctx.fillRect(0, 0, w, h)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 36; anchors.rightMargin: 36
        anchors.topMargin: 28; anchors.bottomMargin: 28
        spacing: 18

        // Top: Destination Selector Pills (when idle) + Prominent Room/Terminal Name + Mic Privacy Pill
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignHCenter
            spacing: 10

            // Destination terminal pills (fixed height reserved so talkButton NEVER shifts under finger!)
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                Layout.minimumHeight: 42
                Layout.maximumHeight: 42
                RowLayout {
                    anchors.centerIn: parent
                    opacity: panel.call === null ? 1.0 : 0.0
                    enabled: panel.call === null
                    spacing: 10
                    Rectangle {
                        implicitHeight: 38; implicitWidth: kjLbl.implicitWidth + 28; radius: 19
                        color: Qt.rgba(0.15, 0.39, 0.92, 0.35)
                        border.width: 1.5; border.color: "#60A5FA"
                        Text { id: kjLbl; anchors.centerIn: parent; text: "🎙 Message Jensen"; color: "#FEF08A"; font.pixelSize: 14; font.bold: true }
                        MouseArea { anchors.fill: parent; onClicked: { panel.close(); panel.openKidsMessage() } }
                    }
                    Repeater {
                        model: panel.peers
                        delegate: Rectangle {
                            id: peerPill
                            required property var modelData
                            readonly property bool chosen: panel.activePeer && panel.activePeer.id === modelData.id
                            height: 36; implicitWidth: peerLbl.implicitWidth + 28; radius: 18
                            color: chosen ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22) : Qt.rgba(1, 1, 1, 0.05)
                            border.width: 1.5; border.color: chosen ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                            opacity: modelData.online ? 1.0 : 0.45
                            TerminalText {
                                id: peerLbl; anchors.centerIn: parent
                                text: peerPill.modelData.name + (peerPill.modelData.room ? " · " + peerPill.modelData.room : "") + (peerPill.modelData.online ? "" : " (Offline)")
                                font.pixelSize: 14; font.weight: peerPill.chosen ? Font.DemiBold : Font.Normal
                                color: peerPill.chosen ? Theme.cyan : Theme.titanium
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                enabled: peerPill.modelData.online
                                onClicked: panel.selectedPeerId = peerPill.modelData.id
                            }
                        }
                    }
                }
            }

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: panel.relay.talking
                      ? "SPEAKING TO " + panel.targetLabel.toUpperCase()
                      : (panel.relay.requestingTalk || panel.pendingHoldTalk)
                        ? "CONNECTING TO " + panel.targetLabel.toUpperCase()
                        : panel.call !== null
                          ? panel.targetLabel.toUpperCase()
                          : ("INTERCOM · " + panel.targetLabel.toUpperCase())
                font.family: Theme.display
                font.pixelSize: Math.min(56, Math.max(36, panel.width * 0.042))
                font.letterSpacing: 3.0
                font.weight: Font.Bold
                color: Theme.text
            }

            // Clear, child-friendly live microphone privacy status pill
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                height: 38
                radius: 19
                implicitWidth: liveStateTxt.implicitWidth + 32
                color: panel.relay.talking ? "#F04A5A"
                     : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? Theme.champagne
                     : "#1A80DEF4"
                border.width: 1
                border.color: panel.relay.talking ? "#FF8A95"
                            : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? Theme.champagne
                            : Theme.glacier

                Text {
                    id: liveStateTxt
                    anchors.centerIn: parent
                    font.family: Theme.display
                    font.pixelSize: 17
                    font.letterSpacing: 1.0
                    font.weight: Font.DemiBold
                    color: (panel.relay.talking || panel.relay.requestingTalk || panel.pendingHoldTalk) ? "#050A12" : Theme.glacier
                    text: panel.relay.talking
                          ? "YOUR MIC IS ON — SPEAK NOW"
                          : (panel.relay.requestingTalk || panel.pendingHoldTalk)
                            ? "CONNECTING MICROPHONE…"
                            : panel.call !== null
                              ? "LISTENING · YOUR MIC IS OFF"
                              : "READY · YOUR MIC IS OFF UNTIL HELD"
                }
            }

            TerminalText {
                Layout.alignment: Qt.AlignHCenter
                text: panel.relay.message
                visible: text.length > 0
                color: Theme.champagne
                font.pixelSize: 14
            }
        }

        // Pending incoming handoff offers (only shown if a private handoff offer exists)
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            visible: panel.call === null && panel.pendingOffers.length > 0
            spacing: 12
            Repeater {
                model: panel.pendingOffers
                delegate: Rectangle {
                    id: offerCard
                    required property var modelData
                    height: 48; implicitWidth: offerRow.implicitWidth + 24; radius: 24
                    color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                    border.width: 1; border.color: Theme.cyan
                    RowLayout {
                        id: offerRow; anchors.centerIn: parent; spacing: 10
                        TerminalText { text: panel.requestTitle(offerCard.modelData); font.pixelSize: 14 }
                        TerminalButton { text: "Accept"; primary: true; implicitHeight: 34; enabled: !panel.relay.active; onClicked: panel.acceptRequest(offerCard.modelData.id) }
                        TerminalButton { text: "Decline"; subtle: true; implicitHeight: 34; onClicked: panel.relay.control(offerCard.modelData.id, "decline") }
                    }
                }
            }
        }

        // Fluid horizontal acoustic waveform
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 10
            Layout.preferredHeight: 54

            Repeater {
                model: 19
                delegate: Rectangle {
                    required property int index
                    width: 7
                    radius: 4
                    height: (panel.relay.talking || panel.pendingHoldTalk)
                            ? 20 + ((index * 19) % 34)
                            : (panel.call && panel.call.talker && panel.call.talker !== VoiceController.core.terminalId)
                              ? 16 + ((index * 23) % 36)
                              : 8 + ((index * 7) % 10)
                    color: (panel.relay.talking || panel.pendingHoldTalk) ? "#FF6B7A" : Theme.glacier
                    Behavior on height { NumberAnimation { duration: Theme.fast } }
                }
            }
        }

        // Center: MASSIVE, UNMISTAKABLE CIRCULAR HOLD-TO-TALK CORE (works both when idle & in live call!)
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // Breathing crimson outer aura
            Rectangle {
                anchors.centerIn: parent
                readonly property real baseSize: talkButton.width + 38
                width: baseSize; height: baseSize; radius: baseSize / 2
                color: (panel.relay.talking || panel.pendingHoldTalk)
                       ? Qt.rgba(0.95, 0.25, 0.34, 0.34)
                       : Qt.rgba(0.95, 0.25, 0.34, 0.18)
                SequentialAnimation on scale {
                    running: Theme.motion && panel.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.96; to: 1.12; duration: (panel.relay.talking || panel.pendingHoldTalk) ? 650 : 2200; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.12; to: 0.96; duration: (panel.relay.talking || panel.pendingHoldTalk) ? 650 : 2200; easing.type: Easing.InOutSine }
                }
            }

            Button {
                id: talkButton
                objectName: "relayTalk"
                anchors.centerIn: parent
                readonly property real btnSize: Math.min(280, Math.max(210, panel.height * 0.34))
                width: btnSize
                height: btnSize
                enabled: panel.canTalk
                onCanceled: {
                    panel.pendingHoldTalk = false
                    panel.relay.talk(false)
                }
                onEnabledChanged: {
                    if (!enabled && !panel.relay.talking) {
                        panel.pendingHoldTalk = false
                    }
                }
                onPressedChanged: {
                    if (pressed) {
                        if (panel.call !== null || panel.relay.active) {
                            panel.pendingHoldTalk = false
                            panel.relay.talk(true)
                        } else if (panel.activePeer && panel.activePeer.online) {
                            panel.pendingHoldTalk = true
                            if (typeof tabletStatus !== "undefined" && tabletStatus.playRelayChime) tabletStatus.playRelayChime()
                            panel.relay.request("intercom", panel.activePeer.id)
                        }
                    } else {
                        panel.pendingHoldTalk = false
                        panel.relay.talk(false)
                    }
                }

                background: Rectangle {
                    radius: width / 2
                    color: panel.relay.talking ? "#F04A5A"
                         : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? Theme.champagne
                         : talkButton.enabled ? "#1B1622" : "#121D2B"
                    border.width: (panel.relay.talking || panel.relay.requestingTalk || panel.pendingHoldTalk) ? 6 : 5
                    border.color: panel.relay.talking ? Theme.text
                                : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? Theme.champagne
                                : talkButton.enabled ? "#F04A5A" : "#4A6480"
                }

                contentItem: ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 8

                    Glyph {
                        Layout.alignment: Qt.AlignHCenter
                        name: "voice"
                        width: 58; height: 58
                        ink: (panel.relay.talking || panel.relay.requestingTalk || panel.pendingHoldTalk) ? "#050A12" : "#FF6B7A"
                    }

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: panel.relay.talking ? "SPEAKING"
                            : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? "CONNECTING"
                            : "HOLD"
                        font.family: Theme.display
                        font.pixelSize: panel.relay.requestingTalk || panel.pendingHoldTalk ? 28 : 38
                        font.letterSpacing: 3.0
                        font.weight: Font.Bold
                        color: (panel.relay.talking || panel.relay.requestingTalk || panel.pendingHoldTalk) ? "#050A12" : Theme.text
                    }

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: panel.relay.talking ? "Release when done"
                            : (panel.relay.requestingTalk || panel.pendingHoldTalk) ? "Keep holding…"
                            : talkButton.enabled ? "Press & hold to transmit" : "Wait for turn"
                        font.family: Theme.sans
                        font.pixelSize: 16
                        color: (panel.relay.talking || panel.relay.requestingTalk || panel.pendingHoldTalk) ? "#050A12" : Theme.titanium
                    }
                }

                Accessible.role: Accessible.Button
                Accessible.name: (panel.relay.talking || panel.pendingHoldTalk) ? "Speaking, release to stop" : "Hold to talk"
            }
        }

        // Bottom: ONE obvious End Intercom / Exit button
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            width: 240
            height: 58
            radius: 29
            color: endArea.pressed ? "#521A22" : (panel.call !== null ? "#24F87171" : Qt.rgba(1, 1, 1, 0.08))
            border.width: 1.5
            border.color: panel.call !== null ? Theme.critical : Qt.rgba(1, 1, 1, 0.24)

            Text {
                anchors.centerIn: parent
                text: panel.call !== null ? "End Intercom" : "Exit RELAY"
                font.family: Theme.display
                font.pixelSize: 21
                font.weight: Font.DemiBold
                color: Theme.text
            }

            MouseArea {
                id: endArea
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (panel.call) panel.relay.control(panel.call.id, "disconnect")
                    else panel.close()
                }
            }

            Accessible.role: Accessible.Button
            Accessible.name: panel.call !== null ? "End Intercom" : "Exit RELAY"
        }
    }
}
