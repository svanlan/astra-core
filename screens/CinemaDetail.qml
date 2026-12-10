pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

ListView {
    id: detail
    required property var core
    property var entry: null
    property var entries: []
    property var seasons: []
    property var suggestedEpisode: null
    signal openRequested(var item)
    signal seasonRequested(var item)
    signal playRequested(var item, bool fromBeginning)
    signal shuffleRequested(var show)
    readonly property bool playable: ["movie", "episode"].includes(entry?.type)
    readonly property bool unfinished: !!entry?.position && entry.position < entry.duration
    readonly property var seasonOptions: entry?.type === "show" ? entries.filter(item => item.type === "season") : seasons
    readonly property var nextEpisode: entry?.next_episode || suggestedEpisode || (entry?.type === "show" ? entries.find(item => item.type === "episode" && !item.watched) : null)

    function runtime(duration) {
        if (!duration) return ""
        const minutes = Math.round(duration / 60000)
        return minutes < 60 ? minutes + " min" : Math.floor(minutes / 60) + " hr " + (minutes % 60) + " min"
    }
    function watchStatus(item) {
        if (item.position > 0 && item.position < item.duration)
            return Math.round(item.position / item.duration * 100) + "% watched"
        return item.watched ? "Watched" : "Unwatched"
    }

    clip: true
    spacing: 8
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar {}
    model: entries.filter(item => item.type === "episode")
    cacheBuffer: 144
    reuseItems: true
    header: ColumnLayout {
        width: detail.width - 10
        spacing: 18

        Rectangle {
            id: hero
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(300, Math.min(width * 0.32, 422))
            radius: 18
            clip: true
            color: "#060B12"
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)
            opacity: 0
            NumberAnimation on opacity { id: reveal; to: 1; duration: Theme.transition; running: true }
            Connections {
                target: detail
                function onEntryChanged() {
                    if (detail.entry?.id !== hero.lastId) {
                        hero.lastId = detail.entry?.id || ""
                        hero.opacity = 0
                        reveal.restart()
                    }
                }
            }
            property string lastId: ""
            DetailArtwork {
                anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
                width: parent.width * 0.76
                path: detail.entry?.backdrop_url || detail.entry?.artwork_url || ""
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#060B0E" }
                    GradientStop { position: 0.44; color: "#F00A1013" }
                    GradientStop { position: 0.82; color: "#5810191D" }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0.55; color: "transparent" }
                    GradientStop { position: 1; color: "#EB050809" }
                }
            }
            ColumnLayout {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: Math.max(20, hero.width * 0.035)
                width: Math.min(hero.width - 44, Math.max(hero.width * 0.69, 530))
                spacing: 10
                TerminalText {
                    Layout.fillWidth: true
                    text: detail.entry?.name || ""
                    font.pixelSize: Math.max(35, Math.min(58, hero.width * 0.05))
                    font.weight: Font.DemiBold
                    maximumLineCount: 2
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                }
                TerminalText {
                    Layout.fillWidth: true
                    readonly property var item: detail.entry || ({})
                    text: [item.year, detail.runtime(item.duration), item.content_rating,
                           item.type === "episode" && item.episode != null ? "Episode " + item.episode : "",
                           item.episode_count != null ? item.episode_count + " episodes" : "",
                           item.watched_count != null ? item.watched_count + " watched" : ""].filter(Boolean).join("   ·   ")
                    visible: !!text
                    color: Theme.cyan
                    wrapMode: Text.Wrap
                }
                TerminalText {
                    Layout.fillWidth: true
                    visible: detail.playable
                    color: Theme.accent
                    text: detail.entry ? detail.watchStatus(detail.entry) : ""
                }
                Flow {
                    Layout.fillWidth: true; spacing: 8
                    TerminalButton {
                        visible: detail.playable
                        primary: true; glyphName: "play"
                        text: detail.unfinished ? "Resume" : "Play"
                        onClicked: detail.playRequested(detail.entry, false)
                    }
                    TerminalButton {
                        visible: detail.playable && detail.unfinished
                        text: "Play from beginning"
                        onClicked: detail.playRequested(detail.entry, true)
                    }
                    TerminalButton {
                        visible: !!detail.nextEpisode
                        primary: true; glyphName: "play"
                        text: detail.nextEpisode?.position ? "Resume episode" : "Next episode"
                        onClicked: detail.playRequested(detail.nextEpisode, false)
                    }
                    TerminalButton {
                        visible: detail.entry?.type === "show"
                        text: "Shuffle"
                        Accessible.name: "Shuffle episodes of " + (detail.entry?.name || "this show")
                        onClicked: detail.shuffleRequested(detail.entry)
                    }
                }
            }
        }
        TerminalText {
            Layout.fillWidth: true
            visible: !!text
            text: detail.entry?.summary || ""
            textFormat: Text.PlainText
            font.pixelSize: 23
            wrapMode: Text.Wrap
        }
        TerminalText {
            Layout.fillWidth: true
            visible: !!text
            text: [detail.entry?.genres?.join(" · "), detail.entry?.directors?.length ? "Directed by " + detail.entry.directors.join(", ") : "",
                   detail.entry?.studio, detail.entry?.ratings?.map(rating => rating.label + " " + rating.value + "/10").join("  ·  ")]
                .filter(Boolean).join("\n")
            color: Theme.muted
            wrapMode: Text.Wrap
        }
        TerminalSelect {
            Layout.fillWidth: true
            visible: detail.seasonOptions.length > 0
            Accessible.name: "Season selector"
            model: ["Select a season"].concat(detail.seasonOptions.map(item => item.name +
                (item.watched_count != null && item.episode_count != null ? " · " + item.watched_count + "/" + item.episode_count + " watched" : "")))
            currentIndex: detail.seasonOptions.findIndex(item => item.id === detail.entry?.id) + 1
            onActivated: index => {
                if (!index) return
                if (detail.entry?.type === "season") detail.seasonRequested(detail.seasonOptions[index - 1])
                else detail.openRequested(detail.seasonOptions[index - 1])
            }
        }
        TerminalText { visible: detail.count > 0; text: "Episodes"; font.pixelSize: 28 }
        DetailShelf {
            Layout.fillWidth: true
            title: "Cast"
            items: detail.entry?.cast || []
            people: true
        }
        DetailShelf {
            Layout.fillWidth: true
            title: "Related titles"
            items: detail.entry?.related || []
        }
    }

    delegate: Item {
        id: episode
        required property var modelData
        width: detail.width - 10
        height: Math.max(126, row.implicitHeight + 20)
        TerminalButton {
            anchors.fill: parent
            subtle: true
            Accessible.name: episode.modelData.name + " details"
            onClicked: detail.openRequested(episode.modelData)
        }
        RowLayout {
            id: row
            anchors.fill: parent
            anchors.margins: 10
            spacing: 12
            DetailArtwork {
                Layout.preferredWidth: Math.min(195, detail.width * 0.23)
                Layout.fillHeight: true
                Layout.minimumHeight: 104
                path: episode.modelData.artwork_url || ""
            }
            ColumnLayout {
                Layout.fillWidth: true
                TerminalText {
                    Layout.fillWidth: true; font.pixelSize: 23; wrapMode: Text.Wrap
                    text: (episode.modelData.episode != null ? episode.modelData.episode + ". " : "") + episode.modelData.name
                }
                TerminalText {
                    Layout.fillWidth: true; color: Theme.muted; wrapMode: Text.Wrap
                    text: episode.modelData.summary || ""; maximumLineCount: 2; elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                TerminalText {
                    Layout.fillWidth: true; color: Theme.cyan
                    text: [episode.modelData.aired || "", detail.runtime(episode.modelData.duration),
                           detail.watchStatus(episode.modelData)].filter(Boolean).join(" · ")
                }
            }
            TerminalButton {
                glyphName: "play"
                text: episode.modelData.position > 0 && episode.modelData.position < episode.modelData.duration ? "Resume" : "Play"
                Accessible.name: text + " " + episode.modelData.name
                onClicked: detail.playRequested(episode.modelData, false)
            }
        }
    }

    component DetailShelf: ColumnLayout {
        id: shelf
        required property string title
        required property var items
        property bool people: false
        visible: items.length > 0
        TerminalText { text: shelf.title; font.pixelSize: 28 }
        ListView {
            id: strip
            Layout.fillWidth: true; Layout.preferredHeight: 195
            orientation: ListView.Horizontal
            clip: true; spacing: 10; cacheBuffer: 140; reuseItems: true
            model: shelf.items
            ScrollBar.horizontal: ScrollBar {}
            delegate: TerminalButton {
                id: card
                required property var modelData
                width: 134; height: 180
                text: modelData.name
                focusPolicy: shelf.people ? Qt.NoFocus : Qt.StrongFocus
                onClicked: if (!shelf.people) detail.openRequested(modelData)
                contentItem: ColumnLayout {
                    DetailArtwork {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        path: card.modelData.artwork_url || ""
                    }
                    TerminalText { Layout.fillWidth: true; text: card.text; elide: Text.ElideRight }
                    TerminalText {
                        Layout.fillWidth: true; visible: shelf.people && !!text
                        text: card.modelData.character || ""; font.pixelSize: 17
                        elide: Text.ElideRight; color: Theme.muted
                    }
                }
            }
        }
    }

    component DetailArtwork: Item {
        id: artwork
        property string path: ""
        property string url: ""
        onPathChanged: {
            url = ""
            if (path && (path.startsWith("file://") || path.startsWith("qrc:"))) {
                url = path
                return
            }
            if (path) detail.core.fetchCinemaArtwork(path)
        }
        Component.onCompleted: {
            if (path && (path.startsWith("file://") || path.startsWith("qrc:"))) url = path
        }
        Connections {
            target: detail.core
            ignoreUnknownSignals: true
            function onCinemaArtworkReady(path, url) { if (path === artwork.path) artwork.url = url }
        }
        Rectangle { anchors.fill: parent; color: "#08101A"; radius: 12 }
        Image {
            anchors.fill: parent
            source: artwork.url
            asynchronous: true
            cache: true
            fillMode: Image.PreserveAspectCrop
        }
    }
}
