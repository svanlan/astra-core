import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Item {
    id: popup
    required property var core
    anchors.fill: parent
    visible: opened

    property bool opened: false
    property bool isDadReply: false
    property string senderName: "Jensen"
    property string messageText: ""
    property string audioUrl: ""
    property string statusNote: ""
    property int recSeconds: 0

    function showKidMessage(args) {
        isDadReply = false
        senderName = String(args.child_name || "Jensen")
        messageText = String(args.text || "Sent you a message!")
        audioUrl = String(args.audio_url || "")
        statusNote = ""
        recSeconds = 0
        opened = true
        if (core) {
            if (audioUrl.length > 0 && core.playJuniorAudioUrl) core.playJuniorAudioUrl(audioUrl)
            else if (core.speakKids) core.speakKids("Message from " + senderName + ". " + messageText)
        }
    }

    function showDadReply(args) {
        isDadReply = true
        senderName = String(args.sender_name || "Dad")
        messageText = String(args.text || "Voice message from Dad!")
        audioUrl = String(args.audio_url || "")
        statusNote = ""
        recSeconds = 0
        opened = true
        if (core) {
            if (audioUrl.length > 0 && core.playJuniorAudioUrl) core.playJuniorAudioUrl(audioUrl)
            else if (core.speakKids) core.speakKids("Message from Dad. " + messageText)
        }
    }

    function dismiss() {
        if (core && core.parentVoiceRecording) core.cancelParentVoiceRecord()
        if (!isDadReply && core && core.ackKidsMessages) core.ackKidsMessages()
        opened = false
        statusNote = ""
    }

    Timer {
        interval: 1000; repeat: true
        running: popup.opened && popup.core && popup.core.parentVoiceRecording
        onTriggered: popup.recSeconds++
    }

    Connections {
        target: popup.core
        ignoreUnknownSignals: true
        function onKidsReplySent(ok, msg) {
            if (!popup.opened) return
            popup.statusNote = msg || (ok ? "Sent!" : "Failed to send.")
            if (ok) autoCloseTimer.restart()
        }
    }
    Timer { id: autoCloseTimer; interval: 1800; onTriggered: popup.opened = false }

    // Scrim
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.02, 0.04, 0.12, 0.78)
        MouseArea { anchors.fill: parent; onClicked: popup.dismiss() }
    }

    // Card
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 620)
        implicitHeight: cardCol.implicitHeight + 44
        radius: 26
        gradient: Gradient {
            GradientStop { position: 0.0; color: popup.isDadReply ? "#0C2D48" : "#2D1048" }
            GradientStop { position: 1.0; color: "#0A1024" }
        }
        border.width: 2.5
        border.color: popup.isDadReply ? "#38BDF8" : "#F472B6"

        ColumnLayout {
            id: cardCol
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 22
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: popup.isDadReply ? ("💙 VOICE MESSAGE FROM " + popup.senderName.toUpperCase())
                                           : ("🎙 " + popup.senderName.toUpperCase() + " SENT A MESSAGE!")
                    color: popup.isDadReply ? "#67E8F9" : "#FDE047"
                    font.family: Theme.display; font.pixelSize: 22; font.bold: true
                    Layout.fillWidth: true; wrapMode: Text.WordWrap
                }
                Rectangle {
                    implicitWidth: 42; implicitHeight: 42; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.35)
                    Text { anchors.centerIn: parent; text: "✕"; color: "#FFFFFF"; font.pixelSize: 18; font.bold: true }
                    MouseArea { anchors.fill: parent; onClicked: popup.dismiss() }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: msgTxt.implicitHeight + 24
                radius: 16
                color: Qt.rgba(1, 1, 1, 0.10)
                border.width: 1.5; border.color: popup.isDadReply ? "#38BDF8" : "#F472B6"
                Text {
                    id: msgTxt
                    anchors.fill: parent; anchors.margins: 12
                    text: "\"" + popup.messageText + "\""
                    color: "#FFFFFF"; font.pixelSize: 20; font.bold: true; wrapMode: Text.WordWrap
                }
            }

            // Play attached voice audio button
            Rectangle {
                visible: popup.audioUrl.length > 0
                Layout.fillWidth: true; implicitHeight: 52; radius: 16
                color: "#0284C7"; border.width: 2; border.color: "#7DD3FC"
                Text {
                    anchors.centerIn: parent
                    text: popup.isDadReply ? "▶ PLAY DAD'S VOICE AGAIN" : ("▶ PLAY " + popup.senderName.toUpperCase() + "'S VOICE")
                    color: "#FFFFFF"; font.pixelSize: 17; font.bold: true
                }
                MouseArea { anchors.fill: parent; onClicked: if (popup.core && popup.core.playJuniorAudioUrl) popup.core.playJuniorAudioUrl(popup.audioUrl) }
            }

            // Parent Voice Reply Controls (on ATLAS when Jensen sends a message!)
            Rectangle {
                visible: !popup.isDadReply
                Layout.fillWidth: true; implicitHeight: 60; radius: 18
                color: (popup.core && popup.core.parentVoiceRecording) ? "#DC2626" : "#2563EB"
                border.width: 2.2; border.color: "#FEF08A"
                Text {
                    anchors.centerIn: parent
                    text: (popup.core && popup.core.parentVoiceRecording)
                          ? ("📤 RECORDING (" + popup.recSeconds + "s) — TAP TO SEND VOICE REPLY!")
                          : "🎙 TAP TO RECORD VOICE REPLY TO JENSEN"
                    color: "#FFFFFF"; font.pixelSize: 17; font.bold: true
                }
                MouseArea {
                    anchors.fill: parent
                    onClicked: {
                        if (!popup.core) return
                        if (!popup.core.parentVoiceRecording) {
                            popup.recSeconds = 0
                            const err = popup.core.startParentVoiceRecord()
                            if (err && err.length > 0) popup.statusNote = err
                            else popup.statusNote = "🔴 Listening… speak your reply, then tap again to send!"
                        } else {
                            popup.statusNote = "📤 Sending voice reply to Jensen…"
                            popup.core.stopAndSendParentVoiceReply("")
                        }
                    }
                }
            }

            // Quick 1-tap replies for Dad on ATLAS
            Flow {
                visible: !popup.isDadReply
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: ["Coming right now!", "5 minutes buddy!", "Awesome job!", "Goodnight buddy! 🌙"]
                    delegate: Rectangle {
                        required property string modelData
                        height: 44; width: qLbl.implicitWidth + 26; radius: 14
                        color: Qt.rgba(1, 1, 1, 0.12); border.width: 1.5; border.color: Qt.rgba(1, 1, 1, 0.30)
                        Text { id: qLbl; anchors.centerIn: parent; text: modelData; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                        MouseArea { anchors.fill: parent; onClicked: { popup.statusNote = "Sending…"; popup.core.sendParentTextReply(modelData) } }
                    }
                }
            }

            // Dismiss button for Kids Dad-Reply popup
            Rectangle {
                visible: popup.isDadReply
                Layout.fillWidth: true; implicitHeight: 50; radius: 16
                color: "#22C55E"
                Text { anchors.centerIn: parent; text: "✓ Got it!"; color: "#052E16"; font.pixelSize: 18; font.bold: true }
                MouseArea { anchors.fill: parent; onClicked: popup.dismiss() }
            }

            Text {
                visible: popup.statusNote.length > 0
                Layout.fillWidth: true
                text: popup.statusNote; color: "#86EFAC"; font.pixelSize: 15; font.bold: true
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            }
        }
    }
}
