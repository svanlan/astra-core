pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Flickable {
    id: landing
    required property var core
    required property var libraries
    signal detailsRequested(var item)
    signal playRequested(var item)
    readonly property var resume: core.continueWatching?.items || (core.continueWatching?.item ? [core.continueWatching.item] : [])
    property var movies: []
    property var shows: []
    property var recentMovies: []
    property var recentShows: []
    readonly property var recent: recentMovies.concat(recentShows).sort((left, right) => right.added_at - left.added_at).slice(0, 12)
    property var highlighted: null
    readonly property var featured: highlighted || resume[0] || recent[0] || movies[0] || shows[0]
    readonly property var movieLibrary: libraries.find(row => row.type === "movie" && !/wrestling/i.test(row.name))
    readonly property var showLibrary: libraries.find(row => row.type === "show" && !/wrestling/i.test(row.name))
    readonly property string moviePath: browsePath(movieLibrary, "picks")
    readonly property string showPath: browsePath(showLibrary, "picks")
    readonly property string recentMoviePath: browsePath(movieLibrary, "recent")
    readonly property string recentShowPath: browsePath(showLibrary, "recent")
    property string loadedPaths: ""
    property bool ready: false

    function browsePath(library, kind) { return library ? "/v1/media/plex/browse/" + kind + "/" + library.id + "/0" : "" }
    function refresh() {
        if (!ready || !visible || !core.connected) return
        core.refreshContinueWatching()
        const paths = [moviePath, showPath, recentMoviePath, recentShowPath].filter(Boolean)
        const key = paths.join(" ")
        if (!key || key === loadedPaths) return
        loadedPaths = key
        for (const path of paths) core.fetchCinema(path)
    }
    function focusTitle(item) {
        highlighted = item
    }
    function playOrOpen(item) {
        if (item.type === "movie" || item.type === "episode") playRequested(item)
        else detailsRequested(item)
    }

    Component.onCompleted: { ready = true; refresh() }
    onVisibleChanged: { if (!visible) highlighted = null; else refresh() }
    onLibrariesChanged: Qt.callLater(refresh)
    Connections {
        target: landing.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { if (!landing.core.connected) landing.loadedPaths = ""; else landing.refresh() }
        function onCinemaPageReady(path, data) {
            if (data.status !== "connected") return
            const items = (data.items || []).slice(0, 12)
            if (path === landing.moviePath && JSON.stringify(landing.movies) !== JSON.stringify(items)) landing.movies = items
            else if (path === landing.showPath && JSON.stringify(landing.shows) !== JSON.stringify(items)) landing.shows = items
            else if (path === landing.recentMoviePath && JSON.stringify(landing.recentMovies) !== JSON.stringify(items)) landing.recentMovies = items
            else if (path === landing.recentShowPath && JSON.stringify(landing.recentShows) !== JSON.stringify(items)) landing.recentShows = items
        }
    }

    contentWidth: width
    contentHeight: sections.implicitHeight
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar {}

    ColumnLayout {
        id: sections
        x: 24
        y: 14
        width: Math.max(0, landing.width - 48)
        spacing: 20
        Rectangle {
            id: hero
            Layout.fillWidth: true
            visible: !!landing.featured
            Layout.preferredHeight: Math.max(heroText.implicitHeight + 32, Math.min(360, width * 0.30))
            radius: 18
            color: "#060B12"
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)
            clip: true

            LandingArtwork {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: parent.width * 0.76
                path: landing.featured?.backdrop_url || landing.featured?.artwork_url || ""
                fallback: landing.featured?.artwork_url || ""
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#050911" }
                    GradientStop { position: 0.38; color: "#F2060B12" }
                    GradientStop { position: 0.72; color: "#580B131E" }
                    GradientStop { position: 1; color: "#080B131E" }
                }
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0.62; color: "transparent" }
                    GradientStop { position: 1; color: "#E605080F" }
                }
            }
            ColumnLayout {
                id: heroText
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: Math.max(16, Math.min(28, hero.width * 0.028))
                width: Math.min(hero.width - 46, Math.max(hero.width * 0.62, 320))
                spacing: 8
                TerminalText {
                    visible: !!landing.featured?.position
                    text: "CONTINUE WATCHING"
                    color: Theme.cyan
                    font.pixelSize: 13
                    font.letterSpacing: 2.0
                }
                TerminalText {
                    Layout.fillWidth: true
                    text: landing.featured?.name || ""
                    font.pixelSize: Math.max(28, Math.min(50, hero.width * 0.042))
                    font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: !!text
                    text: landing.featured?.summary || ""
                    color: "#D9E4E8"
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                RowLayout {
                    visible: !!landing.featured
                    spacing: 10
                    TerminalButton {
                        primary: true
                        glyphName: landing.featured?.type === "show" ? "media" : "play"
                        text: landing.featured?.position ? "Resume" : landing.featured?.type === "show" ? "Browse Episodes" : "Play"
                        onClicked: landing.playOrOpen(landing.featured)
                    }
                    TerminalButton {
                        visible: !!landing.featured && landing.featured.type !== "show"
                        text: "Details"
                        onClicked: landing.detailsRequested(landing.featured)
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: !!landing.featured?.position && !!landing.featured?.duration
                    spacing: 12
                    HorizonProgressBar {
                        Layout.preferredWidth: Math.min(340, heroText.width * 0.65)
                        progress: (landing.featured?.position || 0) / Math.max(1, landing.featured?.duration || 1)
                    }
                    TerminalText {
                        text: Math.round(((landing.featured?.position || 0) / Math.max(1, landing.featured?.duration || 1)) * 100) + "%"
                        font.family: Theme.mono
                        font.pixelSize: 13
                        color: Theme.cyan
                    }
                }
            }
        }

        Shelf { title: "Continue Watching"; entries: landing.resume; resumeShelf: true }
        Shelf { title: "Recently Added"; entries: landing.recent }
        Shelf { title: "Movie Picks"; entries: landing.movies }
        Shelf { title: "TV Picks"; entries: landing.shows }
    }

    component Shelf: ColumnLayout {
        id: shelf
        required property string title
        required property var entries
        property bool resumeShelf: false
        Layout.fillWidth: true
        visible: shelf.entries.length > 0
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Rectangle { width: 3; height: 22; radius: 2; color: Theme.cyan }
            TerminalText {
                Layout.fillWidth: true
                text: shelf.title
                font.family: Theme.display
                font.weight: Font.DemiBold
                font.pixelSize: 22
            }
        }
        Loader {
            id: row
            Layout.fillWidth: true
            Layout.preferredHeight: shelf.resumeShelf ? 180 : 260
            readonly property bool nearViewport: landing.visible && shelf.visible &&
                shelf.y + shelf.height >= landing.contentY && shelf.y <= landing.contentY + landing.height + 100
            active: false
            onNearViewportChanged: if (nearViewport) Qt.callLater(() => row.active = true)
            Component.onCompleted: if (nearViewport) Qt.callLater(() => row.active = true)
            sourceComponent: ListView {
                id: strip
                orientation: ListView.Horizontal
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                layoutDirection: Qt.LeftToRight
                spacing: 11
                model: shelf.entries
                reuseItems: true
                cacheBuffer: 210
                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: TerminalButton {
                    id: card
                    required property var modelData
                    width: shelf.resumeShelf ? 250 : 157
                    height: strip.height - 10
                    subtle: true
                    padding: 4
                    leftPadding: 5
                    rightPadding: 5
                    text: modelData.name
                    Accessible.name: shelf.resumeShelf ? "Resume " + text : text
                    alignLeft: true
                    onActiveFocusChanged: if (activeFocus && !pressed) landing.focusTitle(modelData)
                    onClicked: shelf.resumeShelf ? landing.playRequested(modelData) : landing.detailsRequested(modelData)
                    contentItem: ColumnLayout {
                        spacing: 5
                        LandingArtwork {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            path: shelf.resumeShelf ? card.modelData.backdrop_url || card.modelData.artwork_url || ""
                                                    : card.modelData.artwork_url || ""
                        }
                        HorizonProgressBar {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 5
                            visible: shelf.resumeShelf
                            progress: (card.modelData.position || 0) / Math.max(1, card.modelData.duration || 1)
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: card.text
                            font.pixelSize: 18
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }

    component LandingArtwork: Item {
        id: artwork
        property string path: ""
        property string fallback: ""
        property string requested: ""
        property string thumbnail: ""
        property bool ready: false
        function load() {
            thumbnail = ""
            requested = path
            if (requested && (requested.startsWith("file://") || requested.startsWith("qrc:"))) {
                thumbnail = requested
                return
            }
            if (ready && requested) landing.core.fetchCinemaArtwork(requested)
        }
        function tryFallback() {
            if (fallback && requested === path && fallback !== path) {
                requested = fallback
                if (requested.startsWith("file://") || requested.startsWith("qrc:")) {
                    thumbnail = requested
                    return
                }
                landing.core.fetchCinemaArtwork(requested)
            }
        }
        Component.onCompleted: { ready = true; load() }
        onPathChanged: load()
        Connections {
            target: landing.core
            ignoreUnknownSignals: true
            function onCinemaArtworkReady(path, url) {
                if (path !== artwork.requested) return
                if (url) artwork.thumbnail = url
                else artwork.tryFallback()
            }
        }
        Rectangle { anchors.fill: parent; color: "#08101A"; radius: 12 }
        Image {
            anchors.fill: parent
            source: artwork.thumbnail
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            cache: true
            onStatusChanged: if (status === Image.Error) artwork.tryFallback()
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: artwork.width >= 350 ? Theme.fast : 0 } }
        }
    }
}
