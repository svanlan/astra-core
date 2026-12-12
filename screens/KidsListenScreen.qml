import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

Rectangle {
    id: listen
    required property var core
    property var musicItems: []
    property var bedtimeStories: []
    property string activeTab: "music" // music | stories | all
    property var currentTrack: null
    property bool shuffleMode: false
    property bool muted: false
    property real savedVolume: 0.82
    property string statusText: ""
    property bool justSynced: false
    property bool wasBusy: false
    readonly property bool isRefreshing: Boolean(core && core.juniorBusy)
    signal backRequested()
    signal playbackStarted()

    radius: 24
    color: Qt.rgba(0.06, 0.08, 0.22, 0.88)
    border.width: 1.8
    border.color: Qt.rgba(0.96, 0.45, 0.71, 0.55)

    onIsRefreshingChanged: {
        if (wasBusy && !isRefreshing) {
            justSynced = true
            syncReset.restart()
        }
        wasBusy = isRefreshing
    }
    Timer { id: syncReset; interval: 1800; onTriggered: listen.justSynced = false }

    readonly property var allAudioItems: {
        const out = []
        for (let m of (musicItems || [])) out.push(m)
        for (let s of (bedtimeStories || [])) out.push(s)
        return out
    }

    readonly property var visibleList: {
        if (activeTab === "music") return musicItems || []
        if (activeTab === "stories") return bedtimeStories || []
        return allAudioItems
    }

    function playTrack(track) {
        if (!track) return
        if (currentTrack && currentTrack.id === track.id) {
            togglePlayPause()
            return
        }
        playbackStarted()
        currentTrack = track
        statusText = "Loading..."
        player.stop()
        const url = core && core.juniorFullUrl ? core.juniorFullUrl(track.audio_url || track.media_url || "") : ""
        if (url) {
            player.source = url
            player.play()
        } else {
            statusText = "Audio URL unavailable"
        }
    }

    function togglePlayPause() {
        if (player.playbackState === MediaPlayer.PlayingState) player.pause()
        else if (player.source.toString().length > 0) { playbackStarted(); player.play() }
    }

    function stopAudio() {
        player.stop()
        currentTrack = null
        statusText = ""
    }

    function playOffset(delta) {
        const list = visibleList.length > 0 ? visibleList : allAudioItems
        if (!list.length) return
        if (shuffleMode && list.length > 1) {
            let pick = Math.floor(Math.random() * list.length)
            if (currentTrack && list[pick].id === currentTrack.id) pick = (pick + 1) % list.length
            playTrack(list[pick])
            return
        }
        let idx = -1
        if (currentTrack) {
            for (let i = 0; i < list.length; i++) {
                if (list[i].id === currentTrack.id) { idx = i; break }
            }
        }
        const nextIdx = (idx + delta + list.length) % list.length
        playTrack(list[nextIdx])
    }

    function fmtMs(ms) {
        const s = Math.max(0, Math.floor((ms || 0) / 1000))
        const m = Math.floor(s / 60)
        const r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    function fmtDurSec(sec) {
        const s = Math.max(0, Math.round(Number(sec || 0)))
        if (s <= 0) return ""
        const m = Math.floor(s / 60)
        const r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    AudioOutput {
        id: audioOut
        volume: listen.muted ? 0.0 : volSlider.value
    }

    MediaPlayer {
        id: player
        audioOutput: audioOut
        onPlaybackStateChanged: {
            if (playbackState === MediaPlayer.PlayingState) listen.statusText = "Playing"
            else if (playbackState === MediaPlayer.PausedState) listen.statusText = "Paused"
            else if (playbackState === MediaPlayer.StoppedState && !listen.currentTrack) listen.statusText = ""
        }
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.LoadingMedia || mediaStatus === MediaPlayer.BufferingMedia) {
                listen.statusText = "Buffering..."
            } else if (mediaStatus === MediaPlayer.BufferedMedia && playbackState === MediaPlayer.PlayingState) {
                listen.statusText = "Playing"
            } else if (mediaStatus === MediaPlayer.EndOfMedia) {
                if ((listen.visibleList.length > 1) || (listen.allAudioItems.length > 1)) {
                    listen.playOffset(1)
                } else {
                    listen.statusText = "Finished"
                }
            }
        }
        onErrorOccurred: (err, errStr) => {
            listen.statusText = "Audio error: " + (errStr || "Unable to play")
        }
    }

    // Gentle equalizer animation ticker when playing
    property int eqTick: 0
    Timer {
        interval: 140
        running: listen.visible && player.playbackState === MediaPlayer.PlayingState
        repeat: true
        onTriggered: listen.eqTick++
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        // ==================== HEADER & CATEGORY PILLS ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Text {
                text: "🎧 LISTEN"
                color: "#F9A8D4"
                font.family: Theme.display
                font.pixelSize: 24
                font.bold: true
            }

            Repeater {
                model: [
                    { k: "music",   l: "🎵 Songs (" + (listen.musicItems ? listen.musicItems.length : 0) + ")",         c1: "#EC4899", c2: "#9D174D", rim: "#F9A8D4" },
                    { k: "stories", l: "📖 Stories (" + (listen.bedtimeStories ? listen.bedtimeStories.length : 0) + ")", c1: "#6366F1", c2: "#3730A3", rim: "#A5B4FC" },
                    { k: "all",     l: "✨ All (" + listen.allAudioItems.length + ")",                                   c1: "#0EA5E9", c2: "#0369A1", rim: "#7DD3FC" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool sel: listen.activeTab === modelData.k
                    implicitHeight: 40
                    implicitWidth: tabLbl.implicitWidth + 28
                    radius: 20
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: sel ? modelData.c1 : Qt.rgba(1, 1, 1, 0.09) }
                        GradientStop { position: 1.0; color: sel ? modelData.c2 : Qt.rgba(1, 1, 1, 0.04) }
                    }
                    border.width: sel ? 2 : 1
                    border.color: sel ? modelData.rim : Qt.rgba(1, 1, 1, 0.20)
                    Text { id: tabLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: listen.activeTab = modelData.k }
                }
            }

            Item { Layout.fillWidth: true }

            // Play All / Shuffle quick pill
            Rectangle {
                visible: listen.visibleList.length > 0
                implicitHeight: 38
                implicitWidth: playAllTxt.implicitWidth + 26
                radius: 19
                color: "#22C55E"
                border.width: 1.5; border.color: "#86EFAC"
                Text { id: playAllTxt; anchors.centerIn: parent; text: "▶ Play All"; color: "#052E16"; font.bold: true; font.pixelSize: 14 }
                KidsTapFeedback { onTapped: { if (listen.visibleList.length > 0) listen.playTrack(listen.visibleList[0]) } }
            }

            // Refresh button with live feedback
            Rectangle {
                implicitHeight: 38
                implicitWidth: syncTxt.implicitWidth + 24
                radius: 19
                color: listen.justSynced ? Qt.rgba(0.13, 0.77, 0.37, 0.28) : Qt.rgba(1, 1, 1, 0.11)
                border.width: 1.5
                border.color: listen.justSynced ? "#4ADE80" : Qt.rgba(0.82, 0.90, 1.0, 0.35)
                Text {
                    id: syncTxt; anchors.centerIn: parent
                    text: listen.isRefreshing ? "↻ Syncing..." : (listen.justSynced ? "✓ Updated" : "↻ Refresh")
                    color: listen.justSynced ? "#86EFAC" : "#FFFFFF"
                    font.pixelSize: 13; font.bold: true
                }
                KidsTapFeedback {
                    onTapped: {
                        if (listen.core && listen.core.refreshJuniorState) listen.core.refreshJuniorState(true)
                    }
                }
            }
        }

        // ==================== SONG & STORY COVER GRID ====================
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            GridView {
                id: audioGrid
                anchors.fill: parent
                clip: true
                visible: listen.visibleList.length > 0
                readonly property int cols: Math.max(3, Math.floor(width / 225))
                cellWidth: Math.floor(width / cols)
                cellHeight: 208
                model: listen.visibleList

                delegate: Item {
                    required property var modelData
                    required property int index
                    width: audioGrid.cellWidth - 12
                    height: audioGrid.cellHeight - 12
                    readonly property bool isCurrent: Boolean(listen.currentTrack && listen.currentTrack.id === modelData.id)
                    readonly property bool isPlayingHere: isCurrent && player.playbackState === MediaPlayer.PlayingState
                    readonly property bool isSong: (modelData.media_type || "bedtime") === "music"
                    readonly property string coverSrc: {
                        const raw = modelData.cover_url || ""
                        return (raw && listen.core && listen.core.juniorFullUrl) ? listen.core.juniorFullUrl(raw) : ""
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 22
                        clip: true
                        gradient: Gradient {
                            GradientStop {
                                position: 0.0
                                color: isSong
                                    ? (index % 4 === 0 ? "#EC4899" : index % 4 === 1 ? "#8B5CF6" : index % 4 === 2 ? "#06B6D4" : "#F59E0B")
                                    : (index % 3 === 0 ? "#4338CA" : index % 3 === 1 ? "#6D28D9" : "#0F766E")
                            }
                            GradientStop { position: 1.0; color: "#111632" }
                        }
                        border.width: isCurrent ? 3.2 : 1.8
                        border.color: isCurrent ? "#38BDF8" : (isSong ? "#F9A8D4" : "#A5B4FC")

                        // Uploaded album cover artwork
                        Image {
                            id: artImg
                            anchors.fill: parent; anchors.margins: 2
                            visible: coverSrc.length > 0 && status === Image.Ready
                            source: coverSrc
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            smooth: true
                        }

                        // Decorative vinyl record graphic when no cover art is uploaded
                        Rectangle {
                            visible: !(coverSrc.length > 0 && artImg.status === Image.Ready)
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: parent.top; anchors.topMargin: 22
                            width: 84; height: 84; radius: 42
                            color: Qt.rgba(0.05, 0.08, 0.20, 0.65)
                            border.width: 2; border.color: Qt.rgba(1, 1, 1, 0.28)
                            Text {
                                anchors.centerIn: parent
                                text: isSong ? "🎵" : "📖"
                                font.pixelSize: 38
                            }
                        }

                        // Top-left type badge
                        Rectangle {
                            anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 10
                            implicitHeight: 24; implicitWidth: typeBadgeTxt.implicitWidth + 14; radius: 12
                            color: Qt.rgba(0.04, 0.07, 0.18, 0.82)
                            border.width: 1; border.color: isSong ? "#F9A8D4" : "#A5B4FC"
                            Text {
                                id: typeBadgeTxt; anchors.centerIn: parent
                                text: isSong ? "🎵 SONG" : "📖 STORY"
                                color: isSong ? "#FBCFE8" : "#C7D2FE"
                                font.pixelSize: 10; font.bold: true
                            }
                        }

                        // Top-right duration pill OR animated equalizer when playing
                        Rectangle {
                            anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 10
                            visible: isPlayingHere || listen.fmtDurSec(modelData.duration_sec).length > 0
                            implicitHeight: 24; implicitWidth: isPlayingHere ? 44 : (durTxt.implicitWidth + 14); radius: 12
                            color: isPlayingHere ? "#0284C7" : Qt.rgba(0.04, 0.07, 0.18, 0.82)
                            Text {
                                id: durTxt; visible: !isPlayingHere; anchors.centerIn: parent
                                text: listen.fmtDurSec(modelData.duration_sec)
                                color: "#E2E8F0"; font.pixelSize: 11; font.bold: true
                            }
                            Row {
                                visible: isPlayingHere
                                anchors.centerIn: parent; spacing: 3
                                Repeater {
                                    model: 4
                                    delegate: Rectangle {
                                        required property int index
                                        width: 4; radius: 2; color: "#FEF08A"
                                        anchors.bottom: parent.bottom
                                        height: 5 + ((listen.eqTick + index * 3) % 4) * 3
                                    }
                                }
                            }
                        }

                        // Bottom gradient scrim + Track Title + Artist/Description
                        Rectangle {
                            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                            anchors.margins: 2
                            height: 84; radius: 18
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                GradientStop { position: 0.40; color: Qt.rgba(0.03, 0.05, 0.14, 0.86) }
                                GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                            }
                            ColumnLayout {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                anchors.leftMargin: 12; anchors.rightMargin: 12; anchors.bottomMargin: 10
                                spacing: 2
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.title || "Track"
                                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                                    wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: isPlayingHere ? "🔊 Now Playing" : (modelData.description || "Tap to play")
                                    color: isPlayingHere ? "#38BDF8" : "#CBD5E1"
                                    font.pixelSize: 11; font.bold: isPlayingHere; elide: Text.ElideRight; maximumLineCount: 1
                                }
                            }
                        }

                        KidsTapFeedback {
                            pressedScale: 0.94
                            onTapped: listen.playTrack(modelData)
                        }
                    }
                }
            }

            // Friendly Empty State
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(540, parent.width * 0.82)
                visible: listen.visibleList.length === 0
                spacing: 12
                Text { Layout.alignment: Qt.AlignHCenter; text: listen.activeTab === "stories" ? "📖" : "🎵"; font.pixelSize: 56 }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: listen.activeTab === "stories" ? "No Bedtime Stories Yet" : "No Songs Uploaded Yet"
                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                }
                Text {
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                    text: "Open NEXUS → ASTRA-KIDS (JUNIOR) → Media Upload & Library to upload MP3 songs or change any existing recording to Music / Song (Listen)."
                    color: "#CBD5F5"; font.pixelSize: 15; wrapMode: Text.WordWrap
                }
            }
        }

        // ==================== BUILT-IN KID-FRIENDLY NOW-PLAYING BAR ====================
        Rectangle {
            visible: Boolean(listen.currentTrack)
            Layout.fillWidth: true
            Layout.preferredHeight: 82
            radius: 22
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#311B5C" }
                GradientStop { position: 1.0; color: "#15193B" }
            }
            border.width: 2
            border.color: "#F472B6"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14; anchors.rightMargin: 14
                spacing: 12

                // Cover thumbnail
                Rectangle {
                    width: 56; height: 56; radius: 14; clip: true
                    color: "#4C1D95"; border.width: 1.5; border.color: "#F9A8D4"
                    readonly property string npArt: (listen.currentTrack && listen.currentTrack.cover_url && listen.core && listen.core.juniorFullUrl)
                        ? listen.core.juniorFullUrl(listen.currentTrack.cover_url) : ""
                    Image { anchors.fill: parent; visible: parent.npArt.length > 0; source: parent.npArt; fillMode: Image.PreserveAspectCrop }
                    Text { anchors.centerIn: parent; visible: parent.npArt.length === 0; text: "🎵"; font.pixelSize: 26 }
                }

                // Track info + Seek Slider
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Text {
                            Layout.fillWidth: true
                            text: listen.currentTrack ? listen.currentTrack.title : ""
                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 17; font.bold: true; elide: Text.ElideRight
                        }
                        Text {
                            text: listen.statusText
                            color: "#38BDF8"; font.pixelSize: 12; font.bold: true
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Text { text: listen.fmtMs(player.position); color: "#CBD5E1"; font.pixelSize: 11; font.bold: true }
                        Slider {
                            id: seekSlider
                            Layout.fillWidth: true
                            from: 0
                            to: Math.max(1000, player.duration)
                            value: pressed ? value : player.position
                            onMoved: player.setPosition(value)
                        }
                        Text { text: listen.fmtMs(player.duration); color: "#CBD5E1"; font.pixelSize: 11; font.bold: true }
                    }
                }

                // Transport buttons
                Rectangle {
                    width: 42; height: 42; radius: 21; color: Qt.rgba(1, 1, 1, 0.12)
                    Text { anchors.centerIn: parent; text: "⏮"; color: "#FFFFFF"; font.pixelSize: 18 }
                    KidsTapFeedback { activeRadius: 21; onTapped: listen.playOffset(-1) }
                }
                Rectangle {
                    width: 52; height: 52; radius: 26
                    color: "#EC4899"; border.width: 2; border.color: "#FBCFE8"
                    Text {
                        anchors.centerIn: parent
                        text: player.playbackState === MediaPlayer.PlayingState ? "⏸" : "▶"
                        color: "#FFFFFF"; font.pixelSize: 22; font.bold: true
                    }
                    KidsTapFeedback { activeRadius: 26; onTapped: listen.togglePlayPause() }
                }
                Rectangle {
                    width: 42; height: 42; radius: 21; color: Qt.rgba(1, 1, 1, 0.12)
                    Text { anchors.centerIn: parent; text: "⏭"; color: "#FFFFFF"; font.pixelSize: 18 }
                    KidsTapFeedback { activeRadius: 21; onTapped: listen.playOffset(1) }
                }
                Rectangle {
                    width: 40; height: 40; radius: 20
                    color: listen.shuffleMode ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                    border.width: listen.shuffleMode ? 1.5 : 0; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "🔀"; font.pixelSize: 16 }
                    KidsTapFeedback { activeRadius: 20; onTapped: listen.shuffleMode = !listen.shuffleMode }
                }

                // Volume control
                Rectangle {
                    width: 36; height: 36; radius: 18; color: Qt.rgba(1, 1, 1, 0.10)
                    Text { anchors.centerIn: parent; text: listen.muted ? "🔇" : "🔊"; font.pixelSize: 16 }
                    KidsTapFeedback {
                        activeRadius: 18
                        onTapped: {
                            listen.muted = !listen.muted
                            if (!listen.muted && volSlider.value < 0.05) volSlider.value = listen.savedVolume
                        }
                    }
                }
                Slider {
                    id: volSlider
                    Layout.preferredWidth: 88
                    from: 0.0; to: 1.0; value: 0.82
                    onMoved: { listen.muted = (value <= 0.01); if (!listen.muted) listen.savedVolume = value }
                }
                Rectangle {
                    width: 36; height: 36; radius: 18; color: Qt.rgba(0.94, 0.27, 0.27, 0.30); border.width: 1; border.color: "#FCA5A5"
                    Text { anchors.centerIn: parent; text: "⏹"; color: "#FFFFFF"; font.pixelSize: 14 }
                    KidsTapFeedback { activeRadius: 18; onTapped: listen.stopAudio() }
                }
            }
        }
    }
}
