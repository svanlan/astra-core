pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

Item {
    id: screen
    signal audioRequested()
    property alias channelsOpen: channels.visibleGuide
    function channelCommand(command) {
        if (command === "over" && playbackOpen) {
            channels.liveKey = ""
            resumePosition = 0
            movie.position = 0
            movie.play()
            return
        }
        if (playbackOpen && (command === "next" || command === "tv" || command.startsWith("tune:")))
            closePlayback()
        channels.visibleGuide = true
        channels.command(command)
    }
    readonly property var core: VoiceController.core
    readonly property var page: trail[trail.length - 1]
    property var trail: [{title: "Library", path: "/v1/media/plex", offset: 0}]
    property var result: ({})
    property bool loading: false
    property var libraries: []
    property int requestedTab: 0
    readonly property bool wrestlingAvailable: libraries.some(item => /wrestling/i.test(item.name))
    readonly property int youtubeTabIndex: wrestlingAvailable ? 4 : 3
    readonly property bool youtubeSelected: requestedTab === youtubeTabIndex
    property var youtubeItems: []
    property string youtubeFeedKind: "trending"
    property bool youtubeLoading: false
    property string youtubeFeedback: ""
    readonly property string query: searchBox.text.trim()
    readonly property bool searching: !!page.search
    property string pendingPath: ""
    property string pageError: ""
    property int offset: 0
    property bool more: false
    property var seen: ({})
    property var detailMetadata: null
    property var detailEntries: []
    property var suggestedEpisode: null
    property string nextEpisodePath: ""
    readonly property bool detailOpen: !!page.item && !page.library
    readonly property var detail: detailMetadata || page.item
    readonly property var seasonChoices: page.item?.type === "season" && trail.length > 2
        ? (trail[trail.length - 2].saved?.entries || []).filter(entry => entry.type === "season") : []
    ListModel { id: titles }

    function formatYtDuration(sec) {
        if (!sec || sec <= 0) return ""
        const h = Math.floor(sec / 3600)
        const m = Math.floor((sec % 3600) / 60)
        const s = Math.floor(sec % 60)
        const tail = (s < 10 ? "0" : "") + s
        return h > 0 ? (h + ":" + (m < 10 ? "0" : "") + m + ":" + tail) : (m + ":" + tail)
    }
    function loadYouTubeFeed(kind) {
        youtubeFeedKind = kind
        youtubeLoading = true
        youtubeFeedback = ""
        if (core.connected) core.fetchYouTubeFeed(kind)
        else { youtubeLoading = false; youtubeFeedback = "ASTRA Core offline." }
    }
    function runYouTubeSearch() {
        const q = ytSearchField.text.trim()
        if (!q) { loadYouTubeFeed(youtubeFeedKind); return }
        youtubeLoading = true
        youtubeFeedback = ""
        if (core.connected) core.searchYouTube(q)
        else { youtubeLoading = false; youtubeFeedback = "ASTRA Core offline." }
    }
    function rootPage() { return {title: "Library", path: "/v1/media/plex"} }
    function resetNavigation() {
        if (playbackOpen) closePlayback()
        selectTab(0)
    }
    function showLibraries() {
        titles.clear()
        for (const library of libraries) titles.append({entry: library})
    }
    function selectTab(index) {
        searchDelay.stop()
        searchBox.text = ""
        requestedTab = index
        tabs.currentIndex = index
        if (index === youtubeTabIndex) {
            pendingPath = ""
            loading = false
            pageError = ""
            if (youtubeItems.length === 0 && !youtubeLoading) loadYouTubeFeed(youtubeFeedKind)
            return
        }
        trail = [rootPage()]
        if (!index && libraries.length && !pageError) {
            pendingPath = ""
            loading = false
            return
        }
        if (!index || !libraries.length) { request(); return }
        openTabLibrary(index)
    }
    function openTabLibrary(index) {
        const ordinary = libraries.filter(item => !/wrestling/i.test(item.name))
        const library = index === 3 ? libraries.find(item => /wrestling/i.test(item.name))
            : ordinary.find(item => item.type === (index === 1 ? "movie" : "show"))
        if (library) open(library, true)
        else {
            requestedTab = 0
            tabs.currentIndex = 0
            showLibraries()
        }
    }
    function focusSearch() { if (detailOpen) selectTab(0); searchBox.forceActiveFocus() }
    function beginSearch() {
        if (!query) { selectTab(0); return }
        trail = [rootPage(), {title: "Search results", search: query}]
        requestedTab = 0
        tabs.currentIndex = 0
        request()
    }

    function episodeLabel(item) {
        return item.episode == null ? item.name : "Episode " + item.episode + ": " + item.name
    }
    function episodeInfo(item) {
        const date = item.aired ? Date.fromLocaleString(Qt.locale("en_US"), item.aired, "yyyy-MM-dd") : null
        const season = item.season == null ? "" : "Season " + item.season
        const aired = date && !isNaN(date.getTime()) ? "Aired " + Qt.formatDate(date, "MMM d, yyyy") : ""
        return [season, aired].filter(Boolean).join(" · ")
    }
    property string playbackId: ""
    property string playbackMessage: ""
    property bool playbackFailed: false
    property var playingEntry: null
    property var playbackContext: ({})
    property var shuffleQueue: []
    property int shuffleIndex: -1
    property string pendingShufflePath: ""
    property int lastPlaybackPosition: 0
    readonly property bool playbackOpen: playerPanel.visible
    readonly property bool playbackFloating: playerPanel.visible && playerPanel.floating

    property int resumePosition: 0
    property bool hasPlayed: false
    property bool pausedForVoice: false
    property bool sentinelSuspended: false
    readonly property bool isPlaying: movie.playbackState === MediaPlayer.PlayingState

    function suspendForSentinel() {
        if (!playbackOpen) return null
        const snap = {
            open: true,
            id: playbackId,
            wasPlaying: movie.playbackState === MediaPlayer.PlayingState,
            position: movie.position > 0 ? movie.position : lastPlaybackPosition,
            floating: playerPanel.floating,
            entry: playingEntry,
            shuffleQueue: shuffleQueue,
            shuffleIndex: shuffleIndex
        }
        if (snap.position > 0) lastPlaybackPosition = snap.position
        sentinelSuspended = true
        if (snap.wasPlaying) movie.pause()
        if (playerPanel.visible) playerPanel.close()
        return snap
    }

    function restoreFromSentinel(snap) {
        if (!snap || !snap.open) return
        sentinelSuspended = false
        if (!playingEntry || playbackId !== snap.id) {
            if (snap.entry?.source === "youtube")
                playYouTubeVideo(snap.entry, snap.floating)
            else if (snap.entry) {
                shuffleQueue = snap.shuffleQueue || []
                shuffleIndex = typeof snap.shuffleIndex === "number" ? snap.shuffleIndex : -1
                startPlayback(snap.entry, snap.position || 0, snap.floating, shuffleQueue.length > 0)
            }
            return
        }
        playerPanel.floating = !!snap.floating
        if (!playerPanel.visible) playerPanel.open()
        if (!snap.wasPlaying) return
        if (movie.source.toString() !== "" && !playbackFailed) {
            if (snap.position > 0 && movie.seekable && Math.abs(movie.position - snap.position) > 1500)
                movie.position = snap.position
            movie.play()
        } else if (playingEntry?.source === "youtube") {
            playYouTubeVideo(playingEntry, snap.floating)
        } else if (playingEntry) {
            startPlayback(playingEntry, snap.position || lastPlaybackPosition, snap.floating, shuffleQueue.length > 0)
        }
    }

    function setVoiceActive(active) {
        if (active && playbackOpen && movie.playing) {
            pausedForVoice = true
            movie.pause()
        } else if (!active && pausedForVoice) {
            pausedForVoice = false
            if (playbackOpen && !playbackFailed) movie.play()
        }
    }

    property string discoveryAction: ""
    function finishDiscoveryAction(outcome) {
        if (!discoveryAction) return
        const id = discoveryAction
        discoveryAction = ""
        VoiceController.completeCinemaAction(id, outcome)
    }
    function playRecommendation(item, id) {
        finishDiscoveryAction("failed")
        discoveryAction = id
        if (playbackOpen && playingEntry?.id === item.id && movie.playing && item.position !== 0) {
            finishDiscoveryAction("playing")
            return
        }
        const position = item.duration > 0 && item.position < item.duration ? item.position : 0
        startPlayback(item, position)
    }
    onPlaybackFailedChanged: if (playbackFailed) finishDiscoveryAction("failed")

    function resumeItem(item) {
        startPlayback(item, item.position)
    }
    function applyResume() {
        if (resumePosition > 0 && movie.seekable && movie.duration > 0 && movie.position > 0
                && movie.playbackState === MediaPlayer.PlayingState) {
            const target = Math.min(channels.liveKey ? channels.livePosition() : resumePosition, movie.duration - 1)
            resumePosition = 0
            movie.position = target
        }
    }
    function sendProgress(state, position) {
        if (!playingEntry?.broadcast && hasPlayed && !resumePosition && movie.duration > 0 && playingEntry?.source !== "youtube")
            core.reportCinemaProgress(movie.source, position ?? movie.position, movie.duration, state)
    }
    Timer {
        interval: 15000
        repeat: true
        running: movie.playbackState === MediaPlayer.PlayingState
        onTriggered: screen.sendProgress("playing")
    }
    Connections {
        target: VoiceController.media
        ignoreUnknownSignals: true
        function onPlayingChanged() {
            if (VoiceController.media.playing && movie.playbackState === MediaPlayer.PlayingState)
                movie.pause()
        }
    }
    function playTitle(position) { startPlayback(page.item, position) }
    function playYouTubeVideo(item, keepFloating) {
        channels.liveKey = ""
        channels.visibleGuide = false
        if (!item?.id) return
        if (VoiceController.media && VoiceController.media.stop) VoiceController.media.stop()
        pausedForVoice = false
        if (hasPlayed) sendProgress("stopped")
        hasPlayed = false
        movie.stop()
        movie.source = ""
        resumePosition = 0
        lastPlaybackPosition = 0
        playbackId = item.id
        playingEntry = { id: item.id, name: item.title || "YouTube Video", source: "youtube", channel: item.channel || "" }
        playbackContext = ({})
        playbackFailed = false
        playbackMessage = "Preparing YouTube stream…"
        playerPanel.floating = !!keepFloating
        playerPanel.resetControls()
        if (!playerPanel.visible) playerPanel.open()
        core.playYouTube(item.id, item.title || "", item.channel || "")
    }
    function shuffleShow(show) {
        if (!show?.id || !core.connected) return
        pendingShufflePath = "/v1/media/plex/episodes/" + show.id
        core.fetchCinema(pendingShufflePath)
    }
    function startPlayback(item, position, keepFloating, keepShuffle) {
        if (!item?.id) return
        if (VoiceController.media && VoiceController.media.stop) VoiceController.media.stop()
        if (!item.broadcast) { channels.liveKey = ""; channels.visibleGuide = false }
        sentinelSuspended = false
        if (!keepShuffle) { shuffleQueue = []; shuffleIndex = -1 }
        pausedForVoice = false
        if (hasPlayed) sendProgress("stopped")
        hasPlayed = false
        movie.stop()
        movie.source = ""
        resumePosition = position || 0
        lastPlaybackPosition = resumePosition
        playbackId = item.id
        playingEntry = item
        playbackContext = ({})
        playbackFailed = false
        playbackMessage = "Preparing Plex playback…"
        playerPanel.floating = !!keepFloating
        playerPanel.resetControls()
        if (!playerPanel.visible) playerPanel.open()
        core.prepareCinemaPlayback(playbackId)
        core.fetchCinema("/v1/media/plex/playback-context/" + playbackId)
    }
    function closePlayback() { finishDiscoveryAction("failed"); playerPanel.close() }

    function fetchSearch() {
        pendingPath = "search:" + page.search + ":" + offset
        pageError = ""
        loading = true
        if (core.connected) core.searchCinema(page.search, offset, pendingPath)
        else { pageError = "ASTRA Core offline"; loading = false }
    }
    function retryPage() {
        if (searching) fetchSearch()
        else fetch(pendingPath || page.path)
    }
    function fetch(path) {
        pendingPath = path
        pageError = ""
        loading = true
        if (core.connected) core.fetchCinema(path)
        else { pageError = "ASTRA Core offline"; loading = false }
    }
    function findNextEpisode() {
        if (page.item?.type !== "show" || !detailMetadata || detailMetadata.next_episode ||
                suggestedEpisode || nextEpisodePath || !core.connected) return
        const season = detailEntries.find(item => item.type === "season" && item.episode_count > (item.watched_count || 0))
        if (!season) return
        nextEpisodePath = "/v1/media/plex/browse/children/" + season.id + "/0"
        core.fetchCinema(nextEpisodePath)
    }
    function request() {
        pendingPath = ""
        pageError = ""
        loading = false
        more = false
        offset = 0
        seen = ({})
        result = ({})
        detailMetadata = null
        detailEntries = []
        suggestedEpisode = null
        nextEpisodePath = ""
        titles.clear()
        if (searching) fetchSearch()
        else if (page.path) fetch(page.path)
        grid.positionViewAtBeginning()
        details.positionViewAtBeginning()
        if (detailOpen && core.connected) core.fetchCinema("/v1/media/plex/details/" + page.item.id)
    }
    function savePage() {
        if (trail.length === 1) return
        const entries = []
        for (let index = 0; index < titles.count; ++index) entries.push(titles.get(index).entry)
        page.saved = {entries: entries, detail: detailMetadata, next: suggestedEpisode, offset: offset, more: more, seen: seen,
                      scroll: detailOpen ? details.contentY : grid.contentY}
    }
    function open(item, library, replacePage) {
        if (!replacePage) savePage()
        const children = library || item.type === "show" || item.type === "season"
        const prefix = children ? "/v1/media/plex/browse/" + (library ? "library/" : "children/") + item.id + "/" : ""
        const parents = replacePage ? trail.slice(0, -1) : trail
        trail = parents.concat([{title: item.name, prefix: prefix, path: prefix ? prefix + "0" : "",
                               item: item, library: library}])
        request()
    }
    function back() {
        if (trail.length < 2) return
        trail = trail.slice(0, -1)
        nextEpisodePath = ""
        suggestedEpisode = null
        if (trail.length === 1) {
            requestedTab = 0
            tabs.currentIndex = 0
            searchBox.text = ""
        }
        if (page.saved) {
            const saved = page.saved
            loading = false
            pendingPath = ""
            pageError = ""
            offset = saved.offset
            more = saved.more
            seen = saved.seen
            detailMetadata = saved.detail
            suggestedEpisode = saved.next
            detailEntries = saved.entries
            titles.clear()
            for (const entry of saved.entries) titles.append({entry: entry})
            Qt.callLater(() => {
                if (screen.page.saved === saved)
                    (screen.detailOpen ? details : grid).contentY = saved.scroll
            })
        } else if (trail.length > 1 || !libraries.length) request()
        else {
            loading = false
            pendingPath = ""
            pageError = ""
        }
    }
    function loadMore() {
        if (!more || loading || pageError || !(detailOpen ? details.atYEnd : grid.atYEnd)) return
        if (searching) fetchSearch()
        else if (page.prefix) fetch(page.prefix + offset)
    }
    Component.onCompleted: request()
    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onCinemaPlaybackReady(identifier, url) {
            if (identifier !== screen.playbackId || !screen.playbackOpen) return
            if (url.toString() === "") {
                screen.playbackFailed = true
                screen.playbackMessage = "Plex could not prepare this title. Check the connection and retry."
                return
            }
            movie.source = url
            movie.play()
        }
        function onYoutubeFeedReady(data) {
            screen.youtubeLoading = false
            screen.youtubeItems = data?.items || []
            screen.youtubeFeedback = data?.message || ""
        }
        function onYoutubeSearchReady(data) {
            screen.youtubeLoading = false
            screen.youtubeItems = data?.items || []
            screen.youtubeFeedback = data?.message || (screen.youtubeItems.length === 0 ? "No matching YouTube videos." : "")
        }
        function onYoutubePlayReady(data) {
            if (!screen.playbackOpen || screen.playingEntry?.source !== "youtube") return
            if (data?.video_id && data.video_id !== screen.playbackId) return
            if (!data?.ok || !data?.stream_url) {
                screen.playbackFailed = true
                screen.playbackMessage = data?.message || "Could not prepare YouTube stream."
                return
            }
            movie.source = data.stream_url
            movie.play()
        }
        function onCinemaPageReady(path, data) {
            if (path === screen.pendingShufflePath) {
                screen.pendingShufflePath = ""
                if (data.status === "connected" && (data.items || []).length > 0) {
                    const list = data.items.slice()
                    for (let i = list.length - 1; i > 0; --i) {
                        const j = Math.floor(Math.random() * (i + 1))
                        const tmp = list[i]; list[i] = list[j]; list[j] = tmp
                    }
                    screen.shuffleQueue = list
                    screen.shuffleIndex = 0
                    screen.startPlayback(list[0], 0, false, true)
                }
                return
            }
            if (path.startsWith("/v1/media/plex/playback-context/")) {
                if (screen.playbackOpen && path.endsWith("/" + screen.playbackId) && data.status === "connected")
                    screen.playbackContext = data
                return
            }
            if (path === screen.nextEpisodePath) {
                if (data.status !== "connected") return
                screen.suggestedEpisode = (data.items || []).find(item => item.type === "episode" &&
                    (!item.watched || (item.position > 0 && item.position < item.duration))) || null
                if (!screen.suggestedEpisode && data.more && data.next_offset > 0 && data.next_offset < 60) {
                    screen.nextEpisodePath = path.slice(0, path.lastIndexOf("/") + 1) + data.next_offset
                    screen.core.fetchCinema(screen.nextEpisodePath)
                }
                return
            }
            if (path.startsWith("/v1/media/plex/details/")) {
                if (screen.detailOpen && path.endsWith("/" + screen.page.item.id) && data.status === "connected") {
                    screen.detailMetadata = data.item
                    screen.findNextEpisode()
                }
                return
            }
            if (!screen.loading || path !== screen.pendingPath) return
            if (data.status !== "connected") {
                screen.pageError = data.message || "Plex library unavailable."
            } else if (screen.trail.length === 1) {
                screen.result = data
                screen.libraries = data.libraries || []
                if (screen.requestedTab) {
                    screen.loading = false
                    screen.openTabLibrary(screen.requestedTab)
                    return
                }
                screen.showLibraries()
            } else {
                const added = []
                for (const item of data.items || []) {
                    if (screen.seen[item.id]) continue
                    screen.seen[item.id] = true
                    titles.append({entry: item})
                    added.push(item)
                }
                if (screen.detailOpen) {
                    screen.detailEntries = screen.detailEntries.concat(added)
                    screen.findNextEpisode()
                }
                screen.more = !!data.more
                screen.offset = typeof data.next_offset === "number" ? data.next_offset : screen.offset + 12
            }
            screen.loading = false
            Qt.callLater(screen.loadMore)
        }
        function onConnectionChanged() {
            if ((screen.page.path || screen.searching) && screen.core.connected && !screen.loading && screen.pageError)
                screen.retryPage()
        }
    }
    Timer { id: searchDelay; interval: 300; onTriggered: screen.beginSearch() }
    Shortcut {
        sequence: "Alt+Left"
        enabled: screen.trail.length > 1
        onActivated: screen.back()
    }

    ChannelsGuide {
        id: channels
        suspended: screen.sentinelSuspended || !screen.playbackOpen || screen.core.kidsMode
        Connections {
            target: screen.core
            function onJuniorChanged() {
                if (screen.core.kidsMode) {
                    if (screen.playingEntry?.broadcast) screen.closePlayback()
                    channels.liveKey = ""
                    channels.visibleGuide = false
                    channels.rows = []
                    channels.titles = ({})
                    channels.pending = ""
                }
            }
        }
        anchors.fill: parent
        visible: visibleGuide
        onPlay: (item, position) => screen.startPlayback(item, position)
        onStopLive: screen.closePlayback()
    }
    ColumnLayout {
        visible: !channels.visibleGuide
        anchors.fill: parent
        anchors.margins: 6
        spacing: 6
        GridLayout {
            id: browserToolbar
            objectName: "cinemaToolbar"
            Layout.fillWidth: true
            columns: width >= (screen.wrestlingAvailable ? 750 : 650) * Theme.textScale ? 2 : 1
            columnSpacing: 8
            rowSpacing: 5
            Layout.preferredHeight: columns === 2 ? Theme.touch : Theme.touch * 2 + rowSpacing
            Layout.maximumHeight: Layout.preferredHeight
            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 4
                TerminalButton {
                    visible: screen.trail.length > 1
                    text: "Back"
                    Accessible.name: "Back in Cinema"
                    onClicked: screen.back()
                }
                SectionTabs {
                    id: tabs
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: contentWidth
                    model: screen.wrestlingAvailable ? ["Library", "Movies", "TV Shows", "Wrestling", "YouTube"]
                                                     : ["Library", "Movies", "TV Shows", "YouTube"]
                    onSelected: index => screen.selectTab(index)
                }
                IconControl {
                    visible: !screen.youtubeSelected && !!screen.page.path && screen.trail.length > 1
                    glyphName: "refresh"
                    Accessible.name: "Refresh Cinema"
                    enabled: !screen.loading && screen.core.connected
                    onClicked: screen.request()
                }
                IconControl {
                    glyphName: "audio"
                    Accessible.name: "Open Audio"
                    onClicked: screen.audioRequested()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: browserToolbar.columns === 2 ? 190 : 0
                spacing: 4
                visible: !screen.youtubeSelected
                TerminalField {
                    id: searchBox
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    topPadding: 6
                    bottomPadding: 6
                    placeholderText: "Search Plex"
                    Accessible.name: "Search Plex titles"
                    maximumLength: 100
                    onTextEdited: searchDelay.restart()
                    onAccepted: { searchDelay.stop(); screen.beginSearch(); grid.forceActiveFocus() }
                }
                TerminalButton {
                    visible: searchBox.text.length > 0
                    text: "Clear"
                    Accessible.name: "Clear search"
                    onClicked: screen.selectTab(0)
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: !screen.youtubeSelected && (screen.loading || !!screen.pageError)
            TerminalText {
                Layout.fillWidth: true
                text: screen.loading ? "Loading Plex…" : screen.pageError
                color: Theme.muted
                wrapMode: Text.Wrap
            }
            TerminalButton {
                visible: !screen.loading && !!screen.pageError
                enabled: screen.core.connected
                text: "Retry"
                onClicked: screen.retryPage()
            }
        }
        Panel {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.youtubeSelected
            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.small
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.small
                    TerminalField {
                        id: ytSearchField
                        Layout.fillWidth: true
                        placeholderText: "Search YouTube…"
                        Accessible.name: "Search YouTube"
                        onAccepted: screen.runYouTubeSearch()
                    }
                    TerminalButton {
                        text: screen.youtubeLoading ? "Loading…" : "Search"
                        primary: true
                        enabled: screen.core.connected && !screen.youtubeLoading
                        onClicked: screen.runYouTubeSearch()
                    }
                    IconControl {
                        glyphName: "refresh"
                        Accessible.name: "Refresh YouTube"
                        enabled: screen.core.connected && !screen.youtubeLoading
                        onClicked: ytSearchField.text.trim() ? screen.runYouTubeSearch() : screen.loadYouTubeFeed(screen.youtubeFeedKind)
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.small
                    Repeater {
                        model: [
                            { id: "trending", label: "Trending" },
                            { id: "subscriptions", label: "Subscriptions" },
                            { id: "watch_later", label: "Watch Later" },
                            { id: "liked", label: "Liked" }
                        ]
                        delegate: TerminalButton {
                            required property var modelData
                            text: modelData.label
                            selected: !ytSearchField.text.trim() && screen.youtubeFeedKind === modelData.id
                            enabled: screen.core.connected && !screen.youtubeLoading
                            onClicked: {
                                ytSearchField.text = ""
                                screen.loadYouTubeFeed(modelData.id)
                            }
                        }
                    }
                    Item { Layout.fillWidth: true }
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: screen.youtubeFeedback !== ""
                    text: screen.youtubeFeedback
                    color: Theme.warning
                    micro: true
                    wrapMode: Text.Wrap
                }
                GridView {
                    id: ytGrid
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    cellWidth: width / (width >= 1060 ? 4 : width >= 720 ? 3 : width >= 440 ? 2 : 1)
                    cellHeight: (cellWidth - 16) * 9 / 16 + Math.max(62, Theme.body * 2.8)
                    reuseItems: true
                    ScrollBar.vertical: ScrollBar {}
                    model: screen.youtubeItems
                    header: TerminalText {
                        visible: !screen.youtubeLoading && screen.youtubeItems.length === 0 && screen.youtubeFeedback === ""
                        text: "No YouTube videos loaded."
                        color: Theme.muted
                    }
                    delegate: TerminalButton {
                        id: ytTile
                        required property var modelData
                        width: ytGrid.cellWidth - 8
                        height: ytGrid.cellHeight - 10
                        subtle: true
                        padding: 6
                        Accessible.name: (modelData.title || "YouTube Video") + (modelData.channel ? ", " + modelData.channel : "")
                        onClicked: screen.playYouTubeVideo(modelData)
                        contentItem: ColumnLayout {
                            spacing: 5
                            Item {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                YouTubeArtwork {
                                    anchors.fill: parent
                                    artKey: ytTile.modelData.artwork_key || ""
                                }
                                Rectangle {
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom
                                    anchors.margins: 6
                                    visible: (ytTile.modelData.duration || 0) > 0
                                    implicitWidth: durLbl.implicitWidth + 10
                                    implicitHeight: durLbl.implicitHeight + 4
                                    radius: 4
                                    color: "#CC030708"
                                    TerminalText {
                                        id: durLbl
                                        anchors.centerIn: parent
                                        text: screen.formatYtDuration(ytTile.modelData.duration)
                                        font.pixelSize: 12
                                    }
                                }
                            }
                            TerminalText {
                                Layout.fillWidth: true
                                text: ytTile.modelData.title || "YouTube Video"
                                font.family: Theme.display
                                font.weight: Font.Medium
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                            }
                            TerminalText {
                                Layout.fillWidth: true
                                text: ytTile.modelData.channel || ""
                                visible: text !== ""
                                color: Theme.muted
                                micro: true
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }
        CinemaLanding {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !screen.youtubeSelected && screen.trail.length === 1
            core: screen.core
            libraries: screen.libraries
            onDetailsRequested: item => screen.open(item, false)
            onPlayRequested: item => screen.resumeItem(item)
        }
        CinemaDetail {
            id: details
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !screen.youtubeSelected && screen.detailOpen
            core: screen.core
            entry: screen.detail
            entries: screen.detailEntries
            seasons: screen.seasonChoices
            suggestedEpisode: screen.suggestedEpisode
            onOpenRequested: item => screen.open(item, false)
            onSeasonRequested: item => screen.open(item, false, true)
            onPlayRequested: (item, fromBeginning) => {
                screen.startPlayback(item, fromBeginning || !item.duration || item.position >= item.duration ? 0 : item.position)
            }
            onShuffleRequested: show => screen.shuffleShow(show)
            onAtYEndChanged: if (visible) screen.loadMore()
        }
        GridView {
            id: grid
            visible: !screen.youtubeSelected && screen.trail.length > 1 && !screen.detailOpen
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            cellWidth: width / (width >= 1060 ? 6 : width >= 800 ? 5 : width >= 600 ? 4 : width >= 400 ? 3 : 2)
            cellHeight: (cellWidth - 20) * 1.5 + Math.max(48, Theme.body * 2.4)
            reuseItems: true
            ScrollBar.vertical: ScrollBar {}
            onAtYEndChanged: screen.loadMore()
            onMovementEnded: screen.loadMore()
            model: titles
            header: TerminalText {
                visible: (!!screen.page.path || screen.searching) && !screen.loading && !screen.pageError && !screen.more && grid.count === 0
                text: screen.searching ? "No matching titles" : "No titles available"
                color: Theme.muted
            }
            delegate: TerminalButton {
                id: tile
                required property var entry
                width: grid.cellWidth - 8
                height: grid.cellHeight - 10
                subtle: true
                padding: 5
                leftPadding: 6
                rightPadding: 6
                text: screen.episodeLabel(entry)
                Accessible.name: text + (episodeMeta.text ? ", " + episodeMeta.text : "")
                onClicked: screen.open(entry, screen.trail.length === 1)
                contentItem: ColumnLayout {
                    spacing: 4
                    CinemaArtwork {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        path: tile.entry.artwork_url || tile.entry.sample?.[0]?.artwork_url || ""
                    }
                    TerminalText { Layout.fillWidth: true; text: tile.text; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                    TerminalText {
                        id: episodeMeta
                        Layout.fillWidth: true
                        visible: !!text
                        text: tile.entry.type === "episode" ? screen.episodeInfo(tile.entry) : ""
                        micro: true
                        color: Theme.muted
                        elide: Text.ElideRight
                    }
                }
            }
        }
    }

    MediaPlayer {
        id: movie
        videoOutput: playerPanel.output
        audioOutput: AudioOutput {}
        onErrorOccurred: {
            if (!screen.playbackOpen || !source.toString()) return
            screen.playbackFailed = true
            screen.playbackMessage = error === MediaPlayer.FormatError
                ? "This file could not play directly. Plex transcoding may be required."
                : "Playback interrupted. Check the connection and retry."
        }
        onPlaybackStateChanged: {
            if (playbackState === MediaPlayer.PlayingState) {
                screen.hasPlayed = true
                screen.finishDiscoveryAction("playing")
                screen.applyResume()
                screen.playbackMessage = ""
            } else if (playbackState === MediaPlayer.PausedState) screen.sendProgress("paused")
        }
        onPositionChanged: {
            if (!screen.resumePosition && position > 0) screen.lastPlaybackPosition = position
            screen.applyResume()
        }
        onSeekableChanged: screen.applyResume()
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.EndOfMedia) {
                screen.sendProgress("stopped", duration)
                screen.hasPlayed = false
                screen.playbackMessage = screen.playbackContext.next ? "" : "Playback complete."
            }
        }
    }
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (Qt.application.state !== Qt.ApplicationActive && screen.playbackOpen && movie.playing)
                movie.pause()
        }
    }
    CinemaPlayback {
        id: playerPanel
        player: movie
        entry: screen.playbackContext.item || screen.playingEntry
        live: !!channels.liveKey
        onSurf: delta => channels.surf(delta)
        onRestart: screen.channelCommand("over")
        nextEpisode: screen.playingEntry?.broadcast ? null : screen.shuffleQueue.length > 0
            ? screen.shuffleQueue[(screen.shuffleIndex + 1) % screen.shuffleQueue.length]
            : (screen.playbackContext.next || null)
        previousEpisode: screen.playingEntry?.broadcast ? null : screen.shuffleQueue.length > 1 && screen.shuffleIndex > 0
            ? screen.shuffleQueue[screen.shuffleIndex - 1]
            : (screen.playbackContext.previous || null)
        chapters: screen.playbackContext.chapters || []
        message: screen.playbackMessage
        failed: screen.playbackFailed
        canRetry: screen.core.connected
        onEpisodeRequested: item => {
            if (screen.shuffleQueue.length > 0) {
                const idx = screen.shuffleQueue.findIndex(ep => ep.id === item.id)
                if (idx >= 0) screen.shuffleIndex = idx
                screen.startPlayback(item, 0, floating, true)
            } else {
                screen.startPlayback(item, 0, floating)
            }
        }
        onRetryRequested: screen.playingEntry?.source === "youtube"
            ? screen.playYouTubeVideo(screen.playingEntry, floating)
            : screen.startPlayback(screen.playingEntry, screen.lastPlaybackPosition, floating, screen.shuffleQueue.length > 0)
        onClosed: {
            if (screen.sentinelSuspended) return
            screen.finishDiscoveryAction("failed")
            screen.sendProgress("stopped")
            screen.hasPlayed = false
            channels.liveKey = ""
            screen.playbackId = ""
            screen.pausedForVoice = false
            screen.playingEntry = null
            screen.shuffleQueue = []
            screen.shuffleIndex = -1
            movie.stop()
            movie.source = ""
        }
    }

    component CinemaArtwork: Item {
        id: art
        property string path: ""
        property string thumbnail: ""
        onPathChanged: {
            thumbnail = ""
            if (path) screen.core.fetchCinemaArtwork(path)
        }
        Connections {
            target: screen.core
            ignoreUnknownSignals: true
            function onCinemaArtworkReady(path, url) {
                if (path === art.path) art.thumbnail = url
            }
        }
        Glyph { anchors.centerIn: parent; width: 34; height: 34; name: "media"; ink: Theme.muted; visible: poster.status !== Image.Ready }
        Image { id: poster; anchors.fill: parent; source: art.thumbnail; fillMode: Image.PreserveAspectFit; asynchronous: true; cache: true }
    }

    component YouTubeArtwork: Rectangle {
        id: ytArt
        property string artKey: ""
        property string localUrl: ""
        color: "#03090E"
        radius: 6
        clip: true
        onArtKeyChanged: localUrl = artKey ? screen.core.youtubeArtwork(artKey) : ""
        Component.onCompleted: localUrl = artKey ? screen.core.youtubeArtwork(artKey) : ""
        Connections {
            target: screen.core
            ignoreUnknownSignals: true
            function onYoutubeArtworkReady(key, url) {
                if (key === ytArt.artKey && url) ytArt.localUrl = url
            }
        }
        Glyph { anchors.centerIn: parent; width: 30; height: 30; name: "media"; ink: Theme.muted; visible: ytImg.status !== Image.Ready }
        Image { id: ytImg; anchors.fill: parent; source: ytArt.localUrl; fillMode: Image.PreserveAspectCrop; asynchronous: true; cache: true; visible: status === Image.Ready }
    }
}
