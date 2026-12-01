pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore as Core
import Astra

ScreenPage {
    id: screen
    heading: ""
    description: ""
    signal quickHideRequested()
    readonly property var core: VoiceController.core
    property string feedback: ""
    property string activeFilter: "all" // "all" | "favorites" | "video" | "cams"
    property bool revealed: !adultPrefs.veilByDefault
    property bool moodActive: false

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

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.small

        StatusTag {
            text: "ADULT · " + screen.filteredSites.length + " SITES"
            indicator: Theme.accent
        }

        Item { Layout.fillWidth: true }

        TerminalButton {
            text: "Random Pick"
            glyphName: "play"
            enabled: screen.filteredSites.length > 0 && screen.revealed
            onClicked: screen.launchRandom()
        }

        TerminalButton {
            text: screen.moodActive ? "Mood On" : "Mood"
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

        TerminalButton {
            text: "Quick Hide"
            primary: true
            onClicked: {
                screen.revealed = !adultPrefs.veilByDefault
                screen.quickHideRequested()
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.small
        visible: screen.revealed

        TerminalButton { text: "All"; selected: screen.activeFilter === "all"; onClicked: screen.activeFilter = "all" }
        TerminalButton { text: "Favorites"; selected: screen.activeFilter === "favorites"; onClicked: screen.activeFilter = "favorites" }
        TerminalButton { text: "Video"; selected: screen.activeFilter === "video"; onClicked: screen.activeFilter = "video" }
        TerminalButton { text: "Cams"; selected: screen.activeFilter === "cams"; onClicked: screen.activeFilter = "cams" }

        TerminalField {
            id: searchField
            Layout.fillWidth: true
            placeholderText: "Filter sites…"
            Accessible.name: "Filter adult websites"
        }
    }

    TerminalText {
        Layout.fillWidth: true
        visible: !!screen.feedback || (!screen.allSites.length && screen.revealed)
        text: screen.feedback || "No websites are enabled."
        color: screen.feedback ? Theme.cyan : Theme.muted
        micro: true
        wrapMode: Text.Wrap
    }

    Panel {
        Layout.fillWidth: true
        Layout.preferredHeight: 220
        visible: !screen.revealed
        padding: 24

        ColumnLayout {
            anchors.centerIn: parent
            spacing: Theme.gap
            TerminalText {
                Layout.alignment: Qt.AlignHCenter
                text: "Privacy Veil Active"
                font.family: Theme.display
                font.pixelSize: Theme.title
            }
            TerminalText {
                Layout.alignment: Qt.AlignHCenter
                text: "Bookmarks are hidden until revealed."
                color: Theme.muted
                micro: true
            }
            TerminalButton {
                Layout.alignment: Qt.AlignHCenter
                text: "Tap to Reveal"
                primary: true
                onClicked: screen.revealed = true
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        visible: screen.revealed
        columns: screen.width >= 960 ? 3 : screen.width >= 560 ? 2 : 1
        columnSpacing: Theme.gap
        rowSpacing: Theme.gap

        Repeater {
            model: screen.filteredSites
            delegate: Panel {
                id: card
                required property var modelData
                readonly property bool fav: screen.isFavorite(modelData.id)
                highlighted: fav
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                padding: 12

                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.small

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.gap

                        Rectangle {
                            Layout.preferredWidth: 42
                            Layout.preferredHeight: 42
                            radius: 6
                            color: Theme.surface
                            border.color: card.fav ? Theme.accentEdge : Theme.border

                            TerminalText {
                                anchors.centerIn: parent
                                text: screen.siteMonogram(card.modelData.name)
                                font.family: Theme.display
                                font.weight: Font.SemiBold
                                color: card.fav ? Theme.accent : Theme.cyan
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            spacing: 1
                            TerminalText {
                                Layout.fillWidth: true
                                text: card.modelData.name
                                font.family: Theme.display
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                            TerminalText {
                                Layout.fillWidth: true
                                text: screen.siteDomain(card.modelData.url)
                                color: Theme.muted
                                micro: true
                                elide: Text.ElideRight
                            }
                        }

                        AbstractButton {
                            implicitWidth: 34
                            implicitHeight: 34
                            Accessible.name: (card.fav ? "Remove favorite " : "Favorite ") + card.modelData.name
                            onClicked: screen.toggleFavorite(card.modelData.id)
                            Glyph {
                                anchors.centerIn: parent
                                width: 16
                                height: 16
                                name: "favorite"
                                ink: card.fav ? Theme.accent : Theme.muted
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalButton {
                            Layout.fillWidth: true
                            text: "Open"
                            primary: true
                            onClicked: { screen.feedback = ""; screen.core.openAdultSite(card.modelData.id) }
                        }
                        TerminalButton {
                            text: "Browser"
                            subtle: true
                            Accessible.name: "Open " + card.modelData.name + " in the external browser"
                            onClicked: { screen.feedback = ""; screen.core.openAdultSite(card.modelData.id, true) }
                        }
                    }
                }
            }
        }
    }
}
