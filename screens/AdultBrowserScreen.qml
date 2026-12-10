pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

// PROJECT HORIZON — Private Adult Media Lounge
// Atmospheric midnight-crimson aesthetic, instant privacy veil, mood lighting & rich site cards.
Item {
    id: screen
    signal quickHideRequested()
    readonly property var core: VoiceController.core
    property string feedback: ""
    property string activeFilter: "all" // "all" | "favorites" | "video" | "cams"
    property bool revealed: !adultPrefs.veilByDefault
    property bool moodActive: false
    readonly property color loungeAccent: "#E05A88"
    readonly property color loungeGold: Theme.champagne

    Core.Settings {
        id: adultPrefs
        category: "AdultPrefs"
        property string favoritesJson: "[]"
        property bool veilByDefault: false
    }

    readonly property var favoriteIds: {
        try {
            const parsed = JSON.parse(adultPrefs.favoritesJson || "[]")
            return Array.isArray(parsed) ? parsed : []
        } catch (e) {
            return []
        }
    }

    function isFavorite(id) {
        return favoriteIds.indexOf(id) >= 0
    }

    function toggleFavorite(id) {
        const next = favoriteIds.slice()
        const idx = next.indexOf(id)
        if (idx >= 0) next.splice(idx, 1)
        else next.push(id)
        adultPrefs.favoritesJson = JSON.stringify(next)
    }

    function siteCategory(site) {
        const text = ((site.name || "") + " " + (site.url || "")).toLowerCase()
        if (text.indexOf("cam") >= 0 || text.indexOf("live") >= 0 || text.indexOf("strip") >= 0)
            return "cams"
        return "video"
    }

    function siteMonogram(name) {
        const words = String(name || "A").trim().split(/\s+/).filter(Boolean)
        if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase()
        return String(name || "A").trim().slice(0, 2).toUpperCase()
    }

    function siteDomain(url) {
        return String(url || "").replace(/^https?:\/\/(www\.)?/i, "").replace(/\/.*$/, "")
    }

    readonly property var allSites: core.adultSites || []
    readonly property var filteredSites: {
        const q = searchField.text.trim().toLowerCase()
        const list = allSites.filter(site => {
            if (activeFilter === "favorites" && !isFavorite(site.id)) return false
            if (activeFilter === "cams" && siteCategory(site) !== "cams") return false
            if (activeFilter === "video" && siteCategory(site) !== "video") return false
            if (q && (site.name || "").toLowerCase().indexOf(q) < 0 && (site.url || "").toLowerCase().indexOf(q) < 0)
                return false
            return true
        })
        return list.slice().sort((a, b) => {
            const fa = isFavorite(a.id) ? 0 : 1
            const fb = isFavorite(b.id) ? 0 : 1
            if (fa !== fb) return fa - fb
            return String(a.name || "").localeCompare(String(b.name || ""))
        })
    }

    function launchRandom() {
        const favPool = filteredSites.filter(s => isFavorite(s.id))
        const pool = favPool.length ? favPool : filteredSites
        if (!pool.length) return
        const pick = pool[Math.floor(Math.random() * pool.length)]
        feedback = ""
        core.openAdultSite(pick.id)
    }

    function toggleMoodLighting() {
        const areas = core.home?.areas || []
        if (!areas.length || core.home?.status !== "connected") {
            feedback = "Home lighting is not connected."
            return
        }
        const terminalRoom = (DashboardRegistry.settings(core.terminalId || "local").room || "").toLowerCase()
        const targetArea = areas.find(a => (a.name || "").toLowerCase() === terminalRoom) || areas[0]
        const target = targetArea.id ? { area: targetArea.id }
            : { entities: (targetArea.lights || []).filter(l => l.available).map(l => l.entity_id) }
        if (!moodActive) {
            core.changeLights(target, { action: "color", color: "red" })
            core.changeLights(target, { action: "brightness", brightness: 20 })
            moodActive = true
            feedback = "Mood lighting set in " + targetArea.name + "."
        } else {
            core.changeLights(target, { action: "temperature", white_tone: "warm white" })
            core.changeLights(target, { action: "brightness", brightness: 65 })
            moodActive = false
            feedback = "Restored lighting in " + targetArea.name + "."
        }
    }

    Component.onCompleted: {
        revealed = !adultPrefs.veilByDefault
        if (core.connected) core.refreshHome()
    }
    onVisibleChanged: if (visible) revealed = !adultPrefs.veilByDefault

    Connections {
        target: screen.core
        function onAdultBrowserError(message) { screen.feedback = message }
    }

    // Atmospheric velvet-obsidian & crimson-violet backdrop
    Canvas {
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return
            const bg = ctx.createLinearGradient(0, 0, w, h)
            bg.addColorStop(0.0, "#08060D")
            bg.addColorStop(0.55, "#110918")
            bg.addColorStop(1.0, "#090610")
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            const g1 = ctx.createRadialGradient(w * 0.18, h * 0.14, 10, w * 0.18, h * 0.14, Math.min(w, h) * 0.6)
            g1.addColorStop(0.0, "rgba(224,90,136,0.16)")
            g1.addColorStop(1.0, "rgba(8,6,13,0.0)")
            ctx.fillStyle = g1
            ctx.fillRect(0, 0, w, h)

            const g2 = ctx.createRadialGradient(w * 0.86, h * 0.84, 10, w * 0.86, h * 0.84, Math.min(w, h) * 0.5)
            g2.addColorStop(0.0, "rgba(168,120,245,0.12)")
            g2.addColorStop(1.0, "rgba(8,6,13,0.0)")
            ctx.fillStyle = g2
            ctx.fillRect(0, 0, w, h)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 28; anchors.rightMargin: 28
        anchors.topMargin: 18; anchors.bottomMargin: 16
        spacing: 16

        // Editorial Private Lounge Header + Action Controls
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                spacing: 1
                RowLayout {
                    spacing: 10
                    TerminalText {
                        text: "PRIVATE LOUNGE"
                        font.family: Theme.display
                        font.pixelSize: 24
                        font.weight: Font.Light
                        font.letterSpacing: 3.0
                    }
                    Rectangle {
                        height: 24; implicitWidth: cntLbl.implicitWidth + 18; radius: 12
                        color: Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.18)
                        border.width: 1; border.color: Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.45)
                        TerminalText {
                            id: cntLbl; anchors.centerIn: parent
                            text: screen.filteredSites.length + " SITES"
                            font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.0
                            color: screen.loungeAccent
                        }
                    }
                }
                TerminalText {
                    text: "Authorized Adult Mode · Instant privacy veil & room mood control"
                    font.pixelSize: 12; color: Theme.muted
                }
            }

            Item { Layout.fillWidth: true }

            TerminalButton {
                text: "Random Pick"
                glyphName: "play"
                enabled: screen.filteredSites.length > 0 && screen.revealed
                onClicked: screen.launchRandom()
            }

            TerminalButton {
                text: screen.moodActive ? "Mood On" : "Mood Lights"
                glyphName: "light"
                selected: screen.moodActive
                enabled: screen.core.connected
                onClicked: screen.toggleMoodLighting()
            }

            TerminalButton {
                text: adultPrefs.veilByDefault ? "Veil On" : "Veil"
                selected: adultPrefs.veilByDefault
                onClicked: {
                    adultPrefs.veilByDefault = !adultPrefs.veilByDefault
                    screen.revealed = !adultPrefs.veilByDefault
                }
            }

            Rectangle {
                height: 40; implicitWidth: 116; radius: 20
                color: hideTap.pressed ? "#C83E6B" : screen.loungeAccent
                TerminalText { anchors.centerIn: parent; text: "Quick Hide"; font.pixelSize: 13; font.weight: Font.DemiBold; color: "#090610" }
                MouseArea {
                    id: hideTap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        screen.revealed = !adultPrefs.veilByDefault
                        screen.quickHideRequested()
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Quick hide private lounge"
            }
        }

        // Sleek Filter Pills + Search Bar
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            visible: screen.revealed

            Repeater {
                model: [
                    { key: "all", label: "All" },
                    { key: "favorites", label: "Favorites" },
                    { key: "video", label: "Video" },
                    { key: "cams", label: "Live Cams" }
                ]
                delegate: Rectangle {
                    id: fPill
                    required property var modelData
                    readonly property bool active: screen.activeFilter === modelData.key
                    height: 36; implicitWidth: fLbl.implicitWidth + 28; radius: 18
                    color: active ? Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.22) : Qt.rgba(1, 1, 1, 0.04)
                    border.width: 1; border.color: active ? screen.loungeAccent : Qt.rgba(1, 1, 1, 0.10)
                    TerminalText {
                        id: fLbl; anchors.centerIn: parent
                        text: fPill.modelData.label
                        font.pixelSize: 13; font.weight: fPill.active ? Font.DemiBold : Font.Normal
                        color: fPill.active ? screen.loungeAccent : Theme.titanium
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: screen.activeFilter = fPill.modelData.key }
                }
            }

            Item { Layout.preferredWidth: 8 }

            TerminalField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: "Search private bookmarks…"
                Accessible.name: "Filter adult websites"
            }
        }

        TerminalText {
            Layout.fillWidth: true
            visible: !!screen.feedback || (!screen.allSites.length && screen.revealed)
            text: screen.feedback || "No websites are enabled. Configure sites in NEXUS."
            color: screen.feedback ? screen.loungeGold : Theme.muted
            font.pixelSize: 13
            wrapMode: Text.Wrap
        }

        // Privacy Veil Curtain
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !screen.revealed
            radius: 22
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1
            border.color: Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.28)

            ColumnLayout {
                anchors.centerIn: parent
                spacing: 14
                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    width: 68; height: 68; radius: 34
                    color: Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.14)
                    border.width: 1.5; border.color: screen.loungeAccent
                    Glyph { anchors.centerIn: parent; width: 28; height: 28; name: "media"; ink: screen.loungeAccent }
                }
                TerminalText {
                    Layout.alignment: Qt.AlignHCenter
                    text: "PRIVACY VEIL ACTIVE"
                    font.family: Theme.display; font.pixelSize: 24; font.letterSpacing: 2.4
                }
                TerminalText {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Bookmarks are concealed until you choose to reveal them."
                    color: Theme.muted; font.pixelSize: 14
                }
                TerminalButton {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: 6
                    text: "Reveal Lounge"
                    primary: true
                    onClicked: screen.revealed = true
                }
            }
        }

        // Rich Scrollable Site Cards Grid
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: screen.revealed
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            GridLayout {
                width: parent.width
                columns: screen.width >= 960 ? 3 : screen.width >= 560 ? 2 : 1
                columnSpacing: 16
                rowSpacing: 16

                Repeater {
                    model: screen.filteredSites
                    delegate: Rectangle {
                        id: card
                        required property var modelData
                        readonly property bool fav: screen.isFavorite(modelData.id)
                        readonly property string cat: screen.siteCategory(modelData)
                        Layout.fillWidth: true
                        Layout.preferredHeight: 142
                        radius: 18
                        clip: true
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: card.fav ? Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.12) : Qt.rgba(1, 1, 1, 0.04) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.02) }
                        }
                        border.width: card.fav ? 1.5 : 1
                        border.color: card.fav ? Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.55) : Qt.rgba(1, 1, 1, 0.10)

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 12

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12

                                // Glowing Monogram Crest
                                Rectangle {
                                    Layout.preferredWidth: 48; Layout.preferredHeight: 48; radius: 14
                                    color: card.fav ? Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.22) : Qt.rgba(1, 1, 1, 0.06)
                                    border.width: 1
                                    border.color: card.fav ? screen.loungeAccent : Qt.rgba(1, 1, 1, 0.16)
                                    TerminalText {
                                        anchors.centerIn: parent
                                        text: screen.siteMonogram(card.modelData.name)
                                        font.family: Theme.display; font.pixelSize: 18; font.weight: Font.Bold
                                        color: card.fav ? screen.loungeAccent : Theme.text
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 3
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        TerminalText {
                                            Layout.fillWidth: true
                                            text: card.modelData.name
                                            font.family: Theme.display; font.pixelSize: 18; font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        Rectangle {
                                            height: 18; implicitWidth: catBadge.implicitWidth + 10; radius: 9
                                            color: card.cat === "cams" ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.16) : Qt.rgba(1, 1, 1, 0.07)
                                            TerminalText {
                                                id: catBadge; anchors.centerIn: parent
                                                text: card.cat === "cams" ? "LIVE CAM" : "VIDEO"
                                                font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.8
                                                color: card.cat === "cams" ? Theme.cyan : Theme.titanium
                                            }
                                        }
                                        TerminalText {
                                            Layout.fillWidth: true
                                            text: screen.siteDomain(card.modelData.url)
                                            color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight
                                        }
                                    }
                                }

                                // Favorite toggle
                                Rectangle {
                                    width: 36; height: 36; radius: 18
                                    color: card.fav ? Qt.rgba(screen.loungeAccent.r, screen.loungeAccent.g, screen.loungeAccent.b, 0.18) : "transparent"
                                    Glyph {
                                        anchors.centerIn: parent; width: 17; height: 17
                                        name: "favorite"
                                        ink: card.fav ? screen.loungeAccent : Theme.muted
                                    }
                                    MouseArea {
                                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        onClicked: screen.toggleFavorite(card.modelData.id)
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: (card.fav ? "Remove favorite " : "Favorite ") + card.modelData.name
                                }
                            }

                            Item { Layout.fillHeight: true }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                TerminalButton {
                                    Layout.fillWidth: true
                                    implicitHeight: 38
                                    text: "Launch"
                                    primary: true
                                    onClicked: { screen.feedback = ""; screen.core.openAdultSite(card.modelData.id) }
                                }
                                TerminalButton {
                                    implicitHeight: 38
                                    text: "Browser"
                                    subtle: true
                                    Accessible.name: "Open " + card.modelData.name + " in external browser"
                                    onClicked: { screen.feedback = ""; screen.core.openAdultSite(card.modelData.id, true) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
