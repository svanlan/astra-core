pragma ComponentBehavior: Bound
import QtCore
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

Popup {
    id: cinema
    required property MediaPlayer player
    property var entry
    property bool live: false
    signal surf(int delta)
    signal restart()
    property var nextEpisode
    property var previousEpisode
    property var chapters: []
    property string message: ""
    property bool failed: false
    property bool canRetry: false
    property bool floating: false
    property bool controlsShown: true
    property bool canceledAutoplay: false
    property int countdown: 0
    property alias output: video
    signal retryRequested()
    signal episodeRequested(var episode)

    readonly property bool nearEnd: !!nextEpisode && player.duration > 0 && player.position > 0
        && player.duration - player.position <= 15000
    readonly property bool ended: player.mediaStatus === MediaPlayer.EndOfMedia
    readonly property bool buffering: player.mediaStatus === MediaPlayer.BufferingMedia ||
        player.mediaStatus === MediaPlayer.StalledMedia
    readonly property bool keyboardControls: closeControl.visualFocus || pictureMode.visualFocus ||
        playControl.visualFocus || backTen.visualFocus || forwardTen.visualFocus ||
        previousControl.visualFocus || nextControl.visualFocus || tracks.visualFocus || timeline.visualFocus ||
        nextPrompt.visualFocus || cancelPrompt.visualFocus || retry.visualFocus
    readonly property bool holdControls: !player.playing || settingsMenu.visible || timeline.pressed ||
        keyboardControls || failed || !!message || playControl.down || backTen.down ||
        forwardTen.down || nextControl.down || previousControl.down || tracks.down || pictureMode.down

    parent: Overlay.overlay
    width: floating ? Math.min(parent?.width * 0.5 || 420, 520) : parent?.width || 1
    height: floating ? width * 9 / 16 + 45 : parent?.height || 1
    x: floating && parent ? parent.width - width - 12 : 0
    y: floating && parent ? parent.height - height - 12 : 0
    padding: 0
    modal: !floating
    focus: !floating
    closePolicy: floating ? Popup.NoAutoClose : Popup.CloseOnEscape
    background: Rectangle { color: "#030708"; border.color: cinema.floating ? Theme.accentEdge : "transparent" }

    Settings {
        id: preferences
        category: "CinemaPlayback"
        property int autoplaySeconds: 10
    }

    function resetControls() {
        controlsShown = true
        canceledAutoplay = false
        countdown = 0
        settingsMenu.close()
    }
    function reveal() {
        controlsShown = true
        if (hideControls.running) hideControls.restart()
    }
    function seek(target) {
        if (player.seekable && player.duration > 0)
            player.position = Math.max(0, Math.min(target, player.duration - 250))
        reveal()
    }
    function togglePlayback() {
        if (ended) seek(0)
        if (player.playing) player.pause()
        else player.play()
        reveal()
    }
    function timestamp(ms) {
        const seconds = Math.max(0, Math.floor(ms / 1000))
        const minutes = Math.floor(seconds / 60)
        const tail = String(seconds % 60).padStart(2, "0")
        return minutes >= 60 ? Math.floor(minutes / 60) + ":" + String(minutes % 60).padStart(2, "0") + ":" + tail
                             : minutes + ":" + tail
    }
    function labels(tracks, audio) {
        const result = []
        for (let index = 0; index < tracks.length; ++index) {
            const track = tracks[index]
            const title = track.stringValue(MediaMetaData.Title)
            const language = track.stringValue(MediaMetaData.Language)
            const codec = audio ? track.stringValue(MediaMetaData.AudioCodec) : ""
            result.push([title || language || ((audio ? "Audio " : "Subtitle ") + (index + 1)),
                         title && language && title !== language ? language : "", codec].filter(Boolean).join(" · "))
        }
        return result
    }

    onOpened: reveal()
    onAboutToHide: settingsMenu.close()
    Connections {
        target: cinema.player
        function onPlayingChanged() {
            if (!cinema.player.playing) cinema.reveal()
        }
    }
    onEndedChanged: {
        if (ended && nextEpisode && !canceledAutoplay && !floating) {
            reveal()
            countdown = preferences.autoplaySeconds
        }
        else if (!ended) countdown = 0
    }
    onFloatingChanged: {
        reveal()
        if (floating) countdown = 0
    }
    Timer {
        id: hideControls
        interval: 3000
        running: cinema.visible && !cinema.floating && cinema.controlsShown && !cinema.holdControls
        onTriggered: cinema.controlsShown = false
    }
    Timer {
        interval: 1000
        repeat: true
        running: cinema.countdown > 0 && cinema.ended && cinema.visible && !settingsMenu.visible &&
                 Qt.application.state === Qt.ApplicationActive
        onTriggered: {
            cinema.countdown--
            if (!cinema.countdown && cinema.nextEpisode) cinema.episodeRequested(cinema.nextEpisode)
        }
    }

    Item {
        anchors.fill: parent
        VideoOutput {
            id: video
            anchors.fill: parent
            anchors.bottomMargin: cinema.floating ? 45 : 0
        }
        MouseArea {
            id: videoSurface
            anchors.fill: video
            activeFocusOnTab: !cinema.floating
            Accessible.role: Accessible.Button
            Accessible.name: cinema.floating ? "Expand playback" :
                cinema.controlsShown ? "Hide playback controls" : "Show playback controls"
            function toggleControls() {
                if (cinema.floating) cinema.floating = false
                else if (cinema.controlsShown) cinema.controlsShown = false
                else cinema.reveal()
            }
            Accessible.onPressAction: toggleControls()
            Keys.onReturnPressed: toggleControls()
            Keys.onSpacePressed: toggleControls()
            onClicked: toggleControls()
        }

        Item {
            anchors.fill: parent
            enabled: !cinema.floating && cinema.controlsShown
            visible: opacity > 0
            Accessible.ignored: !enabled
            opacity: enabled ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.fast } }
            Rectangle {
                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                height: 145
                gradient: Gradient {
                    GradientStop { position: 0; color: "#E3030708" }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
            RowLayout {
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: Math.max(12, width * 0.021)
                spacing: 12
                TerminalButton {
                    id: closeControl
                    text: "Back"
                    Accessible.name: "Exit playback"
                    onClicked: cinema.close()
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    TerminalText {
                        Layout.fillWidth: true
                        text: cinema.entry?.name || "Cinema"
                        elide: Text.ElideRight
                        font.pixelSize: 28
                        font.weight: Font.DemiBold
                    }
                    TerminalText {
                        visible: !!text
                        text: [cinema.entry?.season != null ? "Season " + cinema.entry.season : "",
                               cinema.entry?.episode != null ? "Episode " + cinema.entry.episode : ""].filter(Boolean).join(" · ")
                        color: Theme.success
                    }
                }
            }
            Rectangle {
                anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                height: bottomControls.implicitHeight + 65
                gradient: Gradient {
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 1; color: "#F0030708" }
                }
            }
            ColumnLayout {
                id: bottomControls
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: Math.max(12, width * 0.021)
                spacing: 4
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    TerminalButton {
                        visible: cinema.live
                        text: "CH −"
                        onClicked: cinema.surf(-1)
                    }
                    TerminalButton {
                        visible: cinema.live
                        text: "CH +"
                        onClicked: cinema.surf(1)
                    }
                    TerminalButton {
                        visible: cinema.live
                        text: "Restart"
                        onClicked: cinema.restart()
                    }
                    TerminalButton {
                        id: previousControl
                        text: "Previous"; glyphName: "previous"
                        Accessible.name: "Previous episode"
                        visible: !!cinema.previousEpisode
                        onClicked: cinema.episodeRequested(cinema.previousEpisode)
                    }
                    TerminalButton {
                        id: backTen
                        text: "−10 s"
                        Accessible.name: "Rewind 10 seconds"
                        enabled: cinema.player.seekable
                        onClicked: cinema.seek(cinema.player.position - 10000)
                    }
                    TerminalButton {
                        id: playControl
                        glyphName: cinema.player.playing ? "pause" : "play"
                        text: cinema.player.playing ? "Pause" : "Play"
                        primary: true
                        enabled: cinema.player.source.toString() !== "" && !cinema.failed
                        onClicked: cinema.togglePlayback()
                    }
                    TerminalButton {
                        id: forwardTen
                        text: "+10 s"
                        Accessible.name: "Forward 10 seconds"
                        enabled: cinema.player.seekable
                        onClicked: cinema.seek(cinema.player.position + 10000)
                    }
                    TerminalButton {
                        id: nextControl
                        text: "Next"; glyphName: "next"
                        Accessible.name: "Next episode"
                        visible: !!cinema.nextEpisode
                        onClicked: cinema.episodeRequested(cinema.nextEpisode)
                    }
                    TerminalButton {
                        id: tracks
                        text: "Settings"; glyphName: "settings"
                        Accessible.name: "Playback settings, audio and subtitles"
                        onClicked: { cinema.reveal(); settingsMenu.open() }
                    }
                    TerminalButton {
                        id: pictureMode
                        text: "Float"
                        Accessible.name: "Continue playback in a floating window inside ASTRA"
                        enabled: cinema.player.source.toString() !== ""
                        onClicked: cinema.floating = true
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { text: cinema.timestamp(timeline.pressed ? timeline.previewPosition : cinema.player.position) }
                    TerminalSlider {
                        id: timeline
                        property real previewPosition: 0
                        Layout.fillWidth: true
                        Accessible.name: "Playback position"
                        from: 0
                        to: Math.max(1, cinema.player.duration)
                        enabled: cinema.player.seekable && cinema.player.duration > 0
                        Binding {
                            target: timeline
                            property: "value"
                            value: cinema.player.position
                            when: !timeline.pressed
                            restoreMode: Binding.RestoreNone
                        }
                        onPressedChanged: {
                            if (pressed) {
                                previewPosition = value
                                cinema.reveal()
                            } else cinema.seek(previewPosition)
                        }
                        onMoved: {
                            previewPosition = value
                            if (!pressed) cinema.seek(value)
                        }
                        Repeater {
                            model: cinema.chapters
                            delegate: Rectangle {
                                required property int modelData
                                visible: modelData < cinema.player.duration
                                x: timeline.leftPadding + timeline.availableWidth * modelData / timeline.to
                                y: (timeline.height - height) / 2
                                width: 2; height: 7; radius: 1
                                color: "#D8F4E8"
                            }
                        }
                    }
                    TerminalText { text: "−" + cinema.timestamp(cinema.player.duration - (timeline.pressed ? timeline.previewPosition : cinema.player.position)) }
                }
            }
        }

        RowLayout {
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.margins: 4
            height: 43
            visible: cinema.floating
            TerminalText { Layout.fillWidth: true; text: cinema.entry?.name || "Cinema"; elide: Text.ElideRight }
            IconControl {
                glyphName: cinema.player.playing ? "pause" : "play"
                Accessible.name: cinema.player.playing ? "Pause" : "Play"
                onClicked: cinema.togglePlayback()
            }
            IconControl { glyphName: "expand"; Accessible.name: "Expand playback"; onClicked: cinema.floating = false }
            TerminalButton { text: "Close"; Accessible.name: "Dismiss floating playback"; onClicked: cinema.close() }
        }

        ColumnLayout {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: cinema.floating ? 48 : (cinema.controlsShown ? bottomControls.height + 30 : 25)
            width: Math.min(parent.width - 30, 600)
            visible: !!cinema.message || cinema.buffering
            TerminalText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                text: cinema.message || "Buffering " + Math.round(cinema.player.bufferProgress * 100) + "%"
                style: Text.Outline
                styleColor: "#081013"
            }
            TerminalButton {
                id: retry
                Layout.alignment: Qt.AlignHCenter
                text: "Retry from saved position"
                visible: cinema.failed && !cinema.floating
                enabled: cinema.canRetry
                onClicked: cinema.retryRequested()
            }
        }

        Rectangle {
            anchors.right: parent.right; anchors.top: parent.top
            anchors.rightMargin: 22
            anchors.topMargin: 120
            width: Math.min(parent.width - 44, 400)
            height: nextContent.implicitHeight + 20
            radius: 8
            color: "#DD091419"
            border.color: Theme.controlBorder
            visible: !!cinema.nextEpisode && cinema.controlsShown && !cinema.floating && !cinema.canceledAutoplay &&
                     (cinema.nearEnd || cinema.ended)
            ColumnLayout {
                id: nextContent
                anchors.fill: parent
                anchors.margins: 10
                TerminalText {
                    Layout.fillWidth: true
                    text: cinema.countdown ? "Up next in " + cinema.countdown + " s" : "Up next"
                    color: Theme.success
                }
                TerminalText { Layout.fillWidth: true; text: cinema.nextEpisode?.name || ""; elide: Text.ElideRight }
                RowLayout {
                    TerminalButton { id: nextPrompt; text: "Play now"; primary: true; onClicked: cinema.episodeRequested(cinema.nextEpisode) }
                    TerminalButton {
                        id: cancelPrompt
                        text: "Cancel"
                        onClicked: { cinema.canceledAutoplay = true; cinema.countdown = 0 }
                    }
                }
            }
        }
    }

    Popup {
        id: settingsMenu
        onClosed: if (cinema.visible) cinema.reveal()
        parent: Overlay.overlay
        modal: true
        focus: true
        width: Math.min(parent?.width - 40 || 500, 550)
        anchors.centerIn: parent
        padding: 18
        background: InstrumentFrame { fill: Theme.panel; edge: Theme.controlBorder }
        contentItem: ColumnLayout {
            spacing: 12
            TerminalText { text: "Playback settings"; font.pixelSize: 29 }
            TerminalText { text: "Audio"; visible: cinema.player.audioTracks.length > 0 }
            TerminalSelect {
                Layout.fillWidth: true
                visible: cinema.player.audioTracks.length > 0
                Accessible.name: "Audio track"
                model: cinema.labels(cinema.player.audioTracks, true)
                currentIndex: cinema.player.activeAudioTrack
                onActivated: index => cinema.player.activeAudioTrack = index
            }
            TerminalText { text: "Subtitles"; visible: cinema.player.subtitleTracks.length > 0 }
            TerminalSelect {
                Layout.fillWidth: true
                visible: cinema.player.subtitleTracks.length > 0
                Accessible.name: "Subtitle track"
                model: ["Off"].concat(cinema.labels(cinema.player.subtitleTracks, false))
                currentIndex: cinema.player.activeSubtitleTrack + 1
                onActivated: index => cinema.player.activeSubtitleTrack = index - 1
            }
            TerminalText {
                visible: !cinema.player.subtitleTracks.length
                text: "No subtitle tracks available"
                color: Theme.muted
            }
            TerminalText { text: "Autoplay countdown" }
            TerminalSelect {
                readonly property var seconds: [0, 5, 10, 15]
                Layout.fillWidth: true
                Accessible.name: "Autoplay countdown"
                model: ["Off", "5 seconds", "10 seconds", "15 seconds"]
                currentIndex: Math.max(0, seconds.indexOf(preferences.autoplaySeconds))
                onActivated: index => {
                    preferences.autoplaySeconds = seconds[index]
                    if (cinema.ended && cinema.nextEpisode && !cinema.canceledAutoplay)
                        cinema.countdown = preferences.autoplaySeconds
                }
            }
            TerminalButton { text: "Done"; onClicked: settingsMenu.close() }
        }
    }
}
