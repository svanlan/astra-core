import QtQuick
import QtQuick.Layouts
import Astra

DashboardWidget {
    id: tile
    heading: "CINEMA"
    readonly property var resume: core.continueWatching || ({})
    readonly property var entry: resume.item
    readonly property string artwork: entry?.artwork_url || ""
    readonly property real progress: entry ? entry.position / entry.duration : 0
    property bool shortCard: false
    property string thumbnail: ""

    function openCard() {
        if (entry) core.cinemaResumeRequested(entry)
        else navigate("cinema")
    }
    function refresh() { if (visible && core.refreshContinueWatching) core.refreshContinueWatching() }
    Component.onCompleted: refresh()
    onVisibleChanged: refresh()
    onArtworkChanged: {
        thumbnail = ""
        if (artwork) core.fetchCinemaArtwork(artwork)
    }
    Connections {
        target: tile.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { tile.refresh() }
        function onCinemaArtworkReady(path, url) { if (path === tile.artwork) tile.thumbnail = url }
    }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: entry ? "Resume " + entry.name : "Open Cinema"
    Accessible.onPressAction: openCard()
    Keys.onReturnPressed: openCard()
    Keys.onSpacePressed: openCard()
    TapHandler { onTapped: tile.openCard() }

    TerminalText { visible: !tile.shortCard; text: tile.entry ? "Continue Watching" : "Plex Library"; color: Theme.muted }
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 12
        Image {
            visible: source.toString() !== ""
            Layout.preferredWidth: tile.width * 0.29
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            source: tile.thumbnail
            fillMode: Image.PreserveAspectFit
            cache: true
        }
        ColumnLayout {
            Layout.fillWidth: true
            TerminalText {
                Layout.fillWidth: true
                text: tile.entry?.name || (tile.resume.status === "connected" ? "Browse Movies & TV"
                    : tile.resume.status === "unavailable" || !tile.core.connected ? "Plex unavailable" : "Checking Plex…")
                wrapMode: Text.Wrap
                maximumLineCount: tile.shortCard ? 2 : 4
                elide: Text.ElideRight
                font.pixelSize: tile.shortCard ? 17 : 20
            }
            Rectangle {
                visible: !!tile.entry
                Layout.fillWidth: true
                Layout.preferredHeight: 4
                radius: 2
                color: Theme.controlBorder
                Rectangle { width: parent.width * tile.progress; height: parent.height; radius: 2; color: Theme.accent }
            }
            TerminalText { visible: !!tile.entry; text: Math.round(tile.progress * 100) + "% watched"; micro: tile.shortCard; color: Theme.muted }
        }
        Glyph { name: "arrow"; Layout.preferredWidth: 22; Layout.preferredHeight: 22; ink: Theme.text }
    }
}
