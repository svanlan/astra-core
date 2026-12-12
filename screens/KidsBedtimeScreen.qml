import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

Item {
    id: bedtime
    required property var core
    required property var stories
    required property var profile
    required property string talkLabel
    property var activeStory: null
    property int sleepMinutesLeft: 0
    property string calmingSound: ""
    signal backRequested()
    signal talkToDadRequested()

    function playStory(story) {
        if (!story) return
        activeStory = story
        calmingSound = ""
        storyPlayer.stop()
        const url = core ? core.juniorFullUrl(story.audio_url || "") : ""
        if (url) {
            storyPlayer.source = url
            storyPlayer.play()
        }
    }

    function playCalming(name, sourceId) {
        activeStory = null
        calmingSound = name
        storyPlayer.stop()
        const url = core ? core.juniorFullUrl("/v1/media/audio/" + sourceId) : ""
        if (url) {
            storyPlayer.source = url
            storyPlayer.play()
        }
    }

    function formatClock(d) {
        return ClockPreferences.formatTime(d, false)
    }

    function formatSec(ms) {
        const s = Math.max(0, Math.floor((ms || 0) / 1000))
        const m = Math.floor(s / 60), r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    AudioOutput { id: storyOut; volume: volSlider.value }
    MediaPlayer {
        id: storyPlayer
        audioOutput: storyOut
    }

    Timer {
        interval: 60000; running: bedtime.sleepMinutesLeft > 0; repeat: true
        onTriggered: {
            bedtime.sleepMinutesLeft = Math.max(0, bedtime.sleepMinutesLeft - 1)
            if (bedtime.sleepMinutesLeft === 0) storyPlayer.pause()
        }
    }

    property date nowTime: new Date()
    Timer { interval: 1000; running: bedtime.visible; repeat: true; onTriggered: bedtime.nowTime = new Date() }

    // Calming original illustrated bedtime backdrop
    Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("../assets/kids/kids_bedtime_bg.jpg")
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.02, 0.03, 0.09, 0.42)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 14

        // Top Bar: Back Home + Large Dimmed Bedtime Clock + Talk to Dad
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Rectangle {
                implicitHeight: 46; implicitWidth: 140; radius: 23
                color: Qt.rgba(0.12, 0.18, 0.34, 0.78); border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.45)
                Text { anchors.centerIn: parent; text: "← Home"; color: "#EBF5FF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                MouseArea { anchors.fill: parent; onClicked: bedtime.backRequested() }
            }
            Item { Layout.fillWidth: true }
            ColumnLayout {
                spacing: 0
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: bedtime.formatClock(bedtime.nowTime)
                    color: "#DCEBFF"
                    font.family: Theme.display; font.pixelSize: 54; font.bold: true
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "SWEET DREAMS, " + String((bedtime.profile && bedtime.profile.child_name) || "JENSEN").toUpperCase()
                    color: "#99B5DB"; font.pixelSize: 12; font.letterSpacing: 2.0; font.bold: true
                }
            }
            Item { Layout.fillWidth: true }
            Rectangle {
                implicitHeight: 48; implicitWidth: 172; radius: 24
                gradient: Gradient {
                    GradientStop { position: 0; color: "#F43F5E" }
                    GradientStop { position: 1; color: "#BE123C" }
                }
                border.width: 1.5; border.color: "#FDA4AF"
                Text { anchors.centerIn: parent; text: "🎙  " + bedtime.talkLabel; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true }
                MouseArea { anchors.fill: parent; onClicked: bedtime.talkToDadRequested() }
            }
        }

        // Main Split: Bedtime Stories Book Covers (Left) + Player, Calming Sounds & Bedroom Lights (Right)
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // Story Books Shelf
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 62
                radius: 22
                color: Qt.rgba(0.06, 0.09, 0.20, 0.74)
                border.width: 1.5; border.color: Qt.rgba(0.65, 0.80, 1.0, 0.26)

                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 10
                    Text { text: "BEDTIME STORIES"; color: "#FDE68A"; font.family: Theme.display; font.pixelSize: 16; font.letterSpacing: 1.8; font.bold: true }

                    GridView {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        clip: true
                        cellWidth: Math.max(168, width / 3)
                        cellHeight: 196
                        model: bedtime.stories || []
                        delegate: Item {
                            required property var modelData
                            width: GridView.view.cellWidth - 10
                            height: GridView.view.cellHeight - 10
                            readonly property bool playingThis: bedtime.activeStory && bedtime.activeStory.id === modelData.id

                            Rectangle {
                                anchors.fill: parent; radius: 18
                                color: playingThis ? Qt.rgba(0.28, 0.20, 0.56, 0.92) : Qt.rgba(0.11, 0.16, 0.32, 0.88)
                                border.width: playingThis ? 2.5 : 1.5
                                border.color: playingThis ? "#FDE047" : Qt.rgba(0.75, 0.85, 1.0, 0.30)

                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 10; spacing: 6
                                    Rectangle {
                                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 12; clip: true
                                        gradient: Gradient {
                                            GradientStop { position: 0; color: "#312E81" }
                                            GradientStop { position: 1; color: "#1E1B4B" }
                                        }
                                        Image {
                                            anchors.fill: parent
                                            visible: Boolean(modelData.cover_url)
                                            source: modelData.cover_url && bedtime.core ? bedtime.core.juniorFullUrl(modelData.cover_url) : ""
                                            fillMode: Image.PreserveAspectCrop
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            visible: !modelData.cover_url
                                            text: "📖"; font.pixelSize: 42
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true; text: modelData.title || "Bedtime Story"
                                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 15; font.bold: true; elide: Text.ElideRight
                                    }
                                    Text {
                                        text: (modelData.duration_sec > 0 ? bedtime.formatSec(modelData.duration_sec * 1000) : "Audio Story") + (playingThis ? " · Playing" : "")
                                        color: playingThis ? "#FDE047" : "#A5C0E5"; font.pixelSize: 12
                                    }
                                }
                                MouseArea { anchors.fill: parent; onClicked: bedtime.playStory(modelData) }
                            }
                        }
                    }
                    Text {
                        visible: !(bedtime.stories && bedtime.stories.length > 0)
                        text: "Upload your recorded bedtime stories in NEXUS → ASTRA-KIDS (JUNIOR) and they will appear here as illustrated book covers."
                        color: "#9BB3D4"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                    }
                }
            }

            // Right Column: Active Story Player + Calming Sounds + Approved Bedroom Lights
            ColumnLayout {
                Layout.fillHeight: true
                Layout.preferredWidth: 38
                Layout.fillWidth: true
                spacing: 12

                // Story Playback + Sleep Timer Card
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: 204; radius: 22
                    color: Qt.rgba(0.08, 0.12, 0.26, 0.82); border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.28)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 8
                        Text {
                            text: bedtime.activeStory ? bedtime.activeStory.title : (bedtime.calmingSound || "Pick a Bedtime Story")
                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Rectangle {
                                implicitWidth: 96; implicitHeight: 40; radius: 20
                                color: "#38BDF8"
                                Text { anchors.centerIn: parent; text: storyPlayer.playbackState === MediaPlayer.PlayingState ? "⏸ Pause" : "▶ Play"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                                MouseArea { anchors.fill: parent; onClicked: storyPlayer.playbackState === MediaPlayer.PlayingState ? storyPlayer.pause() : storyPlayer.play() }
                            }
                            Text {
                                text: bedtime.formatSec(storyPlayer.position) + " / " + bedtime.formatSec(storyPlayer.duration)
                                color: "#B8D0F0"; font.pixelSize: 13
                            }
                            Item { Layout.fillWidth: true }
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text { text: "🔊"; font.pixelSize: 16 }
                            Slider { id: volSlider; Layout.fillWidth: true; from: 0.0; to: 1.0; value: 0.75 }
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            Text { text: "Sleep:"; color: "#9BB3D4"; font.pixelSize: 12 }
                            Repeater {
                                model: [0, 10, 20, 30]
                                delegate: Rectangle {
                                    required property int modelData
                                    implicitHeight: 28; implicitWidth: 54; radius: 14
                                    color: bedtime.sleepMinutesLeft === modelData && modelData > 0 ? "#FDE047" : Qt.rgba(1, 1, 1, 0.10)
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData === 0 ? "Off" : (modelData + "m")
                                        color: bedtime.sleepMinutesLeft === modelData && modelData > 0 ? "#111827" : "#DCEBFF"
                                        font.pixelSize: 12; font.bold: true
                                    }
                                    MouseArea { anchors.fill: parent; onClicked: bedtime.sleepMinutesLeft = modelData }
                                }
                            }
                        }
                    }
                }

                // Calming Sounds + Bedroom Lights Card
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                    color: Qt.rgba(0.08, 0.12, 0.26, 0.82); border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.28)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 10
                        Text { text: "CALMING SOUNDS"; color: "#93C5FD"; font.pixelSize: 12; font.letterSpacing: 1.5; font.bold: true }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: 38; radius: 14
                                color: bedtime.calmingSound === "Jupiter Space Hum" ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                                Text { anchors.centerIn: parent; text: "🌌 Space Hum"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                                MouseArea { anchors.fill: parent; onClicked: bedtime.playCalming("Jupiter Space Hum", "jove-jupiter-samples") }
                            }
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: 38; radius: 14
                                color: bedtime.calmingSound === "Solar Lullaby" ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                                Text { anchors.centerIn: parent; text: "✨ Starlight"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                                MouseArea { anchors.fill: parent; onClicked: bedtime.playCalming("Solar Lullaby", "jove-solar-2000") }
                            }
                        }
                        Text { text: "BEDROOM LIGHTS"; color: "#FDE68A"; font.pixelSize: 12; font.letterSpacing: 1.5; font.bold: true; Layout.topMargin: 8 }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: {
                                    const permitted = (bedtime.profile && bedtime.profile.permitted_devices) || []
                                    const areas = (bedtime.core && bedtime.core.home && (bedtime.core.home.areas || bedtime.core.home.rooms)) || []
                                    const out = []
                                    for (let a of areas) {
                                        for (let l of (a.lights || [])) {
                                            if (permitted.length === 0 || permitted.indexOf(l.entity_id) >= 0) out.push(l)
                                        }
                                    }
                                    return out.slice(0, 4)
                                }
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool isOn: modelData.state === "on" || modelData.on === true
                                    implicitHeight: 42; implicitWidth: lightTxt.implicitWidth + 28; radius: 16
                                    color: isOn ? "#D97706" : Qt.rgba(1, 1, 1, 0.10)
                                    border.width: 1.5; border.color: isOn ? "#FDE68A" : Qt.rgba(1, 1, 1, 0.22)
                                    Text {
                                        id: lightTxt; anchors.centerIn: parent
                                        text: (isOn ? "💡 " : "🌙 ") + (modelData.name || "Light")
                                        color: "#FFFFFF"; font.pixelSize: 13; font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        onClicked: if (bedtime.core && bedtime.core.changeLights) bedtime.core.changeLights({ entities: [modelData.entity_id] }, { action: isOn ? "off" : "on" })
                                    }
                                }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }
        }
    }
}
