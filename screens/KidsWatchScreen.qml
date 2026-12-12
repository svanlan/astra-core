import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import Astra

Rectangle {
    id: watch
    required property var core
    required property var profile
    property var approvedPlex: []
    property var uploadedVideos: []
    property var activeVideo: null
    property bool overlayBlocking: false
    property string activeTab: "youtube" // youtube | plex | movies
    property bool justSynced: false
    property bool wasBusy: false
    readonly property bool isRefreshing: Boolean(core && core.juniorBusy)
    signal backRequested()
    signal openPlexItemRequested(var item)
    signal videoPlaybackStarted()

    function playUploadedVideo(item) {
        if (!item) return
        videoPlaybackStarted()
        activeVideo = item
        const url = (core && core.juniorFullUrl) ? core.juniorFullUrl(item.media_url || item.audio_url || "") : ""
        moviePlayer.stop()
        if (url) {
            moviePlayer.source = url
            moviePlayer.play()
        }
    }

    function stopVideo() {
        moviePlayer.stop()
        activeVideo = null
    }

    function fmtMs(ms) {
        const s = Math.max(0, Math.floor((ms || 0) / 1000))
        const h = Math.floor(s / 3600)
        const m = Math.floor((s % 3600) / 60)
        const r = s % 60
        if (h > 0) return h + ":" + (m < 10 ? "0" : "") + m + ":" + (r < 10 ? "0" : "") + r
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    onIsRefreshingChanged: {
        if (wasBusy && !isRefreshing) {
            justSynced = true
            syncedReset.restart()
        }
        wasBusy = isRefreshing
    }

    Timer {
        id: syncedReset
        interval: 1800
        onTriggered: watch.justSynced = false
    }

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.88)
    border.width: 1.8
    border.color: activeTab === "youtube" ? Qt.rgba(0.97, 0.44, 0.44, 0.55) : Qt.rgba(0.38, 0.65, 0.98, 0.55)

    readonly property bool youtubeLiveActive: visible && activeTab === "youtube" && !overlayBlocking && !Boolean(activeVideo)

    readonly property var displayPlexItems: {
        if (approvedPlex && approvedPlex.length > 0) return approvedPlex
        const libs = (profile && profile.approved_plex_libraries) || []
        const catalog = (core && core.mediaCatalog) ? core.mediaCatalog : ({})
        const items = catalog.items || catalog.recent || catalog.movies || []
        if (!Array.isArray(items) || libs.length === 0) return []
        const lower = libs.map(x => String(x || "").toLowerCase())
        return items.filter(it => {
            const lib = String(it.library || it.section || it.library_title || "").toLowerCase()
            return lib && lower.some(l => lib.indexOf(l) >= 0)
        }).slice(0, 24)
    }

    onVisibleChanged: {
        if (visible && core && core.refreshJuniorState) core.refreshJuniorState()
        if (!visible) stopVideo()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== WATCH HEADER & TAB SWITCHER ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            // YouTube Tab
            Rectangle {
                implicitHeight: 44; implicitWidth: 162; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0.0; color: watch.activeTab === "youtube" ? "#EF4444" : Qt.rgba(1, 1, 1, 0.09) }
                    GradientStop { position: 1.0; color: watch.activeTab === "youtube" ? "#B91C1C" : Qt.rgba(1, 1, 1, 0.05) }
                }
                border.width: watch.activeTab === "youtube" ? 2 : 1
                border.color: watch.activeTab === "youtube" ? "#FCA5A5" : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    anchors.centerIn: parent; spacing: 8
                    Text { text: "▶"; color: "#FFFFFF"; font.pixelSize: 16; font.bold: true }
                    Text { text: "YouTube"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                }
                KidsTapFeedback { onTapped: watch.activeTab = "youtube" }
                Accessible.role: Accessible.Button; Accessible.name: "YouTube"
            }

            // Approved Plex Tab
            Rectangle {
                implicitHeight: 44; implicitWidth: 214; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0.0; color: watch.activeTab === "plex" ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.09) }
                    GradientStop { position: 1.0; color: watch.activeTab === "plex" ? "#1D4ED8" : Qt.rgba(1, 1, 1, 0.05) }
                }
                border.width: watch.activeTab === "plex" ? 2 : 1
                border.color: watch.activeTab === "plex" ? "#93C5FD" : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    anchors.centerIn: parent; spacing: 8
                    Text { text: "🎬"; font.pixelSize: 17 }
                    Text {
                        text: "Plex" + (watch.displayPlexItems.length > 0 ? (" (" + watch.displayPlexItems.length + ")") : "")
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true
                    }
                }
                KidsTapFeedback {
                    onTapped: {
                        watch.activeTab = "plex"
                        if (watch.core && watch.core.refreshJuniorState) watch.core.refreshJuniorState(false)
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Approved Plex"
            }

            // Uploaded Movies Tab (My Movies from NEXUS Media Upload)
            Rectangle {
                implicitHeight: 44
                implicitWidth: myMovRow.implicitWidth + 32
                radius: 22
                gradient: Gradient {
                    GradientStop { position: 0.0; color: watch.activeTab === "movies" ? "#9333EA" : Qt.rgba(1, 1, 1, 0.09) }
                    GradientStop { position: 1.0; color: watch.activeTab === "movies" ? "#581C87" : Qt.rgba(1, 1, 1, 0.05) }
                }
                border.width: watch.activeTab === "movies" ? 2 : 1
                border.color: watch.activeTab === "movies" ? "#E9D5FF" : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    id: myMovRow; anchors.centerIn: parent; spacing: 8
                    Text { text: "🎞"; font.pixelSize: 17 }
                    Text {
                        text: "My Movies" + (watch.uploadedVideos && watch.uploadedVideos.length > 0 ? (" (" + watch.uploadedVideos.length + ")") : "")
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true
                    }
                }
                KidsTapFeedback {
                    onTapped: {
                        watch.activeTab = "movies"
                        if (watch.core && watch.core.refreshJuniorState) watch.core.refreshJuniorState(false)
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "My Movies"
            }

            Item { Layout.fillWidth: true }

            // Inline YouTube Browser Controls
            RowLayout {
                visible: watch.activeTab === "youtube"
                spacing: 8

                Repeater {
                    model: [
                        { label: "←", tip: "Back", act: "back" },
                        { label: "→", tip: "Forward", act: "forward" },
                        { label: "⌂ Home", tip: "YouTube Home", act: "home" },
                        { label: "↻", tip: "Reload", act: "reload" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        implicitHeight: 38
                        implicitWidth: Math.max(44, navLbl.implicitWidth + 24)
                        radius: 19
                        color: Qt.rgba(1, 1, 1, 0.11)
                        border.width: 1; border.color: Qt.rgba(0.80, 0.90, 1.0, 0.28)
                        Text { id: navLbl; anchors.centerIn: parent; text: modelData.label; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                        KidsTapFeedback {
                            onTapped: {
                                if (modelData.act === "back") ytView.goBack()
                                else if (modelData.act === "forward") ytView.goForward()
                                else if (modelData.act === "home") ytView.goHome()
                                else if (modelData.act === "reload") ytView.reload()
                            }
                        }
                        Accessible.role: Accessible.Button; Accessible.name: modelData.tip
                    }
                }

                Rectangle {
                    implicitHeight: 38; implicitWidth: 122; radius: 19
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "#4F46E5" }
                        GradientStop { position: 1.0; color: "#EC4899" }
                    }
                    border.width: 1.5; border.color: "#FDE68A"
                    Text { anchors.centerIn: parent; text: "⛶ Fullscreen"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                    KidsTapFeedback { onTapped: ytView.enterFullscreen() }
                }
            }

            // Plex & My Movies Refresh Button (with clear active syncing & synced states!)
            Rectangle {
                visible: watch.activeTab === "plex" || watch.activeTab === "movies"
                implicitHeight: 40; implicitWidth: 128; radius: 20
                gradient: Gradient {
                    GradientStop {
                        position: 0.0
                        color: watch.isRefreshing ? "#0284C7" : watch.justSynced ? "#16A34A" : "#2563EB"
                    }
                    GradientStop {
                        position: 1.0
                        color: watch.isRefreshing ? "#0369A1" : watch.justSynced ? "#15803D" : "#1E40AF"
                    }
                }
                border.width: 1.8
                border.color: watch.isRefreshing ? "#7DD3FC" : watch.justSynced ? "#86EFAC" : "#93C5FD"
                Text {
                    anchors.centerIn: parent
                    text: watch.isRefreshing ? "↻ Syncing…" : watch.justSynced ? "✓ Updated" : "↻ Refresh"
                    color: "#FFFFFF"; font.pixelSize: 14; font.bold: true
                }
                KidsTapFeedback {
                    onTapped: {
                        watch.justSynced = false
                        watch.wasBusy = true
                        if (watch.core && watch.core.refreshJuniorState) watch.core.refreshJuniorState(true)
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Refresh Approved Plex"
            }
        }

        // ==================== STAGE CONTENT ====================
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // ---- 1. LIVE IN-WINDOW SIGNED-IN YOUTUBE STAGE ----
            Rectangle {
                anchors.fill: parent
                visible: watch.activeTab === "youtube"
                radius: 18
                color: "#090D18"
                border.width: 1.5
                border.color: Qt.rgba(0.97, 0.44, 0.44, 0.35)

                // Background preview / loading state (native Android WebView renders directly on top)
                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 12
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 92; height: 64; radius: 18
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#EF4444" }
                            GradientStop { position: 1.0; color: "#B91C1C" }
                        }
                        Text { anchors.centerIn: parent; text: "▶"; color: "#FFFFFF"; font.pixelSize: 32; font.bold: true }
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "YouTube In-Window Player"
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: Qt.platform.os === "android"
                            ? "Loading signed-in YouTube right inside ASTRA-KIDS..."
                            : "Live signed-in YouTube WebView renders directly in this frame on Android tablets."
                        color: "#9BB5D9"; font.pixelSize: 14
                    }
                }

                // Native Android Embedded WebView synced to exact QML viewport coordinates
                EmbeddedYouTube {
                    id: ytView
                    anchors.fill: parent
                    anchors.margins: 2
                    active: watch.youtubeLiveActive
                    initialUrl: "https://www.youtube.com/"
                }
            }

            // ---- 2. APPROVED PLEX MOVIES & TV SHOWS POSTER SHELF ----
            Item {
                anchors.fill: parent
                visible: watch.activeTab === "plex"

                GridView {
                    id: plexGrid
                    anchors.fill: parent
                    clip: true
                    visible: watch.displayPlexItems.length > 0
                    readonly property int cols: Math.max(3, Math.floor(width / 205))
                    cellWidth: Math.floor(width / cols)
                    cellHeight: 276
                    model: watch.displayPlexItems

                    delegate: Item {
                        required property var modelData
                        required property int index
                        width: plexGrid.cellWidth - 12
                        height: plexGrid.cellHeight - 12
                        readonly property string resolvedPoster: {
                            const raw = modelData.poster_url || modelData.artwork_url || ""
                            return (raw && watch.core && watch.core.juniorFullUrl) ? watch.core.juniorFullUrl(raw) : ""
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 18
                            color: "#111A36"
                            border.width: 1.8
                            border.color: Qt.rgba(0.45, 0.72, 1.0, 0.45)

                            // Gradient fallback behind poster
                            Rectangle {
                                anchors.fill: parent; anchors.margins: 1.5; radius: 16
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: index % 3 === 0 ? "#1D4ED8" : index % 3 === 1 ? "#6D28D9" : "#0F766E" }
                                    GradientStop { position: 1.0; color: "#0B1026" }
                                }
                            }

                            // Real Plex Poster Artwork
                            Image {
                                id: posterImg
                                anchors.fill: parent; anchors.margins: 2
                                visible: resolvedPoster.length > 0 && status === Image.Ready
                                source: resolvedPoster
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                smooth: true
                            }

                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.top: parent.top; anchors.topMargin: 56
                                visible: !(resolvedPoster.length > 0 && posterImg.status === Image.Ready)
                                text: String(modelData.kind || "").toLowerCase() === "show" ? "📺" : "🎬"
                                font.pixelSize: 52
                            }

                            // Top-right Type / Year Pill
                            Rectangle {
                                anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 10
                                implicitHeight: 24; implicitWidth: kindTxt.implicitWidth + 16; radius: 12
                                color: Qt.rgba(0.04, 0.07, 0.18, 0.84)
                                border.width: 1; border.color: Qt.rgba(0.60, 0.82, 1.0, 0.40)
                                Text {
                                    id: kindTxt; anchors.centerIn: parent
                                    text: (String(modelData.kind || "movie").toLowerCase() === "show" ? "TV SHOW" : "MOVIE")
                                          + (modelData.year ? (" · " + modelData.year) : "")
                                    color: "#93C5FD"; font.pixelSize: 10; font.bold: true
                                }
                            }

                            // Bottom Scrim + Title + Play Hint
                            Rectangle {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                anchors.margins: 1.5
                                height: 84; radius: 16
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                    GradientStop { position: 0.42; color: Qt.rgba(0.03, 0.05, 0.14, 0.86) }
                                    GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                                }
                                ColumnLayout {
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                    anchors.leftMargin: 12; anchors.rightMargin: 12; anchors.bottomMargin: 10
                                    spacing: 2
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.title || modelData.name || "Movie"
                                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                    }
                                    Text {
                                        text: "▶ Tap to Watch"
                                        color: "#60A5FA"; font.pixelSize: 11; font.bold: true
                                    }
                                }
                            }

                            KidsTapFeedback {
                                pressedScale: 0.94
                                onTapped: watch.openPlexItemRequested(modelData)
                            }
                        }
                    }
                }

                // Friendly Empty State
                ColumnLayout {
                    anchors.centerIn: parent
                    width: Math.min(540, parent.width * 0.82)
                    visible: watch.displayPlexItems.length === 0
                    spacing: 12
                    Text { Layout.alignment: Qt.AlignHCenter; text: "🎬"; font.pixelSize: 56 }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "No Approved Plex Movies or Shows Yet"
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Text {
                        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                        text: "Open NEXUS → ASTRA-KIDS (JUNIOR) → Approved Plex Movies & Shows to search your Plex library and approve favorites for " + String((watch.profile && watch.profile.child_name) || "Jensen") + "."
                        color: "#A9C4E4"; font.pixelSize: 15; wrapMode: Text.WordWrap
                    }
                }
            }

            // ---- 3. UPLOADED MY MOVIES SHELF (from NEXUS Media Upload) ----
            Item {
                anchors.fill: parent
                visible: watch.activeTab === "movies"

                GridView {
                    id: moviesGrid
                    anchors.fill: parent
                    clip: true
                    visible: (watch.uploadedVideos || []).length > 0
                    readonly property int cols: Math.max(3, Math.floor(width / 225))
                    cellWidth: Math.floor(width / cols)
                    cellHeight: 238
                    model: watch.uploadedVideos || []

                    delegate: Item {
                        required property var modelData
                        required property int index
                        width: moviesGrid.cellWidth - 12
                        height: moviesGrid.cellHeight - 12
                        readonly property string coverSrc: {
                            const raw = modelData.cover_url || ""
                            return (raw && watch.core && watch.core.juniorFullUrl) ? watch.core.juniorFullUrl(raw) : ""
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 20; clip: true
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: index % 3 === 0 ? "#7E22CE" : index % 3 === 1 ? "#2563EB" : "#0F766E" }
                                GradientStop { position: 1.0; color: "#0B1026" }
                            }
                            border.width: 2; border.color: "#E9D5FF"

                            Image {
                                id: movCover
                                anchors.fill: parent; anchors.margins: 2
                                visible: coverSrc.length > 0 && status === Image.Ready
                                source: coverSrc
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true; smooth: true
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.top: parent.top; anchors.topMargin: 44
                                visible: !(coverSrc.length > 0 && movCover.status === Image.Ready)
                                text: "🎬"; font.pixelSize: 54
                            }
                            Rectangle {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                anchors.margins: 2; height: 84; radius: 16
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                    GradientStop { position: 0.42; color: Qt.rgba(0.03, 0.05, 0.14, 0.86) }
                                    GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                                }
                                ColumnLayout {
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                    anchors.leftMargin: 12; anchors.rightMargin: 12; anchors.bottomMargin: 10; spacing: 2
                                    Text {
                                        Layout.fillWidth: true; text: modelData.title || "Movie"
                                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                    }
                                    Text { text: "▶ Tap to Play"; color: "#E9D5FF"; font.pixelSize: 11; font.bold: true }
                                }
                            }
                            KidsTapFeedback {
                                pressedScale: 0.94
                                onTapped: watch.playUploadedVideo(modelData)
                            }
                        }
                    }
                }

                ColumnLayout {
                    anchors.centerIn: parent
                    width: Math.min(540, parent.width * 0.82)
                    visible: (watch.uploadedVideos || []).length === 0
                    spacing: 12
                    Text { Layout.alignment: Qt.AlignHCenter; text: "🎞"; font.pixelSize: 56 }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "No Uploaded Movies Yet"
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Text {
                        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                        text: "Open NEXUS → ASTRA-KIDS (JUNIOR) → Media Upload & Library to upload MP4 / MOV / WEBM videos or assign existing uploads to Watch (Movie)."
                        color: "#A9C4E4"; font.pixelSize: 15; wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }

    // ==================== BUILT-IN KID-FRIENDLY MOVIE PLAYER OVERLAY ====================
    AudioOutput { id: movieAudio; volume: movieVol.value }
    MediaPlayer {
        id: moviePlayer
        audioOutput: movieAudio
        videoOutput: movieSurface
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.EndOfMedia) watch.stopVideo()
        }
    }

    Rectangle {
        visible: Boolean(watch.activeVideo)
        anchors.fill: parent
        radius: 24; clip: true
        color: "#02040B"
        z: 40

        VideoOutput {
            id: movieSurface
            anchors.fill: parent
            fillMode: VideoOutput.PreserveAspectFit
        }

        // Top glowing Back pill + Movie title
        RowLayout {
            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
            anchors.margins: 16; spacing: 12
            Rectangle {
                implicitHeight: 46; implicitWidth: 186; radius: 23
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#EC4899" }
                    GradientStop { position: 1.0; color: "#7C3AED" }
                }
                border.width: 2; border.color: "#FDE68A"
                Text { anchors.centerIn: parent; text: "✕ Back to Movies"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true }
                KidsTapFeedback { onTapped: watch.stopVideo() }
            }
            Rectangle {
                implicitHeight: 40; implicitWidth: Math.min(480, movTitleLbl.implicitWidth + 28); radius: 20
                color: Qt.rgba(0.03, 0.05, 0.14, 0.80)
                Text {
                    id: movTitleLbl; anchors.centerIn: parent
                    text: watch.activeVideo ? (watch.activeVideo.title || "Movie") : ""
                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true; elide: Text.ElideRight
                }
            }
            Item { Layout.fillWidth: true }
        }

        // Bottom Kid-Friendly Transport Bar
        Rectangle {
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.margins: 14; height: 74; radius: 22
            color: Qt.rgba(0.05, 0.08, 0.20, 0.88)
            border.width: 1.5; border.color: Qt.rgba(0.65, 0.82, 1.0, 0.45)

            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 10
                Rectangle {
                    width: 44; height: 44; radius: 22; color: Qt.rgba(1, 1, 1, 0.12)
                    Text { anchors.centerIn: parent; text: "⏪"; font.pixelSize: 18 }
                    KidsTapFeedback { activeRadius: 22; onTapped: moviePlayer.setPosition(Math.max(0, moviePlayer.position - 15000)) }
                }
                Rectangle {
                    width: 52; height: 52; radius: 26; color: "#3B82F6"; border.width: 2; border.color: "#93C5FD"
                    Text {
                        anchors.centerIn: parent
                        text: moviePlayer.playbackState === MediaPlayer.PlayingState ? "⏸" : "▶"
                        color: "#FFFFFF"; font.pixelSize: 22; font.bold: true
                    }
                    KidsTapFeedback {
                        activeRadius: 26
                        onTapped: {
                            if (moviePlayer.playbackState === MediaPlayer.PlayingState) moviePlayer.pause()
                            else moviePlayer.play()
                        }
                    }
                }
                Rectangle {
                    width: 44; height: 44; radius: 22; color: Qt.rgba(1, 1, 1, 0.12)
                    Text { anchors.centerIn: parent; text: "⏩"; font.pixelSize: 18 }
                    KidsTapFeedback { activeRadius: 22; onTapped: moviePlayer.setPosition(Math.min(moviePlayer.duration, moviePlayer.position + 15000)) }
                }
                Text { text: watch.fmtMs(moviePlayer.position); color: "#E2E8F0"; font.pixelSize: 12; font.bold: true }
                Slider {
                    Layout.fillWidth: true
                    from: 0; to: Math.max(1000, moviePlayer.duration)
                    value: pressed ? value : moviePlayer.position
                    onMoved: moviePlayer.setPosition(value)
                }
                Text { text: watch.fmtMs(moviePlayer.duration); color: "#E2E8F0"; font.pixelSize: 12; font.bold: true }
                Text { text: "🔊"; font.pixelSize: 16 }
                Slider { id: movieVol; Layout.preferredWidth: 86; from: 0.0; to: 1.0; value: 0.85 }
            }
        }
    }
}
