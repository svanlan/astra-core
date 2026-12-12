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
    property var calmingSounds: []
    property var activeStory: null
    property var activeCalming: null
    property int sleepMinutesLeft: 0
    property string playbackStatusText: ""
    property bool muted: false
    property real savedVolume: 0.78
    // Optimistic toggle tracking while HA confirms
    property var optimisticStates: ({})
    property bool justSynced: false
    property bool wasBusy: false
    readonly property bool isRefreshing: Boolean(core && core.juniorBusy)
    signal backRequested()
    signal talkToDadRequested()

    onIsRefreshingChanged: {
        if (wasBusy && !isRefreshing) {
            justSynced = true
            bedtimeSyncedReset.restart()
        }
        wasBusy = isRefreshing
    }

    Timer {
        id: bedtimeSyncedReset
        interval: 1800
        onTriggered: bedtime.justSynced = false
    }

    readonly property var effectiveCalmingList: {
        if (calmingSounds && calmingSounds.length > 0) return calmingSounds
        return [
            { id: "rain", title: "Gentle Rain", subtitle: "Soft night rainfall", icon: "🌧", c1: "#1D4ED8", c2: "#1E3A8A", stream_url: "" },
            { id: "thunderstorm", title: "Thunderstorm", subtitle: "Distant rolling thunder", icon: "⛈", c1: "#4338CA", c2: "#1E1B4B", stream_url: "" },
            { id: "white_noise", title: "White Noise", subtitle: "Steady soothing hush", icon: "☁", c1: "#0369A1", c2: "#0C4A6E", stream_url: "" },
            { id: "brown_noise", title: "Brown Noise", subtitle: "Deep warm rumble", icon: "〰", c1: "#7C2D12", c2: "#431407", stream_url: "" },
            { id: "forest", title: "Night Forest", subtitle: "Crickets & night breeze", icon: "🌲", c1: "#15803D", c2: "#14532D", stream_url: "" },
            { id: "jungle", title: "Jungle Rain", subtitle: "Tropical treehouse night", icon: "🌴", c1: "#0F766E", c2: "#134E4A", stream_url: "" },
            { id: "ocean", title: "Ocean Waves", subtitle: "Gentle midnight surf", icon: "🌊", c1: "#0284C7", c2: "#0C4A6E", stream_url: "" },
            { id: "campfire", title: "Campfire", subtitle: "Crackling embers by river", icon: "🔥", c1: "#C2410C", c2: "#7C2D12", stream_url: "" },
            { id: "lullaby", title: "Bedtime Lullaby", subtitle: "Soft dreamy sleep melody", icon: "🎵", c1: "#9333EA", c2: "#581C87", stream_url: "" },
            { id: "space", title: "Deep Space", subtitle: "Ambient starlight drift", icon: "🌌", c1: "#3730A3", c2: "#1E1B4B", stream_url: "" },
            { id: "kids_story_space", title: "Sleepy Astronaut", subtitle: "Kids bedtime space story", icon: "🚀", c1: "#6D28D9", c2: "#3B0764", stream_url: "" },
            { id: "kids_story_animals", title: "Sleepy Forest Tales", subtitle: "Cozy animal bedtime stories", icon: "🐻", c1: "#BE185D", c2: "#831843", stream_url: "" }
        ]
    }

    // Discover Jensen's bedroom lights and group cleanly into CEILING (4 candle bulbs), LAMP, and STRIP
    readonly property var jensenLightGroups: {
        const homeObj = (core && core.home) ? core.home : ({})
        const areas = homeObj.areas || homeObj.rooms || []
        const childKey = String((profile && profile.child_name) || "jensen").trim().toLowerCase()
        const jensenLights = []
        const seen = ({})

        for (let i = 0; i < areas.length; i++) {
            const area = areas[i]
            const areaName = String(area.name || "").toLowerCase()
            const isChildArea = areaName.indexOf(childKey) >= 0 || areaName.indexOf("jensen") >= 0
            const lights = area.lights || []
            for (let j = 0; j < lights.length; j++) {
                const lt = lights[j]
                const eid = String(lt.entity_id || "")
                if (!eid || seen[eid]) continue
                const lname = String(lt.name || "").toLowerCase()
                const eidLow = eid.toLowerCase()
                if (isChildArea || lname.indexOf(childKey) >= 0 || eidLow.indexOf(childKey) >= 0
                        || lname.indexOf("jensen") >= 0 || eidLow.indexOf("jensen") >= 0) {
                    seen[eid] = true
                    jensenLights.push(lt)
                }
            }
        }

        const ceiling = [], lamp = [], strip = []
        for (let k = 0; k < jensenLights.length; k++) {
            const lt = jensenLights[k]
            const text = (String(lt.name || "") + " " + String(lt.entity_id || "")).toLowerCase()
            if (text.indexOf("strip") >= 0 || text.indexOf("led") >= 0 || text.indexOf("ribbon") >= 0 || text.indexOf("rope") >= 0) {
                strip.push(lt)
            } else if (text.indexOf("lamp") >= 0 || text.indexOf("nightstand") >= 0 || text.indexOf("bedside") >= 0 || text.indexOf("nightlight") >= 0) {
                lamp.push(lt)
            } else {
                // Candle bulbs / ceiling / overhead fixtures all belong to CEILING
                ceiling.push(lt)
            }
        }

        function pack(key, label, icon, accent, list) {
            const ids = list.map(x => String(x.entity_id))
            const anyOn = list.some(x => x.state === "on" || x.on === true)
            const effOn = optimisticStates[key] !== undefined ? Boolean(optimisticStates[key]) : anyOn
            return {
                key: key,
                label: label,
                icon: icon,
                accent: accent,
                ids: ids,
                count: ids.length,
                on: effOn,
                available: ids.length > 0
            }
        }

        return [
            pack("ceiling", "CEILING", "💡", "#F59E0B", ceiling),
            pack("lamp",    "LAMP",    "🛋", "#38BDF8", lamp),
            pack("strip",   "STRIP",   "✨", "#C084FC", strip)
        ]
    }

    Connections {
        target: bedtime.core
        ignoreUnknownSignals: true
        function onHomeChanged() {
            bedtime.optimisticStates = ({})
        }
    }

    onVisibleChanged: {
        if (visible && core) {
            if (core.refreshJuniorState) core.refreshJuniorState()
            if (core.watchHome) core.watchHome(true)
        }
    }

    Timer {
        interval: 15000
        running: bedtime.visible && Boolean(bedtime.core)
        repeat: true
        onTriggered: {
            if (bedtime.core && bedtime.core.refreshJuniorState) bedtime.core.refreshJuniorState()
        }
    }

    function toggleLightGroup(group) {
        if (!group || !group.ids || group.ids.length === 0) return
        const nextOn = !group.on
        const nextOpt = Object.assign({}, optimisticStates)
        nextOpt[group.key] = nextOn
        optimisticStates = nextOpt
        if (core && core.changeLights) {
            core.changeLights({ entities: group.ids }, { action: nextOn ? "on" : "off" })
        }
    }

    function playStory(story) {
        if (!story) return
        if (activeStory && activeStory.id === story.id) {
            togglePlayPause()
            return
        }
        activeStory = story
        activeCalming = null
        playbackStatusText = "Loading story..."
        storyPlayer.stop()
        const url = core && core.juniorFullUrl ? core.juniorFullUrl(story.audio_url || "") : ""
        if (url) {
            storyPlayer.source = url
            storyPlayer.play()
        } else {
            playbackStatusText = "Audio URL unavailable"
        }
    }

    function playCalmingItem(item) {
        if (!item) return
        if (activeCalming && activeCalming.id === item.id) {
            togglePlayPause()
            return
        }
        activeStory = null
        activeCalming = item
        playbackStatusText = "Connecting stream..."
        storyPlayer.stop()
        const url = core && core.juniorFullUrl ? core.juniorFullUrl(item.stream_url || "") : ""
        if (url) {
            storyPlayer.source = url
            storyPlayer.play()
        } else {
            playbackStatusText = "Stream ready on Core"
        }
    }

    function togglePlayPause() {
        if (storyPlayer.playbackState === MediaPlayer.PlayingState) {
            storyPlayer.pause()
        } else if (storyPlayer.source.toString().length > 0) {
            storyPlayer.play()
        }
    }

    function stopAudio() {
        storyPlayer.stop()
        activeStory = null
        activeCalming = null
        playbackStatusText = ""
    }

    function formatClock(d) {
        return ClockPreferences.formatTime(d, false)
    }

    function formatSec(ms) {
        const s = Math.max(0, Math.floor((ms || 0) / 1000))
        const h = Math.floor(s / 3600)
        const m = Math.floor((s % 3600) / 60)
        const r = s % 60
        if (h > 0) return h + ":" + (m < 10 ? "0" : "") + m + ":" + (r < 10 ? "0" : "") + r
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    AudioOutput {
        id: storyOut
        volume: bedtime.muted ? 0.0 : volSlider.value
    }

    MediaPlayer {
        id: storyPlayer
        audioOutput: storyOut
        onPlaybackStateChanged: {
            if (playbackState === MediaPlayer.PlayingState) {
                bedtime.playbackStatusText = "Playing"
            } else if (playbackState === MediaPlayer.PausedState) {
                bedtime.playbackStatusText = "Paused"
            } else if (playbackState === MediaPlayer.StoppedState) {
                if (!bedtime.activeStory && !bedtime.activeCalming) bedtime.playbackStatusText = ""
            }
        }
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.LoadingMedia || mediaStatus === MediaPlayer.BufferingMedia) {
                bedtime.playbackStatusText = "Buffering..."
            } else if (mediaStatus === MediaPlayer.BufferedMedia && playbackState === MediaPlayer.PlayingState) {
                bedtime.playbackStatusText = "Playing"
            } else if (mediaStatus === MediaPlayer.EndOfMedia) {
                if (bedtime.activeCalming) {
                    // Loop calming sound streams seamlessly until sleep timer stops them
                    storyPlayer.setPosition(0)
                    storyPlayer.play()
                } else {
                    bedtime.playbackStatusText = "Finished"
                }
            }
        }
        onErrorOccurred: (err, errStr) => {
            bedtime.playbackStatusText = "Audio error: " + (errStr || "Unable to stream")
        }
    }

    Timer {
        interval: 60000
        running: bedtime.sleepMinutesLeft > 0
        repeat: true
        onTriggered: {
            bedtime.sleepMinutesLeft = Math.max(0, bedtime.sleepMinutesLeft - 1)
            if (bedtime.sleepMinutesLeft === 0) {
                storyPlayer.pause()
                bedtime.playbackStatusText = "Sleep timer paused audio"
            }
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
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.03, 0.10, 0.52) }
            GradientStop { position: 0.5; color: Qt.rgba(0.02, 0.04, 0.12, 0.44) }
            GradientStop { position: 1.0; color: Qt.rgba(0.01, 0.02, 0.08, 0.65) }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12

        // ==================== TOP BAR ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            Rectangle {
                implicitHeight: 48; implicitWidth: 144; radius: 24
                color: Qt.rgba(0.10, 0.16, 0.34, 0.85)
                border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.50)
                Text { anchors.centerIn: parent; text: "← Home"; color: "#EBF5FF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                KidsTapFeedback { onTapped: bedtime.backRequested() }
            }

            Item { Layout.fillWidth: true }

            ColumnLayout {
                spacing: 0
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: bedtime.formatClock(bedtime.nowTime)
                    color: "#E8F2FF"
                    font.family: Theme.display; font.pixelSize: 52; font.bold: true
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "SWEET DREAMS, " + String((bedtime.profile && bedtime.profile.child_name) || "JENSEN").toUpperCase()
                          + (bedtime.sleepMinutesLeft > 0 ? ("  ·  ⏱ " + bedtime.sleepMinutesLeft + "m SLEEP TIMER") : "")
                    color: bedtime.sleepMinutesLeft > 0 ? "#FDE047" : "#9BB8DE"
                    font.pixelSize: 12; font.letterSpacing: 2.0; font.bold: true
                }
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                implicitHeight: 48; implicitWidth: 174; radius: 24
                gradient: Gradient {
                    GradientStop { position: 0; color: "#F43F5E" }
                    GradientStop { position: 1; color: "#BE123C" }
                }
                border.width: 1.5; border.color: "#FDA4AF"
                Text { anchors.centerIn: parent; text: "🎙  " + bedtime.talkLabel; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true }
                KidsTapFeedback { onTapped: bedtime.talkToDadRequested() }
            }
        }

        // ==================== MAIN CONTENT SPLIT ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // -------- LEFT: STORYBOOK BEDTIME STORIES SHELF --------
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 52
                radius: 24
                color: Qt.rgba(0.05, 0.08, 0.20, 0.78)
                border.width: 1.5; border.color: Qt.rgba(0.65, 0.80, 1.0, 0.30)

                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "✦  BEDTIME STORYBOOK SHELF"
                            color: "#FDE68A"; font.family: Theme.display; font.pixelSize: 17; font.letterSpacing: 1.8; font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                        Rectangle {
                            implicitHeight: 36; implicitWidth: 118; radius: 18
                            color: bedtime.isRefreshing ? "#0284C7" : bedtime.justSynced ? "#16A34A" : "#2563EB"
                            border.width: 1.5; border.color: bedtime.isRefreshing ? "#7DD3FC" : bedtime.justSynced ? "#86EFAC" : "#93C5FD"
                            Text {
                                anchors.centerIn: parent
                                text: bedtime.isRefreshing ? "↻ Syncing…" : bedtime.justSynced ? "✓ Updated" : "↻ Refresh"
                                color: "#FFFFFF"; font.pixelSize: 13; font.bold: true
                            }
                            KidsTapFeedback {
                                onTapped: {
                                    bedtime.justSynced = false
                                    bedtime.wasBusy = true
                                    if (bedtime.core && bedtime.core.refreshJuniorState) bedtime.core.refreshJuniorState(true)
                                }
                            }
                        }
                    }

                    GridView {
                        id: storyGrid
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        visible: (bedtime.stories && bedtime.stories.length > 0)
                        readonly property int cols: (bedtime.stories && bedtime.stories.length <= 2) ? 2 : 3
                        cellWidth: Math.max(195, Math.floor(width / cols))
                        cellHeight: Math.min(272, Math.max(224, Math.floor(height * 0.56)))
                        model: bedtime.stories || []

                        delegate: Item {
                            required property var modelData
                            required property int index
                            width: storyGrid.cellWidth - 12
                            height: storyGrid.cellHeight - 12
                            readonly property bool playingThis: bedtime.activeStory && bedtime.activeStory.id === modelData.id
                            readonly property string resolvedCover: modelData.cover_url && bedtime.core && bedtime.core.juniorFullUrl
                                ? bedtime.core.juniorFullUrl(modelData.cover_url) : ""

                            // Magical Storybook Cover Card
                            Rectangle {
                                anchors.fill: parent
                                radius: 20
                                clip: true
                                color: "#151B38"
                                border.width: playingThis ? 3 : 1.8
                                border.color: playingThis ? "#FDE047" : Qt.rgba(0.75, 0.86, 1.0, 0.42)

                                // Rich fallback illustrated cover gradient
                                Rectangle {
                                    anchors.fill: parent; anchors.margins: 1.5; radius: 18
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: index % 3 === 0 ? "#4338CA" : index % 3 === 1 ? "#9D174D" : "#0F766E" }
                                        GradientStop { position: 0.55; color: index % 3 === 0 ? "#1E1B4B" : index % 3 === 1 ? "#4C0519" : "#134E4A" }
                                        GradientStop { position: 1.0; color: "#0B1026" }
                                    }
                                }

                                // Uploaded Album / Storybook Cover Artwork (full-bleed)
                                Image {
                                    id: coverImg
                                    anchors.fill: parent; anchors.margins: 2
                                    visible: resolvedCover.length > 0 && status === Image.Ready
                                    source: resolvedCover
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    smooth: true
                                }

                                // Fallback storybook emblem when no custom cover artwork is uploaded
                                ColumnLayout {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    anchors.top: parent.top; anchors.topMargin: 28
                                    visible: !(resolvedCover.length > 0 && coverImg.status === Image.Ready)
                                    spacing: 4
                                    Text { Layout.alignment: Qt.AlignHCenter; text: "🌙"; font.pixelSize: 48 }
                                    Text { Layout.alignment: Qt.AlignHCenter; text: "✦  ✦  ✦"; color: "#FDE68A"; font.pixelSize: 13 }
                                }

                                // 3D Storybook Spine Highlight on Left Edge
                                Rectangle {
                                    anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                                    width: 10
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.28) }
                                        GradientStop { position: 0.65; color: Qt.rgba(1, 1, 1, 0.08) }
                                        GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.35) }
                                    }
                                }

                                // Top-right Duration / Now Playing Pill
                                Rectangle {
                                    anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 10
                                    implicitHeight: 26; implicitWidth: badgeTxt.implicitWidth + 18; radius: 13
                                    color: playingThis ? "#FDE047" : Qt.rgba(0.04, 0.07, 0.18, 0.82)
                                    border.width: 1; border.color: playingThis ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.25)
                                    Text {
                                        id: badgeTxt; anchors.centerIn: parent
                                        text: playingThis
                                            ? (storyPlayer.playbackState === MediaPlayer.PlayingState ? "♫ PLAYING" : "⏸ PAUSED")
                                            : (modelData.duration_sec > 0 ? bedtime.formatSec(modelData.duration_sec * 1000) : "STORY")
                                        color: playingThis ? "#111827" : "#E8F2FF"
                                        font.pixelSize: 11; font.bold: true
                                    }
                                }

                                // Bottom Scrim + Bold Title & Description
                                Rectangle {
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                    height: Math.max(92, parent.height * 0.44)
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                        GradientStop { position: 0.38; color: Qt.rgba(0.03, 0.05, 0.14, 0.84) }
                                        GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                                    }
                                    ColumnLayout {
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                        anchors.leftMargin: 16; anchors.rightMargin: 12; anchors.bottomMargin: 12
                                        spacing: 3
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.title || "Bedtime Story"
                                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true
                                            wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            visible: Boolean(modelData.description)
                                            text: modelData.description || ""
                                            color: "#BFD6F6"; font.pixelSize: 12
                                            elide: Text.ElideRight; maximumLineCount: 1
                                        }
                                    }
                                }

                                KidsTapFeedback {
                                    pressedScale: 0.94
                                    onTapped: bedtime.playStory(modelData)
                                }
                            }
                        }
                    }

                    // Friendly empty state when no stories uploaded yet
                    Item {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        visible: !(bedtime.stories && bedtime.stories.length > 0)
                        ColumnLayout {
                            anchors.centerIn: parent; width: parent.width * 0.82; spacing: 10
                            Text { Layout.alignment: Qt.AlignHCenter; text: "📚"; font.pixelSize: 54 }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: "No Bedtime Stories Yet"
                                color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true
                            }
                            Text {
                                Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                                text: "Upload your recorded stories with cover artwork in NEXUS → ASTRA-KIDS (JUNIOR), then tap Refresh."
                                color: "#A9C4E4"; font.pixelSize: 14; wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }

            // -------- RIGHT COLUMN: PLAYER + CALMING SOUNDS + JENSEN'S 3 LIGHT GROUPS --------
            ColumnLayout {
                Layout.fillHeight: true
                Layout.preferredWidth: 48
                Layout.fillWidth: true
                spacing: 10

                // 1. NOW PLAYING + SEEK + VOLUME + SLEEP TIMER
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 196
                    radius: 22
                    color: Qt.rgba(0.07, 0.11, 0.25, 0.86)
                    border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.34)

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 7

                        // Active Track Row
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Rectangle {
                                width: 42; height: 42; radius: 12; clip: true
                                color: bedtime.activeCalming ? bedtime.activeCalming.c1 : "#312E81"
                                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.32)
                                Image {
                                    anchors.fill: parent
                                    visible: Boolean(bedtime.activeStory && bedtime.activeStory.cover_url && bedtime.core)
                                    source: (bedtime.activeStory && bedtime.activeStory.cover_url && bedtime.core && bedtime.core.juniorFullUrl)
                                        ? bedtime.core.juniorFullUrl(bedtime.activeStory.cover_url) : ""
                                    fillMode: Image.PreserveAspectCrop
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: !(bedtime.activeStory && bedtime.activeStory.cover_url)
                                    text: bedtime.activeCalming ? bedtime.activeCalming.icon : (bedtime.activeStory ? "📖" : "🌙")
                                    font.pixelSize: 22
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: bedtime.activeStory ? bedtime.activeStory.title
                                        : bedtime.activeCalming ? bedtime.activeCalming.title
                                        : "Pick a Story or Calming Sound"
                                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true; elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: bedtime.playbackStatusText.length > 0
                                        ? bedtime.playbackStatusText
                                        : (bedtime.activeCalming ? bedtime.activeCalming.subtitle : "Tap any storybook or soothing sound below")
                                    color: bedtime.playbackStatusText.indexOf("error") >= 0 ? "#FB7185" : "#93C5FD"
                                    font.pixelSize: 12; elide: Text.ElideRight
                                }
                            }
                            Rectangle {
                                implicitWidth: 94; implicitHeight: 38; radius: 19
                                color: "#38BDF8"
                                opacity: (bedtime.activeStory || bedtime.activeCalming) ? 1.0 : 0.45
                                Text {
                                    anchors.centerIn: parent
                                    text: storyPlayer.playbackState === MediaPlayer.PlayingState ? "⏸ Pause" : "▶ Play"
                                    color: "#06101F"; font.bold: true; font.pixelSize: 14
                                }
                                KidsTapFeedback {
                                    tapEnabled: Boolean(bedtime.activeStory || bedtime.activeCalming)
                                    onTapped: bedtime.togglePlayPause()
                                }
                            }
                            Rectangle {
                                implicitWidth: 40; implicitHeight: 38; radius: 19
                                visible: Boolean(bedtime.activeStory || bedtime.activeCalming)
                                color: Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
                                Text { anchors.centerIn: parent; text: "⏹"; color: "#FFFFFF"; font.pixelSize: 15 }
                                KidsTapFeedback { onTapped: bedtime.stopAudio() }
                            }
                        }

                        // Interactive Progress / Seek Bar
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text { text: bedtime.formatSec(storyPlayer.position); color: "#B8D0F0"; font.pixelSize: 12 }
                            Slider {
                                id: seekSlider
                                Layout.fillWidth: true
                                from: 0
                                to: Math.max(1, storyPlayer.duration)
                                value: pressed ? value : storyPlayer.position
                                enabled: storyPlayer.seekable && storyPlayer.duration > 0
                                onMoved: storyPlayer.setPosition(Math.round(value))
                            }
                            Text { text: bedtime.formatSec(storyPlayer.duration); color: "#B8D0F0"; font.pixelSize: 12 }
                        }

                        // Volume Slider
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text {
                                text: bedtime.muted || volSlider.value <= 0.01 ? "🔇" : "🔊"
                                font.pixelSize: 18
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: bedtime.muted = !bedtime.muted
                                }
                            }
                            Slider {
                                id: volSlider
                                Layout.fillWidth: true
                                from: 0.0; to: 1.0; value: 0.78
                                onMoved: if (bedtime.muted && value > 0) bedtime.muted = false
                            }
                            Text {
                                text: Math.round((bedtime.muted ? 0 : volSlider.value) * 100) + "%"
                                color: "#DCEBFF"; font.pixelSize: 12; font.bold: true; Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight
                            }
                        }

                        // Sleep Timer Pills
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            Text { text: "Sleep:"; color: "#9BB3D4"; font.pixelSize: 12; font.bold: true }
                            Repeater {
                                model: [0, 10, 20, 30, 45, 60]
                                delegate: Rectangle {
                                    required property int modelData
                                    readonly property bool active: (modelData === 0 && bedtime.sleepMinutesLeft === 0) || (modelData > 0 && bedtime.sleepMinutesLeft === modelData)
                                    Layout.fillWidth: true; implicitHeight: 28; radius: 14
                                    color: active ? (modelData > 0 ? "#FDE047" : "#38BDF8") : Qt.rgba(1, 1, 1, 0.10)
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData === 0 ? "Off" : (modelData + "m")
                                        color: active ? "#0B1120" : "#DCEBFF"
                                        font.pixelSize: 12; font.bold: true
                                    }
                                    KidsTapFeedback { onTapped: bedtime.sleepMinutesLeft = modelData }
                                }
                            }
                        }
                    }
                }

                // 2. CURATED YOUTUBE CALMING SOUNDS & SLEEP STORIES (12 REAL STREAMS)
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 22
                    color: Qt.rgba(0.07, 0.11, 0.25, 0.84)
                    border.width: 1.5; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.30)

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 8
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "CALMING SOUNDS & SLEEP AUDIO"; color: "#93C5FD"; font.pixelSize: 12; font.letterSpacing: 1.6; font.bold: true }
                            Item { Layout.fillWidth: true }
                            Text { text: bedtime.effectiveCalmingList.length + " streams"; color: "#7DA2CE"; font.pixelSize: 11 }
                        }

                        GridView {
                            id: soundGrid
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            cellWidth: Math.floor(width / 2)
                            cellHeight: 56
                            model: bedtime.effectiveCalmingList
                            delegate: Item {
                                required property var modelData
                                width: soundGrid.cellWidth - 6
                                height: soundGrid.cellHeight - 6
                                readonly property bool selected: bedtime.activeCalming && bedtime.activeCalming.id === modelData.id

                                Rectangle {
                                    anchors.fill: parent; radius: 15
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0.0; color: selected ? modelData.c1 : Qt.rgba(0.14, 0.20, 0.38, 0.82) }
                                        GradientStop { position: 1.0; color: selected ? modelData.c2 : Qt.rgba(0.10, 0.15, 0.30, 0.82) }
                                    }
                                    border.width: selected ? 2 : 1
                                    border.color: selected ? "#FDE047" : Qt.rgba(0.75, 0.88, 1.0, 0.22)

                                    RowLayout {
                                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; spacing: 8
                                        Text { text: modelData.icon || "🎵"; font.pixelSize: 20 }
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 0
                                            Text { Layout.fillWidth: true; text: modelData.title; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight }
                                            Text { Layout.fillWidth: true; text: selected ? (bedtime.playbackStatusText || "Playing") : (modelData.subtitle || ""); color: selected ? "#FDE68A" : "#A5C0E5"; font.pixelSize: 10; elide: Text.ElideRight }
                                        }
                                    }
                                    KidsTapFeedback {
                                        pressedScale: 0.94
                                        onTapped: bedtime.playCalmingItem(modelData)
                                    }
                                }
                            }
                        }
                    }
                }

                // 3. JENSEN'S BEDROOM LIGHTS — 3 DEDICATED GROUPS: CEILING · LAMP · STRIP
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 122
                    radius: 22
                    color: Qt.rgba(0.07, 0.11, 0.25, 0.86)
                    border.width: 1.5; border.color: Qt.rgba(0.99, 0.86, 0.54, 0.34)

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 8
                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: String((bedtime.profile && bedtime.profile.child_name) || "JENSEN").toUpperCase() + "'S BEDROOM LIGHTS"
                                color: "#FDE68A"; font.pixelSize: 12; font.letterSpacing: 1.6; font.bold: true
                            }
                            Item { Layout.fillWidth: true }
                            Text { text: "Tap to toggle"; color: "#8BA7CA"; font.pixelSize: 11 }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            spacing: 10

                            Repeater {
                                model: bedtime.jensenLightGroups
                                delegate: Rectangle {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 16
                                    opacity: modelData.available ? 1.0 : 0.45
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: modelData.on ? modelData.accent : Qt.rgba(0.12, 0.17, 0.32, 0.90) }
                                        GradientStop { position: 1.0; color: modelData.on ? Qt.darker(modelData.accent, 1.55) : Qt.rgba(0.08, 0.12, 0.24, 0.92) }
                                    }
                                    border.width: modelData.on ? 2 : 1.2
                                    border.color: modelData.on ? "#FEF08A" : Qt.rgba(0.75, 0.86, 1.0, 0.28)

                                    ColumnLayout {
                                        anchors.centerIn: parent; spacing: 2
                                        RowLayout {
                                            Layout.alignment: Qt.AlignHCenter; spacing: 6
                                            Text { text: modelData.icon; font.pixelSize: 20 }
                                            Text {
                                                text: modelData.label
                                                color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true; font.letterSpacing: 1.0
                                            }
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignHCenter
                                            text: !modelData.available
                                                ? "Syncing..."
                                                : (modelData.count > 1 ? (modelData.count + " bulbs · ") : "") + (modelData.on ? "ON" : "OFF")
                                            color: modelData.on ? "#FEF9C3" : "#9BB3D4"
                                            font.pixelSize: 11; font.bold: true
                                        }
                                    }

                                    KidsTapFeedback {
                                        tapEnabled: modelData.available
                                        pressedScale: 0.93
                                        onTapped: bedtime.toggleLightGroup(modelData)
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: modelData.label + " light " + (modelData.on ? "on" : "off")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
