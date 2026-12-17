import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Item {
    id: kids
    required property var core
    required property var voice
    property string activeView: "home" // home | chat | mystuff | routines | bedtime | watch | listen | placeholder
    property string placeholderKey: ""
    property string placeholderTitle: ""
    property bool keyboardOpen: false
    property bool pinModalOpen: false
    property bool overlayBlocking: false
    property string pinError: ""
    signal parentSettingsUnlocked()
    signal openIntercomRequested(string targetName)
    signal openPlexItemRequested(var item)
    property string voiceBanner: ""

    readonly property var juniorData: (core && core.juniorState) ? core.juniorState : ({})
    readonly property var profile: juniorData.profile || ({})
    readonly property var allMedia: juniorData.stories || []
    readonly property var stories: allMedia.filter(x => (x.media_type || "bedtime") === "bedtime")
    readonly property var musicItems: allMedia.filter(x => x.media_type === "music")
    readonly property var videoItems: allMedia.filter(x => x.media_type === "video")
    readonly property var calmingSounds: juniorData.calming_sounds || []
    readonly property var approvedPlex: juniorData.approved_plex || []
    readonly property var artworks: juniorData.artworks || []
    property var viewingArtwork: null
    readonly property string childName: String(profile.child_name || "Jensen")
    readonly property string greetingSub: String(profile.greeting_subtitle || "What do you want to do tonight?")
    readonly property string talkLabel: String(profile.talk_label || "Talk to Dad")
    readonly property string talkTarget: String(profile.talk_target || "ATLAS")
    readonly property bool entertainmentLocked: Boolean(juniorData.entertainment_locked || profile.entertainment_locked)
    readonly property var enabledApps: profile.enabled_apps || ["games","watch","listen","learn","create","explore","challenges","bedtime","build","discover"]
    readonly property bool watchVideoFullscreen: activeView === "watch" && Boolean(watchScreen.activeVideo) && watchScreen.videoFullscreen

    property date nowTime: new Date()
    Timer { interval: 1000; running: kids.visible; repeat: true; onTriggered: kids.nowTime = new Date() }

    function orbMode() {
        if (!voice) return "idle"
        const st = String(voice.stateLabel || "").toLowerCase()
        if (voice.recording || st.indexOf("listen") >= 0 || st.indexOf("follow") >= 0) return "listening"
        if (st.indexOf("speak") >= 0) return "speaking"
        if (voice.busy || st.indexOf("think") >= 0 || st.indexOf("transcrib") >= 0 || st.indexOf("process") >= 0) return "reasoning"
        return "idle"
    }

    function approvedPlexItems() {
        const libs = (profile && profile.approved_plex_libraries) || []
        const catalog = (core && core.mediaCatalog) ? core.mediaCatalog : ({})
        const items = catalog.items || catalog.recent || catalog.movies || []
        if (!Array.isArray(items)) return []
        if (!libs.length) return items.slice(0, 12)
        const lower = libs.map(x => String(x || "").toLowerCase())
        return items.filter(it => {
            const lib = String(it.library || it.section || it.library_title || "").toLowerCase()
            return !lib || lower.some(l => lib.indexOf(l) >= 0)
        }).slice(0, 18)
    }

    onActiveViewChanged: {
        if (activeView === "watch") {
            listenScreen.stopAudio()
            bedtimeScreen.stopAudio()
        } else if (activeView === "bedtime") {
            listenScreen.stopAudio()
            watchScreen.stopVideo()
        }
        if (core && core.refreshJuniorState && (activeView === "routines" || activeView === "bedtime" || activeView === "listen" || activeView === "mystuff" || activeView === "watch")) {
            core.refreshJuniorState()
        }
    }
    Timer {
        running: kids.visible && kids.activeView === "routines"
        repeat: true
        interval: 1000
        property double requested: 0
        onTriggered: {
            const reset = Number(kids.profile.routine_reset_ms || 0)
            if (reset && Date.now() >= reset && Date.now() - requested > 15000 && kids.core.connected) {
                requested = Date.now()
                kids.core.refreshJuniorState()
            }
        }
    }
    onVisibleChanged: {
        if (visible && core) {
            if (core.refreshJuniorState) core.refreshJuniorState()
            if (core.refreshJuniorChallenges) core.refreshJuniorChallenges(false)
            if (core.watchHome) core.watchHome(true)
        }
    }

    function openStoryInBedtime(story) {
        if (!story) return
        const mt = story.media_type || "bedtime"
        if (mt === "music") {
            bedtimeScreen.stopAudio()
            watchScreen.stopVideo()
            activeView = "listen"
            listenScreen.activeTab = "music"
            listenScreen.playTrack(story)
            return
        }
        if (mt === "video") {
            bedtimeScreen.stopAudio()
            listenScreen.stopAudio()
            activeView = "watch"
            watchScreen.activeTab = "movies"
            watchScreen.playUploadedVideo(story)
            return
        }
        listenScreen.stopAudio()
        watchScreen.stopVideo()
        activeView = "bedtime"
        bedtimeScreen.playStory(story)
    }

    function openAppTile(tile) {
        if (tile.key === "bedtime") { activeView = "bedtime"; return }
        if (entertainmentLocked && tile.key !== "bedtime") return
        if (tile.key === "watch") { activeView = "watch"; if (core) core.refreshMedia(); return }
        if (tile.key === "listen") { activeView = "listen"; return }
        if (tile.key === "games") { activeView = "games"; return }
        if (tile.key === "create") { activeView = "create"; return }
        if (tile.key === "learn") { activeView = "learn"; return }
        if (tile.key === "build") { activeView = "build"; return }
        if (tile.key === "explore") { activeView = "explore"; return }
        if (tile.key === "discover") { activeView = "discover"; return }
        if (tile.key === "challenges") { activeView = "challenges"; return }
        placeholderKey = tile.key
        placeholderTitle = tile.title
        activeView = "placeholder"
    }

    Connections {
        target: kids.core
        function onJuniorPinResult(ok) {
            if (ok) {
                kids.pinModalOpen = false
                kids.pinError = ""
                kids.parentSettingsUnlocked()
            } else {
                kids.pinError = "Incorrect Parent PIN"
            }
        }
        function onJuniorStoryPlayRequested(story) {
            kids.openStoryInBedtime(story)
        }
        function onExploreRequested(id) {
            if (!kids.visible || kids.entertainmentLocked || !kids.enabledApps.includes("explore")) return
            fieldGuide.requested = id
            if (kids.activeView === "explore") fieldGuide.sync()
            else kids.activeView = "explore"
        }
        function onJuniorChallengeVoiceOpen(tab, challengeId) {
            kids.activeView = "challenges"
            challengesScreen.openFromVoice(tab, challengeId)
        }
    }

    // Full-bleed original illustrated nighttime landscape backdrop (tent, trees, starry sky, rocket)
    Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("../assets/kids/kids_night_bg.jpg")
        fillMode: Image.PreserveAspectCrop
    }

    // Subtle dark readability vignette behind center tiles
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.04, 0.11, 0.34) }
            GradientStop { position: 0.55; color: Qt.rgba(0.02, 0.04, 0.11, 0.18) }
            GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.11, 0.25) }
        }
    }

    // Interactive Illustrated Moon in upper-right sky -> shortcut to Bedtime!
    Item {
        id: interactiveMoon
        visible: kids.activeView === "home"
        width: 96; height: 96
        anchors.top: parent.top; anchors.topMargin: 72
        anchors.right: parent.right; anchors.rightMargin: 28
        z: 5

        Canvas {
            anchors.fill: parent; antialiasing: true
            onPaint: {
                const ctx = getContext("2d")
                const cx = width / 2, cy = height / 2, r = 34
                ctx.clearRect(0, 0, width, height)
                const g = ctx.createRadialGradient(cx, cy, r * 0.4, cx, cy, r * 1.4)
                g.addColorStop(0, "rgba(219, 234, 254, 0.65)")
                g.addColorStop(1, "rgba(147, 197, 253, 0)")
                ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r * 1.4, 0, Math.PI * 2); ctx.fill()

                const m = ctx.createRadialGradient(cx - 10, cy - 10, 4, cx, cy, r)
                m.addColorStop(0, "#F8FAFC"); m.addColorStop(0.7, "#BFDBFE"); m.addColorStop(1, "#93C5FD")
                ctx.fillStyle = m; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill()

                ctx.fillStyle = "rgba(96, 165, 250, 0.35)"
                ctx.beginPath(); ctx.arc(cx - 10, cy - 6, 7, 0, Math.PI * 2); ctx.fill()
                ctx.beginPath(); ctx.arc(cx + 12, cy + 8, 9, 0, Math.PI * 2); ctx.fill()
                ctx.beginPath(); ctx.arc(cx + 6, cy - 14, 4, 0, Math.PI * 2); ctx.fill()
            }
        }
        KidsTapFeedback {
            activeRadius: 48
            pressedScale: 0.90
            onTapped: kids.activeView = "bedtime"
        }
        Accessible.role: Accessible.Button
        Accessible.name: "Open Bedtime mode"
    }

    // ==================== MAIN HOME + SUB-VIEWS LAYOUT ====================
    ColumnLayout {
        anchors.fill: parent
        visible: kids.activeView !== "bedtime"
        anchors.leftMargin: kids.watchVideoFullscreen ? 0 : 16
        anchors.rightMargin: kids.watchVideoFullscreen ? 0 : 16
        anchors.topMargin: kids.watchVideoFullscreen ? 0 : 10
        anchors.bottomMargin: kids.watchVideoFullscreen ? 0 : 14
        spacing: kids.watchVideoFullscreen ? 0 : 8

        // TOP HEADER: Multicolored ASTRA-KIDS branding + Talk to Dad + Clock + Wi-Fi + Protected Settings
        RowLayout {
            visible: !kids.watchVideoFullscreen
            Layout.fillWidth: true
            Layout.preferredHeight: 54
            spacing: 12

            // Star emblem + ASTRA-KIDS multicolored wordmark
            Row {
                spacing: 8
                Canvas {
                    width: 34; height: 34; anchors.verticalCenter: parent.verticalCenter; antialiasing: true
                    onPaint: {
                        const ctx = getContext("2d"), cx = 17, cy = 17
                        ctx.clearRect(0, 0, 34, 34)
                        ctx.fillStyle = "#E0F2FE"
                        ctx.beginPath()
                        ctx.moveTo(cx, 2); ctx.quadraticCurveTo(cx, cy, 32, cy)
                        ctx.quadraticCurveTo(cx, cy, cx, 32); ctx.quadraticCurveTo(cx, cy, 2, cy)
                        ctx.quadraticCurveTo(cx, cy, cx, 2); ctx.fill()
                    }
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: "ASTRA-"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 30; font.bold: true; font.letterSpacing: 2 }
                    Text { text: "K"; color: "#38BDF8"; font.family: Theme.display; font.pixelSize: 30; font.bold: true; font.letterSpacing: 2 }
                    Text { text: "I"; color: "#4ADE80"; font.family: Theme.display; font.pixelSize: 30; font.bold: true; font.letterSpacing: 2 }
                    Text { text: "D"; color: "#FACC15"; font.family: Theme.display; font.pixelSize: 30; font.bold: true; font.letterSpacing: 2 }
                    Text { text: "S"; color: "#F472B6"; font.family: Theme.display; font.pixelSize: 30; font.bold: true; font.letterSpacing: 2 }
                }
            }

            Item { Layout.fillWidth: true }

            // Persistent Prominent Talk to Dad Button (Always available, even in entertainment lock!)
            Rectangle {
                implicitHeight: 44; implicitWidth: talkTxt.implicitWidth + 32; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0; color: "#FB7185" }
                    GradientStop { position: 1; color: "#E11D48" }
                }
                border.width: 1.5; border.color: "#FECDD3"
                Text {
                    id: talkTxt; anchors.centerIn: parent
                    text: "🎙  " + kids.talkLabel
                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                }
                KidsTapFeedback { onTapped: kids.openIntercomRequested(kids.talkTarget) }
                Accessible.role: Accessible.Button; Accessible.name: kids.talkLabel
            }

            // Clock + Date
            ColumnLayout {
                spacing: 0
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: ClockPreferences.formatTime(kids.nowTime, false)
                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true
                }
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: Qt.formatDate(kids.nowTime, "ddd, MMM d")
                    color: "#B4C9E4"; font.pixelSize: 12
                }
            }

            // Connectivity indicator
            Rectangle {
                width: 34; height: 34; radius: 17
                color: Qt.rgba(1, 1, 1, 0.08)
                Text {
                    anchors.centerIn: parent
                    text: (kids.core && kids.core.connected) ? "📶" : "⚠"
                    color: (kids.core && kids.core.connected) ? "#4ADE80" : "#FACC15"
                    font.pixelSize: 16
                }
            }

            // Protected Settings gear (Parent PIN required!)
            Rectangle {
                width: 42; height: 42; radius: 21
                color: Qt.rgba(0.14, 0.20, 0.36, 0.72); border.width: 1.5; border.color: Qt.rgba(0.75, 0.85, 1.0, 0.35)
                Text { anchors.centerIn: parent; text: "⚙"; color: "#FFFFFF"; font.pixelSize: 20 }
                KidsTapFeedback {
                    onTapped: { kids.pinError = ""; pinField.text = ""; kids.pinModalOpen = true }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Parent Settings"
            }
        }

        // CENTER AREA: Left Nav Rail + Dynamic Main Stage
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: kids.watchVideoFullscreen ? 0 : 16

            // Left Vertical Navigation Capsule (Home, Chat, My Stuff, Routines)
            Rectangle {
                visible: !kids.watchVideoFullscreen
                Layout.preferredWidth: 96
                Layout.alignment: Qt.AlignVCenter
                implicitHeight: 336
                radius: 26
                color: Qt.rgba(0.06, 0.09, 0.21, 0.78)
                border.width: 1.5; border.color: Qt.rgba(0.55, 0.75, 1.0, 0.32)

                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; spacing: 6
                    Repeater {
                        model: [
                            { key: "home", label: "Home", icon: "⌂" },
                            { key: "chat", label: "Chat", icon: "💬" },
                            { key: "mystuff", label: "My Stuff", icon: "☆" },
                            { key: "routines", label: "Routines", icon: "📅" }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool active: kids.activeView === modelData.key
                            Layout.fillWidth: true; Layout.fillHeight: true; radius: 18
                            color: active ? Qt.rgba(0.28, 0.42, 0.78, 0.75) : "transparent"
                            border.width: active ? 1.5 : 0; border.color: "#93C5FD"
                            ColumnLayout {
                                anchors.centerIn: parent; spacing: 2
                                Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; color: "#FFFFFF"; font.pixelSize: 22 }
                                Text { Layout.alignment: Qt.AlignHCenter; text: modelData.label; color: active ? "#FFFFFF" : "#C4D6EE"; font.pixelSize: 12; font.bold: active }
                            }
                            KidsTapFeedback { onTapped: kids.activeView = modelData.key }
                            Accessible.role: Accessible.Button; Accessible.name: modelData.label
                        }
                    }
                }
            }

            // RIGHT MAIN CONTENT STAGE
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                // ---- 1. HOME VIEW (Orb + Greeting Bubble + 2x5 Colorful Tiles) ----
                ColumnLayout {
                    anchors.fill: parent
                    visible: kids.activeView === "home"
                    spacing: 14

                    // Orb + Speech Greeting Bubble
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 8
                        Layout.topMargin: 4
                        spacing: 18

                        KidsOrb {
                            id: homeOrb
                            Layout.preferredWidth: Math.round(kids.height * 0.165)
                            Layout.preferredHeight: Layout.preferredWidth
                            stateName: kids.orbMode()
                            cosmeticTheme: (kids.core && kids.core.juniorChallenges && kids.core.juniorChallenges.equipped && kids.core.juniorChallenges.equipped.orb)
                                ? kids.core.juniorChallenges.equipped.orb.preview : null
                            KidsTapFeedback {
                                activeRadius: homeOrb.width / 2
                                pressedScale: 0.92
                                onTapped: {
                                    if (kids.voice) {
                                        if (kids.orbMode() === "speaking" || kids.voice.busy) kids.voice.cancel()
                                        else if (kids.voice.pushToTalk) kids.voice.pushToTalk()
                                    }
                                }
                            }
                        }

                        // Frosted Speech Bubble
                        Rectangle {
                            Layout.preferredWidth: Math.min(540, kids.width * 0.44)
                            implicitHeight: Math.round(kids.height * 0.125)
                            radius: 26
                            color: Qt.rgba(0.10, 0.16, 0.30, 0.78)
                            border.width: 1.8; border.color: Qt.rgba(0.62, 0.80, 1.0, 0.48)

                            ColumnLayout {
                                anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 20; anchors.topMargin: 14; anchors.bottomMargin: 14
                                spacing: 2
                                Text {
                                    text: "Hey " + kids.childName + "! ✨"
                                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: Math.round(kids.height * 0.036); font.bold: true
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: kids.voiceBanner.length > 0 ? kids.voiceBanner
                                        : kids.entertainmentLocked
                                            ? "Quiet time is active — Bedtime & " + kids.talkLabel + " are open!"
                                            : kids.greetingSub
                                    color: "#DCEBFF"; font.pixelSize: Math.round(kids.height * 0.022); elide: Text.ElideRight
                                }
                            }
                        }
                        Item { Layout.fillWidth: true }
                    }

                    // 2x5 Colorful Illustrated App Tiles (EXACT Reference Proportions & Arrangement)
                    GridLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.round(kids.height * 0.43)
                        Layout.maximumHeight: Math.round(kids.height * 0.46)
                        Layout.rightMargin: 48
                        columns: 5
                        rowSpacing: 16
                        columnSpacing: 16

                        Repeater {
                            model: [
                                { key: "games",      title: "Games",      c1: "#8B5CF6", c2: "#5B21B6", rim: "#C4B5FD" },
                                { key: "watch",      title: "Watch",      c1: "#3B82F6", c2: "#1D4ED8", rim: "#93C5FD" },
                                { key: "listen",     title: "Listen",     c1: "#EC4899", c2: "#9D174D", rim: "#F9A8D4" },
                                { key: "learn",      title: "Learn",      c1: "#22C55E", c2: "#15803D", rim: "#86EFAC" },
                                { key: "create",     title: "Create",     c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" },
                                { key: "explore",    title: "Explore",    c1: "#2563EB", c2: "#1E3A8A", rim: "#93C5FD" },
                                { key: "challenges", title: "Challenges", c1: "#CA8A04", c2: "#713F12", rim: "#FEF08A" },
                                { key: "bedtime",    title: "Bedtime",    c1: "#4F46E5", c2: "#1E1B4B", rim: "#A5B4FC" },
                                { key: "build",      title: "Build",      c1: "#7C3AED", c2: "#4C1D95", rim: "#DDD6FE" },
                                { key: "discover",   title: "Discover",   c1: "#0D9488", c2: "#115E59", rim: "#99F6E4" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool allowed: kids.enabledApps.indexOf(modelData.key) >= 0 && (!kids.entertainmentLocked || modelData.key === "bedtime")
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 112
                                radius: 24
                                opacity: allowed ? 1.0 : 0.36
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: modelData.c1 }
                                    GradientStop { position: 1.0; color: modelData.c2 }
                                }
                                border.width: 2
                                border.color: modelData.rim

                                // Glossy top highlight sheen
                                Rectangle {
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 4
                                    height: parent.height * 0.42; radius: 20
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.24) }
                                        GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
                                    }
                                }

                                ColumnLayout {
                                    anchors.centerIn: parent; spacing: 4
                                    KidsTileIcon {
                                        Layout.alignment: Qt.AlignHCenter
                                        width: Math.min(86, parent.parent.height * 0.56)
                                        height: width
                                        iconKey: modelData.key
                                    }
                                    Text {
                                        Layout.alignment: Qt.AlignHCenter
                                        text: modelData.title
                                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: Math.max(18, Math.round(kids.height * 0.025)); font.bold: true
                                    }
                                }
                                KidsTapFeedback {
                                    tapEnabled: allowed
                                    pressedScale: 0.93
                                    onTapped: kids.openAppTile(modelData)
                                }
                                Accessible.role: Accessible.Button; Accessible.name: modelData.title
                            }
                        }
                    }

                    // Breathing room at bottom so illustrated glowing tent & rocket shine cleanly
                    Item { Layout.fillHeight: true }
                }

                // ---- 2. CHAT VIEW (JUNIOR ASTRA Conversation) ----
                Rectangle {
                    anchors.fill: parent; visible: kids.activeView === "chat"; radius: 24
                    color: Qt.rgba(0.06, 0.10, 0.22, 0.84); border.width: 1.5; border.color: Qt.rgba(0.6, 0.8, 1.0, 0.35)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 18; spacing: 12
                        RowLayout {
                            Layout.fillWidth: true; spacing: 12
                            KidsOrb {
                                Layout.preferredWidth: 70; Layout.preferredHeight: 70
                                stateName: kids.orbMode()
                                cosmeticTheme: (kids.core && kids.core.juniorChallenges && kids.core.juniorChallenges.equipped && kids.core.juniorChallenges.equipped.orb)
                                    ? kids.core.juniorChallenges.equipped.orb.preview : null
                            }
                            ColumnLayout {
                                Text { text: "Chat with ASTRA"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true }
                                Text { text: "Safe JUNIOR voice & text companion for " + kids.childName; color: "#A9C4E4"; font.pixelSize: 14 }
                            }
                        }
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; radius: 18
                            color: Qt.rgba(1, 1, 1, 0.06)
                            Text {
                                anchors.fill: parent; anchors.margins: 18
                                text: {
                                    if (kids.voice && kids.voice.history && kids.voice.history.length > 0) {
                                        const last = kids.voice.history[kids.voice.history.length - 1]
                                        const reply = last.response || last.reply || last.text || ""
                                        if (reply) return reply
                                    }
                                    if (kids.voice && kids.voice.message) return kids.voice.message
                                    return "Hi " + kids.childName + "! Tap the mic below to ask me a question or ask for a bedtime story!"
                                }
                                color: "#FFFFFF"; font.pixelSize: 20; wrapMode: Text.WordWrap
                            }
                        }
                    }
                }

                // ---- 3. ROUTINES VIEW (Daily Kids Missions) ----
                Rectangle {
                    anchors.fill: parent; visible: kids.activeView === "routines"; radius: 24
                    color: Qt.rgba(0.06, 0.10, 0.22, 0.84); border.width: 1.5; border.color: Qt.rgba(0.6, 0.8, 1.0, 0.35)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 20; spacing: 14
                        Text { text: kids.childName + "'s Daily Missions"; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 26; font.bold: true }
                        ScrollView {
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                            contentWidth: availableWidth
                            GridLayout {
                                width: parent.width; columns: 2; rowSpacing: 12; columnSpacing: 12
                                Repeater {
                                    model: kids.profile.routines || []
                                    delegate: Rectangle {
                                        required property var modelData
                                        Layout.fillWidth: true; implicitHeight: 88; radius: 20
                                        color: modelData.done ? Qt.rgba(0.13, 0.55, 0.32, 0.85) : Qt.rgba(0.12, 0.18, 0.36, 0.85)
                                        border.width: 2; border.color: modelData.done ? "#86EFAC" : "#93C5FD"
                                        RowLayout {
                                            anchors.fill: parent; anchors.margins: 16; spacing: 14
                                            Text { text: modelData.done ? "✅" : "⭐"; font.pixelSize: 30 }
                                            Text { text: modelData.title || "Mission"; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true; Layout.fillWidth: true }
                                        }
                                        KidsTapFeedback { onTapped: if (kids.core) kids.core.toggleJuniorRoutine(modelData.id) }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---- 4. MY STUFF VIEW (Saved Drawings + Uploaded Songs, Stories & Movies) ----
                Rectangle {
                    anchors.fill: parent; visible: kids.activeView === "mystuff"; radius: 24
                    color: Qt.rgba(0.06, 0.10, 0.22, 0.84); border.width: 1.5; border.color: Qt.rgba(0.6, 0.8, 1.0, 0.35)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 20; spacing: 12
                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: kids.childName + "'s Saved Art & Media"
                                color: "#F9A8D4"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                            }
                            Item { Layout.fillWidth: true }
                            Rectangle {
                                implicitHeight: 38; implicitWidth: 148; radius: 19
                                color: "#F59E0B"; border.width: 1.5; border.color: "#FDE68A"
                                Text { anchors.centerIn: parent; text: "🎨 New Drawing"; color: "#111827"; font.bold: true; font.pixelSize: 13 }
                                KidsTapFeedback { onTapped: kids.activeView = "create" }
                            }
                        }
                        GridView {
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                            cellWidth: 240; cellHeight: 210
                            model: {
                                const combined = []
                                for (let a of (kids.artworks || [])) combined.push(Object.assign({ _itemKind: "art" }, a))
                                for (let s of (kids.allMedia || [])) combined.push(Object.assign({ _itemKind: "media" }, s))
                                return combined
                            }
                            delegate: Item {
                                required property var modelData
                                required property int index
                                width: 224; height: 194
                                readonly property bool isArt: modelData._itemKind === "art"
                                readonly property string mediaType: modelData.media_type || "bedtime"
                                readonly property string imgSrc: {
                                    const raw = isArt ? (modelData.image_url || "") : (modelData.cover_url || "")
                                    return (raw && kids.core && kids.core.juniorFullUrl) ? kids.core.juniorFullUrl(raw) : ""
                                }
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 20
                                    clip: true
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: isArt ? "#B45309" : (mediaType === "music" ? "#9D174D" : mediaType === "video" ? "#6D28D9" : "#4338CA") }
                                        GradientStop { position: 1.0; color: "#151A38" }
                                    }
                                    border.width: 2; border.color: isArt ? "#FDE68A" : (mediaType === "music" ? "#F9A8D4" : "#A5B4FC")
                                    Image {
                                        anchors.fill: parent; anchors.margins: 2
                                        visible: imgSrc.length > 0
                                        source: imgSrc
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                    }
                                    Rectangle {
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                        height: 82
                                        gradient: Gradient {
                                            GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                            GradientStop { position: 0.4; color: Qt.rgba(0.03, 0.05, 0.14, 0.85) }
                                            GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                                        }
                                    }
                                    ColumnLayout {
                                        anchors.fill: parent; anchors.margins: 12; spacing: 4
                                        Text {
                                            visible: imgSrc.length === 0
                                            text: isArt ? "🎨" : (mediaType === "music" ? "🎵" : mediaType === "video" ? "🎬" : "📖")
                                            font.pixelSize: 42; Layout.alignment: Qt.AlignHCenter
                                        }
                                        Item { Layout.fillHeight: true }
                                        Text {
                                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                                            text: modelData.title || (isArt ? "My Drawing" : "Media")
                                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                                            wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                        }
                                        Text {
                                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                                            text: isArt ? "🎨 Saved Drawing"
                                                : (mediaType === "music" ? "🎵 Song — Tap to Listen"
                                                   : mediaType === "video" ? "🎬 Movie — Tap to Watch"
                                                   : "📖 Bedtime Story")
                                            color: isArt ? "#FDE68A" : "#CBD5F5"; font.pixelSize: 11; elide: Text.ElideRight; maximumLineCount: 1
                                        }
                                    }
                                    KidsTapFeedback {
                                        pressedScale: 0.94
                                        onTapped: {
                                            if (isArt) kids.viewingArtwork = modelData
                                            else kids.openStoryInBedtime(modelData)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---- 4B. DEDICATED LISTEN MUSIC & AUDIO PLAYER VIEW ----
                KidsListenScreen {
                    id: listenScreen
                    anchors.fill: parent
                    visible: kids.activeView === "listen"
                    core: kids.core
                    musicItems: kids.musicItems
                    bedtimeStories: kids.stories
                    onBackRequested: kids.activeView = "home"
                    onPlaybackStarted: {
                        bedtimeScreen.stopAudio()
                        watchScreen.stopVideo()
                    }
                }

                // ---- 5. WATCH VIEW (In-Window Signed-In YouTube + Approved Plex + Uploaded Movies) ----
                KidsWatchScreen {
                    id: watchScreen
                    anchors.fill: parent
                    visible: kids.activeView === "watch"
                    core: kids.core
                    profile: kids.profile
                    approvedPlex: kids.approvedPlex
                    uploadedVideos: kids.videoItems
                    overlayBlocking: kids.overlayBlocking || kids.pinModalOpen || Boolean(kids.viewingArtwork) || !kids.visible
                    onBackRequested: kids.activeView = "home"
                    onOpenPlexItemRequested: item => {
                        listenScreen.stopAudio()
                        bedtimeScreen.stopAudio()
                        kids.openPlexItemRequested(item)
                    }
                    onVideoPlaybackStarted: {
                        listenScreen.stopAudio()
                        bedtimeScreen.stopAudio()
                    }
                }

                // ---- 5B. GAMES ARCADE VIEW (5 Native 60fps Touch Games) ----
                KidsGamesScreen {
                    core: kids.core
                    anchors.fill: parent
                    visible: kids.activeView === "games"
                    onBackRequested: kids.activeView = "home"
                }

                // ---- 5C. CREATE ART STUDIO VIEW (Finger-Paint, Glow, Stamps & Coloring Book) ----
                KidsCreateScreen {
                    anchors.fill: parent
                    visible: kids.activeView === "create"
                    core: kids.core
                    onBackRequested: kids.activeView = "home"
                }

                // ---- 5D. LEARN STUDIO VIEW (ABC Phonics, Math, Shapes & Word Builder) ----
                KidsLearnScreen {
                    anchors.fill: parent
                    visible: kids.activeView === "learn"
                    core: kids.core
                    voice: kids.voice
                    onBackRequested: kids.activeView = "home"
                }

                // ---- 5E. BUILD WORKSHOPS VIEW (Blocks, Rocket Workshop & Supercar Garage) ----
                KidsBuildScreen {
                    anchors.fill: parent
                    visible: kids.activeView === "build"
                    core: kids.core
                    onBackRequested: kids.activeView = "home"
                }

                KidsExploreScreen {
                    id: fieldGuide
                    anchors.fill: parent
                    visible: kids.activeView === "explore" && !kids.entertainmentLocked && kids.enabledApps.includes("explore")
                    core: kids.core
                    childName: kids.childName
                    onBackRequested: kids.activeView = "home"
                }
                // ---- 5F. DISCOVER DECK VIEW (Living Solar System, NASA Space, Dinos & Animals) ----
                KidsDiscoverScreen {
                    anchors.fill: parent
                    visible: kids.activeView === "discover"
                    core: kids.core
                    voice: kids.voice
                    onBackRequested: kids.activeView = "home"
                }

                // ---- 5G. CHALLENGES ADVENTURE BOARD (Real-World Quests, Achievements & Rewards) ----
                KidsChallengesScreen {
                    id: challengesScreen
                    anchors.fill: parent
                    visible: kids.activeView === "challenges"
                    core: kids.core
                    voice: kids.voice
                    onBackRequested: kids.activeView = "home"
                }

                // ---- 6. POLISHED COMING-SOON PLACEHOLDER VIEW ----
                Rectangle {
                    anchors.fill: parent; visible: kids.activeView === "placeholder"; radius: 24
                    color: Qt.rgba(0.06, 0.10, 0.24, 0.86); border.width: 2; border.color: Qt.rgba(0.65, 0.85, 1.0, 0.40)
                    ColumnLayout {
                        anchors.centerIn: parent; spacing: 14
                        KidsTileIcon { Layout.alignment: Qt.AlignHCenter; width: 96; height: 96; iconKey: kids.placeholderKey || "games" }
                        Text { Layout.alignment: Qt.AlignHCenter; text: kids.placeholderTitle; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 34; font.bold: true }
                        Text { Layout.alignment: Qt.AlignHCenter; text: "Coming Soon to ASTRA-KIDS!"; color: "#FDE68A"; font.pixelSize: 20; font.bold: true }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter; implicitWidth: 168; implicitHeight: 48; radius: 24; color: "#38BDF8"
                            Text { anchors.centerIn: parent; text: "Back to Home"; color: "#06101F"; font.bold: true; font.pixelSize: 17 }
                            KidsTapFeedback { onTapped: kids.activeView = "home" }
                        }
                    }
                }
            }
        }

        // BOTTOM VOICE INTERACTION BAR + KEYBOARD BUTTON (Matching Reference Image)
        RowLayout {
            visible: !kids.watchVideoFullscreen
            Layout.fillWidth: true
            Layout.leftMargin: 120; Layout.rightMargin: 100
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 52
                radius: 26
                color: Qt.rgba(0.06, 0.11, 0.22, 0.82)
                border.width: 2
                border.color: kids.orbMode() === "listening" ? "#4ADE80" : Qt.rgba(0.56, 0.82, 1.0, 0.65)

                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; spacing: 12
                    Text {
                        text: kids.orbMode() === "speaking" ? "⏹" : "🎙"
                        font.pixelSize: 22
                        MouseArea {
                            anchors.fill: parent
                            onClicked: if (kids.voice) { if (kids.orbMode() === "speaking" || kids.voice.busy) kids.voice.cancel(); else if (kids.voice.pushToTalk) kids.voice.pushToTalk() }
                        }
                    }
                    TextField {
                        id: askInput
                        Layout.fillWidth: true
                        background: null
                        color: "#FFFFFF"
                        placeholderText: "Ask ASTRA anything..."
                        placeholderTextColor: "#9AB4D6"
                        font.pixelSize: 18
                        onAccepted: {
                            const txt = text.trim()
                            if (!txt) return
                            if (kids.core) kids.core.checkJuniorVoiceCommand(txt)
                            if (kids.voice && kids.voice.sendText) kids.voice.sendText(txt)
                            text = ""
                        }
                    }
                }
            }

            Rectangle {
                implicitWidth: 56; implicitHeight: 46; radius: 14
                color: Qt.rgba(0.08, 0.14, 0.28, 0.84); border.width: 1.5; border.color: Qt.rgba(0.56, 0.82, 1.0, 0.55)
                Text { anchors.centerIn: parent; text: "⌨"; color: "#E2F1FF"; font.pixelSize: 22 }
                KidsTapFeedback { onTapped: askInput.forceActiveFocus() }
                Accessible.role: Accessible.Button; Accessible.name: "Type to ASTRA"
            }
        }
    }

    // ==================== DEDICATED BEDTIME EXPERIENCE ====================
    KidsBedtimeScreen {
        id: bedtimeScreen
        anchors.fill: parent
        visible: kids.activeView === "bedtime"
        core: kids.core
        stories: kids.stories
        calmingSounds: kids.calmingSounds
        profile: kids.profile
        talkLabel: kids.talkLabel
        onBackRequested: kids.activeView = "home"
        onTalkToDadRequested: kids.openIntercomRequested(kids.talkTarget)
    }

    // ==================== SAVED ARTWORK FULL VIEWER ====================
    Rectangle {
        anchors.fill: parent
        visible: Boolean(kids.viewingArtwork)
        color: Qt.rgba(0.02, 0.04, 0.10, 0.90)
        z: 48
        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width - 80, 960)
            height: Math.min(parent.height - 70, 660)
            radius: 26
            color: "#0F172A"; border.width: 2.5; border.color: "#FDE68A"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 18; spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: kids.viewingArtwork ? ("🎨 " + kids.viewingArtwork.title) : ""
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true
                        Layout.fillWidth: true; elide: Text.ElideRight
                    }
                    Rectangle {
                        implicitHeight: 42; implicitWidth: 112; radius: 21; color: "#3B82F6"
                        Text { anchors.centerIn: parent; text: "✕ Close"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                        KidsTapFeedback { onTapped: kids.viewingArtwork = null }
                    }
                }
                Image {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    fillMode: Image.PreserveAspectFit
                    source: (kids.viewingArtwork && kids.viewingArtwork.image_url && kids.core && kids.core.juniorFullUrl)
                        ? kids.core.juniorFullUrl(kids.viewingArtwork.image_url) : ""
                }
            }
        }
    }

    // ==================== PROTECTED PARENT PIN MODAL ====================
    Rectangle {
        anchors.fill: parent
        visible: kids.pinModalOpen
        color: Qt.rgba(0, 0, 0, 0.78)
        z: 50
        Rectangle {
            anchors.centerIn: parent; width: 340; height: 250; radius: 22
            color: "#0F172A"; border.width: 2; border.color: "#38BDF8"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 12
                Text { text: "Parent Settings Access"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Text { text: "Enter Parent PIN to access Settings or leave Kids Mode."; color: "#94A3B8"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                TextField {
                    id: pinField; Layout.fillWidth: true; echoMode: TextInput.Password; inputMethodHints: Qt.ImhDigitsOnly
                    placeholderText: "Parent PIN"; color: "#FFFFFF"
                    background: Rectangle { radius: 10; color: "#1E293B"; border.color: "#475569" }
                }
                Text { visible: kids.pinError.length > 0; text: kids.pinError; color: "#FB7185"; font.pixelSize: 13 }
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Button { text: "Cancel"; Layout.fillWidth: true; onClicked: kids.pinModalOpen = false }
                    Button { text: "Unlock"; Layout.fillWidth: true; onClicked: if (kids.core) kids.core.verifyJuniorPin(pinField.text) }
                }
            }
        }
    }
}
