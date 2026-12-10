pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Item {
    id: root
    property var core: VoiceController.core
    property var media: VoiceController.media
    signal expandRequested
    readonly property var radioSources: (core.mediaCatalog.sources || []).filter(source=>["radio","recording","pending"].includes(source.engine)||source.id==="jove-spectrograph")
    property string maStatus: "checking"
    property string maFeedback: ""
    property var maPlayers: []
    property var maPlaylists: []
    property var maRecommendations: []
    property var musicResults: []
    property bool musicSearching: false
    property bool musicSyncing: false
    property var activePlaylist: null
    property var playlistTracks: []
    property bool playlistLoading: false

    property var lovelineMeta: ({})
    property double lovelineOffsetSec: 0
    property string lovelineFeedback: ""

    readonly property var playerChoices: [{player_id: "tablet", name: "This Tablet"}].concat(maPlayers)
    property int selectedPlayerIndex: 0
    readonly property var activePlayer: playerChoices[Math.max(0, Math.min(selectedPlayerIndex, playerChoices.length - 1))]

    function formatDuration(sec) {
        if (!sec || sec <= 0) return ""
        const m = Math.floor(sec / 60)
        const s = Math.floor(sec % 60)
        return m + ":" + (s < 10 ? "0" : "") + s
    }

    function seekLoveline(newOffset) {
        const maxBuf = Math.max(0, Number(lovelineMeta?.buffered_seconds || 0))
        const clamped = Math.max(0, Math.min(maxBuf, newOffset))
        lovelineOffsetSec = clamped
        lovelineFeedback = ""
        if (core.connected) core.playLoveline(clamped)
    }

    function openPlaylist(pl) {
        if (!pl || !pl.uri) return
        activePlaylist = pl
        playlistTracks = []
        playlistLoading = true
        maFeedback = ""
        core.fetchMusicPlaylist(pl.uri, pl.media_type || "playlist")
    }

    function refreshAll() {
        core.refreshMedia()
        if (core.connected) {
            core.fetchMusicStatus()
            core.fetchLovelineStatus()
        }
    }

    function runMusicSearch() {
        if (!core.connected || !musicSearch.text.trim()) return
        musicSearching = true
        maFeedback = ""
        core.searchMusic(musicSearch.text.trim())
    }

    Component.onCompleted: refreshAll()
    Timer {
        interval: 5000
        repeat: true
        running: root.visible && root.core.connected && (section.currentIndex === 1 || root.media.current?.id === "loveline-live")
        onTriggered: root.core.fetchLovelineStatus()
    }
    Connections {
        target: root.core
        ignoreUnknownSignals: true
        function onConnectionChanged() {
            if (root.core.connected) {
                root.core.fetchMusicStatus()
                root.core.fetchLovelineStatus()
            }
        }
        function onMusicStatusReady(data) {
            root.maStatus = data?.status || "unavailable"
            root.maPlayers = data?.players || []
            root.maPlaylists = data?.playlists || []
            root.maRecommendations = data?.recommendations || []
            if (data?.message && root.maStatus !== "connected") root.maFeedback = data.message
        }
        function onMusicSyncReady(ok, msg) {
            root.musicSyncing = false
            root.maFeedback = msg || (ok ? "Sync started." : "Sync failed.")
        }
        function onMusicSearchReady(data) {
            root.musicSearching = false
            root.musicResults = data?.items || []
            if (data?.message) root.maFeedback = data.message
        }
        function onMusicPlaylistReady(data) {
            root.playlistLoading = false
            root.playlistTracks = data?.tracks || []
            if (data?.message && root.playlistTracks.length === 0) root.maFeedback = data.message
        }
        function onMusicPlayReady(data) {
            if (!data?.ok) {
                root.maFeedback = data?.message || "Playback failed."
                return
            }
            if (data.mode === "playlist_tablet" && data.tracks?.length) {
                root.maFeedback = ""
                root.media.shuffle = false
                root.media.clearQueue()
                const label = (data.shuffled ? "SHUFFLED · " : "PLAYLIST · ") + (data.title || "YOUTUBE MUSIC").toUpperCase()
                const list = data.tracks.map(t => ({
                    id: t.uri || ("ma-" + Math.random()),
                    title: t.title || "Track",
                    source_name: t.artist || data.title || "YouTube Music",
                    classification: label,
                    engine: "music",
                    artwork_key: t.artwork_key || "",
                    stream_url: t.stream_url
                }))
                for (let i = 0; i < list.length; ++i) root.media.enqueue(list[i])
                root.media.play(list[0])
            } else if (data.mode === "tablet" && data.stream_url) {
                root.maFeedback = ""
                root.media.play({
                    id: data.uri || ("ma-" + Date.now()),
                    title: data.title || "YouTube Music",
                    source_name: data.artist || "Music Assistant",
                    classification: "YOUTUBE MUSIC",
                    engine: "music",
                    artwork_key: data.artwork_key || "",
                    stream_url: data.stream_url
                })
            } else if (data.message) {
                root.maFeedback = data.message
            }
        }
        function onMusicControlReady(ok, msg) {
            if (!ok && msg) root.maFeedback = msg
        }
        function onLovelineStatusReady(data) {
            root.lovelineMeta = data || {}
            if (data?.error && data?.status !== "connected") root.lovelineFeedback = data.error
            else if (data?.status === "connected") root.lovelineFeedback = ""
        }
        function onLovelinePlayReady(data) {
            if (!data?.ok || !data?.stream_url) {
                root.lovelineFeedback = data?.message || data?.error || "Could not start Loveline stream."
                return
            }
            root.lovelineMeta = data
            root.lovelineOffsetSec = Number(data.offset_seconds || 0)
            root.lovelineFeedback = ""
            const aired = data.originally_aired || (data.episode_date ? ("Episode Date: " + data.episode_date) : "Live Archive Stream")
            const offsetLabel = root.lovelineOffsetSec > 1 ? (" · -" + root.formatDuration(root.lovelineOffsetSec) + " REWIND") : " · LIVE"
            root.media.play({
                id: "loveline-live",
                title: data.stream_title || "Loveline",
                source_name: aired,
                classification: "LOVELINE" + offsetLabel,
                credits: data.icy_description || data.icy_genre || "",
                engine: "music",
                live: true,
                artwork_key: data.artwork_key || "",
                stream_url: data.stream_url
            })
        }
    }

    // Continuous HORIZON Obsidian atmospheric backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.background }
            GradientStop { position: 1.0; color: "#04070E" }
        }
    }

    ScrollView {
        id: bodyScroll
        anchors.fill: parent
        contentWidth: availableWidth
        contentHeight: audioBody.implicitHeight + 28
        clip: true
    ColumnLayout {
        id: audioBody
        x: 24; y: 14
        width: bodyScroll.availableWidth - 48
        spacing: 16
        RowLayout {
            Layout.fillWidth: true
            SectionTabs {
                Layout.fillWidth: true
                model: ["MUSIC","LOVELINE","SPACE RADIO","FAVORITES","QUEUE"]
                currentIndex: section.currentIndex
                onSelected: index => {
                    section.currentIndex = index
                    if (index === 1 && root.core.connected) root.core.fetchLovelineStatus()
                }
            }
            IconControl { glyphName: "refresh"; Accessible.name: "Refresh audio sources"; enabled: !root.core.mediaBusy; onClicked: root.refreshAll() }
        }
        TerminalSelect { id: section; objectName: "audioSection"; visible: false; model:["Music","Loveline","Space Radio","Favorites","Queue"] }
        // Premium atmospheric Now Playing hero stage — ONE unified transport deck (zero duplicated controls)
        Rectangle {
            Layout.fillWidth: true
            Layout.minimumHeight: 248
            Layout.preferredHeight: Math.max(264, root.height * 0.42)
            radius: 22
            clip: true
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1
            border.color: root.media.playing ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.34) : Qt.rgba(1, 1, 1, 0.08)

            // Artwork-derived atmospheric ambient wash
            Image {
                anchors.fill: parent
                source: root.media.current.artwork_url || ""
                fillMode: Image.PreserveAspectCrop
                opacity: 0.14
                visible: source !== ""
                asynchronous: true
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.06, 0.11, 0.72) }
                    GradientStop { position: 0.5; color: Qt.rgba(0.03, 0.05, 0.09, 0.88) }
                    GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.96) }
                }
            }
            Rectangle {
                width: 340; height: 340; radius: 170
                x: -60; y: -60
                color: root.media.playing ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.10) : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.06)
                visible: AppearanceSettings.decorations
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 14

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 24

                    // Prominent square album artwork
                    Rectangle {
                        Layout.preferredWidth: root.width < 600 ? 112 : 196
                        Layout.preferredHeight: root.width < 600 ? 112 : 196
                        Layout.alignment: Qt.AlignVCenter
                        color: "#060B13"
                        radius: 18
                        clip: true
                        border.width: 1.5
                        border.color: root.media.playing ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.45) : Qt.rgba(1, 1, 1, 0.12)

                        Image {
                            anchors.fill: parent
                            source: root.media.current.artwork_url || ""
                            fillMode: Image.PreserveAspectCrop
                            visible: source !== ""
                            asynchronous: true
                        }
                        MusicArt {
                            anchors.fill: parent
                            core: root.core
                            artKey: root.media.current.artwork_key || ""
                            decodeWidth: 480
                            visible: !root.media.current.artwork_url && !!artKey
                        }
                        ObservationImage {
                            anchors.fill: parent
                            core: root.core
                            mediaKey: root.media.current.thumbnail || ""
                            visible: !root.media.current.artwork_url && !root.media.current.artwork_key && !!mediaKey
                        }
                        Glyph {
                            anchors.centerIn: parent
                            width: 54; height: 54
                            name: "audio"
                            ink: Theme.muted
                            visible: !root.media.current.artwork_url && !root.media.current.artwork_key && !root.media.current.thumbnail
                        }
                    }

                    // Track metadata + single coherent transport & seek deck
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignVCenter
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            TerminalText {
                                Layout.fillWidth: true
                                text: (root.media.current.classification || "AUDIO CONSOLE").toUpperCase()
                                color: Theme.cyan
                                font.pixelSize: 12
                                font.letterSpacing: 2.0
                                elide: Text.ElideRight
                            }
                            IconControl { glyphName: "favorite"; Accessible.name: "Toggle favorite for current source"; enabled: !!root.media.current.id; onClicked: root.media.favorite(root.media.current) }
                            IconControl { glyphName: "queue"; Accessible.name: "Add current source to queue"; enabled: !!root.media.current.id; onClicked: root.media.enqueue(root.media.current) }
                            IconControl { glyphName: "expand"; Accessible.name: "Expand media player"; enabled: !!root.media.current.id; onClicked: root.expandRequested() }
                        }

                        TerminalText {
                            Layout.fillWidth: true
                            text: root.media.current.title || "Select a track, playlist, or stream"
                            font.family: Theme.display
                            font.pixelSize: 32
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }

                        TerminalText {
                            Layout.fillWidth: true
                            text: root.media.current.source_name || ""
                            color: Theme.muted
                            font.pixelSize: 16
                            elide: Text.ElideRight
                        }

                        // Seek scrubber + time readout
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            visible: root.media.seekable && !!root.media.current.id
                            spacing: 12
                            TerminalText {
                                text: Math.floor(root.media.position / 60000) + ":" + String(Math.floor(root.media.position / 1000) % 60).padStart(2, "0")
                                font.family: Theme.mono
                                font.pixelSize: 13
                                color: Theme.muted
                            }
                            TerminalSlider {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 34
                                from: 0
                                to: Math.max(1, root.media.duration)
                                value: pressed ? value : root.media.position
                                stepSize: 1000
                                Accessible.name: "Media playback position"
                                onMoved: root.media.seek(Math.round(value))
                            }
                            TerminalText {
                                text: root.media.duration > 0 ? (Math.floor(root.media.duration / 60000) + ":" + String(Math.floor(root.media.duration / 1000) % 60).padStart(2, "0")) : ""
                                font.family: Theme.mono
                                font.pixelSize: 13
                                color: Theme.muted
                            }
                        }

                        // Single unified transport + shuffle/repeat + volume row
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 4
                            spacing: 10
                            IconControl { glyphName: "previous"; Accessible.name: "Previous track"; enabled: (root.media.queue || []).length > 1; onClicked: root.media.next(-1) }
                            Rectangle {
                                width: 52; height: 52; radius: 26
                                color: root.media.playing ? Theme.cyan : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.16)
                                border.width: 1.5
                                border.color: Theme.cyan
                                Glyph {
                                    anchors.centerIn: parent
                                    width: 24; height: 24
                                    name: root.media.playing ? "pause" : "play"
                                    ink: root.media.playing ? "#050A12" : Theme.cyan
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: !!root.media.current.id
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.media.playing ? root.media.pause() : root.media.resume()
                                }
                                Accessible.role: Accessible.Button
                                Accessible.name: root.media.playing ? "Pause media" : "Play media"
                            }
                            IconControl { glyphName: "next"; Accessible.name: "Next track"; enabled: (root.media.queue || []).length > 1; onClicked: root.media.next(1) }
                            TerminalButton {
                                text: "Shuffle"
                                selected: root.media.shuffle
                                subtle: !root.media.shuffle
                                onClicked: root.media.shuffle = !root.media.shuffle
                            }
                            TerminalButton {
                                text: root.media.repeat === "off" ? "Repeat" : ("Repeat · " + root.media.repeat)
                                selected: root.media.repeat !== "off"
                                subtle: root.media.repeat === "off"
                                onClicked: {
                                    const modes = ["off", "all", "one"]
                                    root.media.repeat = modes[(modes.indexOf(root.media.repeat) + 1) % modes.length]
                                }
                            }
                            Item { Layout.fillWidth: true }
                            Glyph { width: 18; height: 18; name: "audio"; ink: Theme.muted }
                            TerminalSlider {
                                Layout.preferredWidth: root.width < 800 ? 90 : 140
                                Layout.preferredHeight: 36
                                from: 0; to: 100; stepSize: 1
                                value: root.media.volume
                                Accessible.name: "Media output volume"
                                onMoved: root.media.volume = Math.round(value)
                            }
                            TerminalText {
                                text: root.media.volume + "%"
                                font.family: Theme.mono
                                font.pixelSize: 13
                                color: Theme.muted
                            }
                        }
                    }

                    // Live spectrum visualization ONLY when decoded audio spectrum is actually active
                    SignalSpectrum {
                        Layout.preferredWidth: Math.min(180, root.width * 0.16)
                        Layout.fillHeight: true
                        visible: root.width >= 960 && (root.media.spectrum || []).length > 0
                        media: root.media
                    }
                }
            }
        }

        // TAB 0: MUSIC (Music Assistant / YouTube Music)
        Panel {
            Layout.fillWidth: true
            visible: section.currentIndex === 0
            ColumnLayout {
                anchors.fill: parent
                spacing: 10
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.small
                    StatusTag {
                        text: root.maStatus === "connected" ? "MUSIC ASSISTANT · READY" : "MUSIC ASSISTANT · " + root.maStatus.toUpperCase()
                        indicator: root.maStatus === "connected" ? Theme.success : Theme.warning
                    }
                    TerminalSelect {
                        Layout.fillWidth: true
                        Accessible.name: "Playback target"
                        model: root.playerChoices.map(p => p.name)
                        currentIndex: root.selectedPlayerIndex
                        onActivated: index => root.selectedPlayerIndex = index
                    }
                    RowLayout {
                        visible: root.activePlayer.player_id !== "tablet"
                        spacing: 4
                        IconControl { glyphName: "previous"; Accessible.name: "Speaker previous"; onClicked: root.core.controlMusicPlayer(root.activePlayer.player_id, "previous") }
                        IconControl { glyphName: "play"; Accessible.name: "Speaker play or pause"; onClicked: root.core.controlMusicPlayer(root.activePlayer.player_id, "play_pause") }
                        IconControl { glyphName: "next"; Accessible.name: "Speaker next"; onClicked: root.core.controlMusicPlayer(root.activePlayer.player_id, "next") }
                    }
                    TerminalButton {
                        text: root.musicSyncing ? "Syncing…" : "Sync Now"
                        enabled: root.core.connected && root.maStatus === "connected" && !root.musicSyncing
                        onClicked: {
                            root.musicSyncing = true
                            root.maFeedback = ""
                            root.core.syncMusic()
                        }
                    }
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: root.maFeedback !== ""
                    text: root.maFeedback
                    color: Theme.warning
                    micro: true
                    wrapMode: Text.Wrap
                }

                // Playlist / Album Detail View
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.activePlaylist !== null
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalButton {
                            text: "← Back"
                            onClicked: root.activePlaylist = null
                        }
                        MusicArt {
                            Layout.preferredWidth: 48
                            Layout.preferredHeight: 48
                            core: root.core
                            artKey: root.activePlaylist?.artwork_key || ""
                            decodeWidth: 128
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            TerminalText {
                                Layout.fillWidth: true
                                text: root.activePlaylist?.title || "Playlist"
                                font.family: Theme.display
                                font.pixelSize: 22
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            TerminalText {
                                Layout.fillWidth: true
                                text: root.playlistLoading ? "Loading songs…" : (root.playlistTracks.length + " songs")
                                color: Theme.muted
                                micro: true
                            }
                        }
                        TerminalButton {
                            text: "Shuffle"
                            primary: true
                            enabled: root.core.connected && !root.playlistLoading && root.playlistTracks.length > 0
                            onClicked: root.core.playMusic(
                                root.activePlaylist.uri,
                                root.activePlaylist.title,
                                root.activePlaylist.owner || "",
                                root.activePlayer.player_id,
                                true,
                                0
                            )
                        }
                        TerminalButton {
                            text: "Play All"
                            enabled: root.core.connected && !root.playlistLoading && root.playlistTracks.length > 0
                            onClicked: root.core.playMusic(
                                root.activePlaylist.uri,
                                root.activePlaylist.title,
                                root.activePlaylist.owner || "",
                                root.activePlayer.player_id,
                                false,
                                0
                            )
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                    Repeater {
                        model: root.playlistTracks
                        delegate: Rectangle {
                            id: songRow
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            implicitHeight: songContent.implicitHeight + 12
                            radius: 8
                            color: songTap.pressed ? Theme.panelRaised : "transparent"
                            RowLayout {
                                id: songContent
                                anchors.fill: parent
                                anchors.margins: 6
                                spacing: Theme.small
                                TerminalText {
                                    Layout.preferredWidth: 28
                                    text: (songRow.index + 1) + "."
                                    color: Theme.muted
                                    micro: true
                                    horizontalAlignment: Text.AlignRight
                                }
                                MusicArt {
                                    Layout.preferredWidth: 44
                                    Layout.preferredHeight: 44
                                    core: root.core
                                    artKey: songRow.modelData.artwork_key || ""
                                    decodeWidth: 128
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: songRow.modelData.title || "Track"
                                        font.family: Theme.display
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: songRow.modelData.artist || "Unknown artist"
                                        color: Theme.muted
                                        micro: true
                                        elide: Text.ElideRight
                                    }
                                }
                                TerminalText {
                                    text: root.formatDuration(songRow.modelData.duration)
                                    color: Theme.muted
                                    micro: true
                                    visible: text !== ""
                                }
                                TerminalButton {
                                    text: "Play"
                                    primary: true
                                    onClicked: root.core.playMusic(
                                        root.activePlaylist.uri,
                                        root.activePlaylist.title,
                                        root.activePlaylist.owner || "",
                                        root.activePlayer.player_id,
                                        false,
                                        songRow.index
                                    )
                                }
                            }
                            MouseArea {
                                id: songTap
                                anchors.fill: parent
                                anchors.rightMargin: 84
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.core.playMusic(
                                    root.activePlaylist.uri,
                                    root.activePlaylist.title,
                                    root.activePlaylist.owner || "",
                                    root.activePlayer.player_id,
                                    false,
                                    songRow.index
                                )
                            }
                        }
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        visible: !root.playlistLoading && root.playlistTracks.length === 0
                        text: "No songs found in this playlist."
                        color: Theme.muted
                    }
                }

                // Search & Library Playlists View
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.activePlaylist === null
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalField {
                            id: musicSearch
                            objectName: "musicSearch"
                            Layout.fillWidth: true
                            enabled: root.core.connected && root.maStatus === "connected"
                            placeholderText: "Search YouTube Music & library…"
                            Accessible.name: "Search YouTube Music"
                            onAccepted: root.runMusicSearch()
                        }
                        TerminalButton {
                            text: root.musicSearching ? "Searching…" : "Search"
                            primary: true
                            enabled: root.core.connected && root.maStatus === "connected" && !root.musicSearching
                            onClicked: root.runMusicSearch()
                        }
                    }
                    Repeater {
                        model: root.musicResults
                        delegate: RowLayout {
                            id: trackRow
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: Theme.small
                            MusicArt {
                                Layout.preferredWidth: 44
                                Layout.preferredHeight: 44
                                core: root.core
                                artKey: trackRow.modelData.artwork_key || ""
                                decodeWidth: 128
                            }
                            Item {
                                Layout.fillWidth: true
                                implicitHeight: searchInfo.implicitHeight
                                ColumnLayout {
                                    id: searchInfo
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    spacing: 1
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: trackRow.modelData.title
                                        font.family: Theme.display
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: (trackRow.modelData.artist || "Unknown artist") + "  ·  " + (trackRow.modelData.media_type || "track").toUpperCase()
                                        color: Theme.muted
                                        micro: true
                                        elide: Text.ElideRight
                                    }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: trackRow.modelData.media_type === "playlist" || trackRow.modelData.media_type === "album"
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: root.openPlaylist(trackRow.modelData)
                                }
                            }
                            TerminalButton {
                                text: "Shuffle"
                                visible: trackRow.modelData.media_type === "playlist" || trackRow.modelData.media_type === "album"
                                onClicked: root.core.playMusic(
                                    trackRow.modelData.uri,
                                    trackRow.modelData.title,
                                    trackRow.modelData.artist || "",
                                    root.activePlayer.player_id,
                                    true,
                                    0
                                )
                            }
                            TerminalButton {
                                text: "Play"
                                primary: true
                                onClicked: root.core.playMusic(
                                    trackRow.modelData.uri,
                                    trackRow.modelData.title,
                                    trackRow.modelData.artist || "",
                                    root.activePlayer.player_id,
                                    false,
                                    0
                                )
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border; visible: root.maPlaylists.length > 0 }
                    TerminalText {
                        micro: true
                        text: "YOUR PLAYLISTS (" + root.maPlaylists.length + ") · TAP TO VIEW SONGS"
                        visible: root.maPlaylists.length > 0
                    }
                    Repeater {
                        model: root.maPlaylists
                        delegate: Rectangle {
                            id: plRow
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: plContent.implicitHeight + 10
                            radius: 8
                            color: plTap.pressed ? Theme.panelRaised : "transparent"
                            RowLayout {
                                id: plContent
                                anchors.fill: parent
                                anchors.margins: 5
                                spacing: Theme.small
                                MusicArt {
                                    Layout.preferredWidth: 44
                                    Layout.preferredHeight: 44
                                    core: root.core
                                    artKey: plRow.modelData.artwork_key || ""
                                    decodeWidth: 128
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: plRow.modelData.title
                                        font.family: Theme.display
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: plRow.modelData.owner ? ("Playlist · " + plRow.modelData.owner) : "Playlist"
                                        color: Theme.muted
                                        micro: true
                                        elide: Text.ElideRight
                                    }
                                }
                                TerminalButton {
                                    text: "Shuffle"
                                    onClicked: root.core.playMusic(
                                        plRow.modelData.uri,
                                        plRow.modelData.title,
                                        plRow.modelData.owner || "",
                                        root.activePlayer.player_id,
                                        true,
                                        0
                                    )
                                }
                                TerminalButton {
                                    text: "Play"
                                    primary: true
                                    onClicked: root.core.playMusic(
                                        plRow.modelData.uri,
                                        plRow.modelData.title,
                                        plRow.modelData.owner || "",
                                        root.activePlayer.player_id,
                                        false,
                                        0
                                    )
                                }
                            }
                            MouseArea {
                                id: plTap
                                anchors.fill: parent
                                anchors.rightMargin: 165
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.openPlaylist(plRow.modelData)
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border; visible: root.maRecommendations.length > 0 }
                    TerminalText {
                        micro: true
                        text: "RECOMMENDED (" + root.maRecommendations.length + ")"
                        visible: root.maRecommendations.length > 0
                    }
                    Repeater {
                        model: root.maRecommendations
                        delegate: RowLayout {
                            id: recRow
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: Theme.small
                            MusicArt {
                                Layout.preferredWidth: 44
                                Layout.preferredHeight: 44
                                core: root.core
                                artKey: recRow.modelData.artwork_key || ""
                                decodeWidth: 128
                            }
                            Item {
                                Layout.fillWidth: true
                                implicitHeight: recInfo.implicitHeight
                                ColumnLayout {
                                    id: recInfo
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    spacing: 1
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: recRow.modelData.title
                                        font.family: Theme.display
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    TerminalText {
                                        Layout.fillWidth: true
                                        text: (recRow.modelData.artist || recRow.modelData.section || "YouTube Music") + "  ·  " + (recRow.modelData.media_type || "playlist").toUpperCase()
                                        color: Theme.muted
                                        micro: true
                                        elide: Text.ElideRight
                                    }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: recRow.modelData.media_type === "playlist" || recRow.modelData.media_type === "album"
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: root.openPlaylist(recRow.modelData)
                                }
                            }
                            TerminalButton {
                                text: "Shuffle"
                                visible: recRow.modelData.media_type === "playlist" || recRow.modelData.media_type === "album"
                                onClicked: root.core.playMusic(
                                    recRow.modelData.uri,
                                    recRow.modelData.title,
                                    recRow.modelData.artist || "",
                                    root.activePlayer.player_id,
                                    true,
                                    0
                                )
                            }
                            TerminalButton {
                                text: "Play"
                                primary: true
                                onClicked: root.core.playMusic(
                                    recRow.modelData.uri,
                                    recRow.modelData.title,
                                    recRow.modelData.artist || "",
                                    root.activePlayer.player_id,
                                    false,
                                    0
                                )
                            }
                        }
                    }
                }
            }
        }

        // TAB 1: LOVELINE
        Panel {
            Layout.fillWidth: true
            visible: section.currentIndex === 1
            ColumnLayout {
                anchors.fill: parent
                spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.small
                    StatusTag {
                        text: root.lovelineMeta?.connected
                              ? ("LOVELINE · LIVE" + (root.lovelineMeta?.bitrate ? " · " + root.lovelineMeta.bitrate + " KBPS" : ""))
                              : ("LOVELINE · " + String(root.lovelineMeta?.status || "CONNECTING").toUpperCase())
                        indicator: root.lovelineMeta?.connected ? Theme.success : Theme.warning
                    }
                    Item { Layout.fillWidth: true }
                    TerminalText {
                        micro: true
                        color: Theme.muted
                        text: root.lovelineMeta?.buffered_seconds > 0
                              ? (root.formatDuration(root.lovelineMeta.buffered_seconds) + " rewind buffer")
                              : "Building rewind buffer…"
                    }
                    TerminalButton {
                        text: root.lovelineOffsetSec > 1 ? "Jump to Live" : "Play Live"
                        primary: true
                        enabled: root.core.connected
                        onClicked: root.seekLoveline(0)
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.medium
                    MusicArt {
                        Layout.preferredWidth: 96
                        Layout.preferredHeight: 96
                        core: root.core
                        artKey: root.lovelineMeta?.artwork_key || ""
                        decodeWidth: 256
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        TerminalText {
                            Layout.fillWidth: true
                            text: root.lovelineMeta?.stream_title || "Loveline Stream"
                            font.family: Theme.display
                            font.pixelSize: 26
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.medium
                            TerminalText {
                                visible: text !== ""
                                text: root.lovelineMeta?.originally_aired
                                      ? ("Originally aired: " + root.lovelineMeta.originally_aired)
                                      : (root.lovelineMeta?.episode_date
                                         ? ("Episode date: " + root.lovelineMeta.episode_date)
                                         : (root.lovelineMeta?.connected ? "Air date: Not provided by stream" : "Air date: checking stream metadata…"))
                                color: Theme.cyan
                                font.pixelSize: 18
                            }
                            TerminalText {
                                visible: !!(root.lovelineMeta?.icy_genre)
                                text: "Genre: " + (root.lovelineMeta?.icy_genre || "")
                                color: Theme.muted
                                micro: true
                            }
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            visible: !!(root.lovelineMeta?.icy_description)
                            text: root.lovelineMeta?.icy_description || ""
                            color: Theme.muted
                            wrapMode: Text.Wrap
                        }
                    }
                }

                TerminalText {
                    Layout.fillWidth: true
                    visible: root.lovelineFeedback !== ""
                    text: root.lovelineFeedback
                    color: Theme.warning
                    micro: true
                    wrapMode: Text.Wrap
                }

                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        TerminalText {
                            micro: true
                            text: root.lovelineOffsetSec > 1
                                  ? ("REWIND POSITION: -" + root.formatDuration(root.lovelineOffsetSec) + " BEHIND LIVE")
                                  : "REWIND POSITION: LIVE EDGE"
                            color: root.lovelineOffsetSec > 1 ? Theme.cyan : Theme.muted
                        }
                        Item { Layout.fillWidth: true }
                        TerminalText {
                            micro: true
                            color: Theme.muted
                            text: "Max rewind: " + (root.formatDuration(root.lovelineMeta?.buffered_seconds || 0) || "0:00")
                        }
                    }
                    TerminalSlider {
                        id: rewindSlider
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, Number(root.lovelineMeta?.buffered_seconds || 0))
                        value: Math.min(to, Math.max(0, to - root.lovelineOffsetSec))
                        enabled: root.core.connected && Number(root.lovelineMeta?.buffered_seconds || 0) >= 2
                        onMoved: root.seekLoveline(to - value)
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalButton { text: "-5m"; enabled: root.core.connected && (root.lovelineMeta?.buffered_seconds || 0) >= 10; onClicked: root.seekLoveline(root.lovelineOffsetSec + 300) }
                        TerminalButton { text: "-1m"; enabled: root.core.connected && (root.lovelineMeta?.buffered_seconds || 0) >= 5; onClicked: root.seekLoveline(root.lovelineOffsetSec + 60) }
                        TerminalButton { text: "-30s"; enabled: root.core.connected && (root.lovelineMeta?.buffered_seconds || 0) >= 2; onClicked: root.seekLoveline(root.lovelineOffsetSec + 30) }
                        TerminalButton { text: "-15s"; enabled: root.core.connected && (root.lovelineMeta?.buffered_seconds || 0) >= 2; onClicked: root.seekLoveline(root.lovelineOffsetSec + 15) }
                        Item { Layout.fillWidth: true }
                        TerminalButton { text: "+15s"; enabled: root.core.connected && root.lovelineOffsetSec > 0; onClicked: root.seekLoveline(root.lovelineOffsetSec - 15) }
                        TerminalButton { text: "+30s"; enabled: root.core.connected && root.lovelineOffsetSec > 0; onClicked: root.seekLoveline(root.lovelineOffsetSec - 30) }
                        TerminalButton { text: "Live"; primary: root.lovelineOffsetSec > 1; enabled: root.core.connected; onClicked: root.seekLoveline(0) }
                    }
                }
            }
        }

        // TAB 2/3/4: SPACE RADIO / FAVORITES / QUEUE
        Panel {
            Layout.fillWidth:true;visible:section.currentIndex>=2
            ColumnLayout {
                anchors.fill:parent;spacing:10
                RowLayout {
                    Layout.fillWidth:true
                    TerminalText { Layout.fillWidth:true;text:section.currentIndex===3?"FAVORITES":section.currentIndex===4?"QUEUE":"QUICK SOURCES";font.pixelSize:20 }
                    IconControl { visible:section.currentIndex===4;glyphName:"stop";Accessible.name:"Clear playback queue";onClicked:root.media.clearQueue() }
                    IconControl { glyphName:"refresh";Accessible.name:"Refresh source catalog";enabled:!root.core.mediaBusy;onClicked:root.core.refreshMedia() }
                }
                SourceStrip { visible:sources.length>0;Layout.fillWidth:true;core:root.core;media:root.media;sources:section.currentIndex===3?root.media.favorites:section.currentIndex===4?root.media.queue:root.radioSources;onPlayRequested:root.expandRequested() }
                TerminalText { visible:section.currentIndex===3?root.media.favorites.length===0:section.currentIndex===4?root.media.queue.length===0:root.radioSources.length===0;Layout.fillWidth:true;text:root.core.mediaBusy?"Loading sources…":"No items";color:Theme.muted }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: (root.media.outputs || []).length > 0
            spacing: 10
            TerminalText { text: "OUTPUT DEVICE"; font.pixelSize: 11; font.letterSpacing: 1.5; color: Theme.muted }
            TerminalSelect { Layout.fillWidth: true; Layout.minimumWidth: 0; model: root.media.outputs; currentIndex: root.media.outputIndex; Accessible.name: "Audio output"; onActivated: root.media.selectOutput(currentIndex) }
        }
    }
    }
}
