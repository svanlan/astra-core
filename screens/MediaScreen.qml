pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: screen
    color: Theme.background
    property string initialCategory: "All sources"
    onInitialCategoryChanged: categoryChoice.currentIndex=Math.max(0,["All sources","Earth","Space","Favorites"].indexOf(initialCategory))
    property var core: VoiceController.core
    signal liveRequested
    signal observationRequested(var observation)
    readonly property var entries: core.observatory.items || []
    readonly property var sources: core.observatory.sources || []
    readonly property var favorites: core.observationFavorites
    readonly property string category: categoryChoice.currentText
    readonly property var sourceChoices: [{ id: "all", name: "All providers" }].concat(sources.filter(
        source => category !== "Earth" && category !== "Space" || source.category === category))
    readonly property string selectedSource: sourceChoices[sourceChoice.currentIndex]?.id || "all"
    readonly property var visibleItems: (category === "Favorites" ? favorites.map(saved => entries.find(entry => entry.id === saved.id) || Object.assign({}, saved, {stale: true})) : entries).filter(
        entry => (category !== "Earth" && category !== "Space" || entry.category === category)
               && (selectedSource === "all" || entry.source === selectedSource))
    function favorite(id: string): bool { return favorites.some(entry => entry.id === id) }
    Component.onCompleted: {categoryChoice.currentIndex=Math.max(0,["All sources","Earth","Space","Favorites"].indexOf(initialCategory));core.watchObservatory(true)}
    Component.onDestruction: core.watchObservatory(false)

    property int selection: 0
    readonly property var current: visibleItems[selection] || ({})
    onVisibleItemsChanged: selection=0
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 10
        SectionTabs {
            Layout.fillWidth: true
            model: ["All sources","Earth","Space","Favorites"]
            currentIndex: categoryChoice.currentIndex
            onSelected: index => categoryChoice.currentIndex=index
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalSelect {
                id: categoryChoice; objectName: "observationCategory"
                visible: false
                model: ["All Sources","Earth","Space","Favorites"]
                onCurrentIndexChanged: sourceChoice.currentIndex=0
            }
            TerminalSelect { id: sourceChoice; objectName: "observationSource"; Layout.fillWidth: true; Accessible.name: "Observation provider"; model: screen.sourceChoices.map(source=>source.name) }
            TerminalButton { text: "Live feeds"; onClicked: screen.liveRequested() }
            TerminalButton { glyphName: "refresh"; text: "Refresh"; enabled: !screen.core.observatoryBusy; onClicked: screen.core.refreshObservatory() }
        }
        TerminalText {
            Layout.fillWidth: true
            visible: !!screen.sourceChoices[sourceChoice.currentIndex]?.error
            text: screen.sourceChoices[sourceChoice.currentIndex]?.error || ""
            color: Theme.warning; wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
            Panel {
                Layout.fillWidth: true; Layout.fillHeight: true
                padding: 1
                ColumnLayout {
                    anchors.fill: parent; spacing: 0
                    ObservationImage {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        core: screen.core; mediaKey: screen.current.full || ""; decodeWidth: 1600
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.margins: 12; spacing: 4
                        TerminalText { Layout.fillWidth: true; text: screen.current.title || "No observations available"; font.pixelSize: 20; maximumLineCount: 2; elide: Text.ElideRight; wrapMode: Text.Wrap }
                        TerminalText { Layout.fillWidth: true; text: (screen.current.stale ? "CACHED / " : "") + (screen.current.kind || ""); color: Theme.cyan; wrapMode: Text.Wrap }
                        TerminalText { Layout.fillWidth: true; text: screen.current.time_label || screen.core.observatoryStatus; color: Theme.muted; font.pixelSize: Theme.caption; wrapMode: Text.Wrap }
                        TerminalText { Layout.fillWidth: true; text: screen.current.credits || ""; color: Theme.muted; font.pixelSize: Theme.caption; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                    }
                }
            }
            GridView {
                id: gallery; objectName: "observationGallery"
                Layout.preferredWidth: screen.width < 650 ? 120 : 190
                Layout.fillHeight: true
                clip: true; cellWidth: width; cellHeight: 142
                model: screen.visibleItems
                ScrollBar.vertical: ScrollBar {}
                delegate: AbstractButton {
                    id: card
                    required property var modelData
                    required property int index
                    objectName: "observationCard" + index
                    width: gallery.cellWidth; height: gallery.cellHeight-8
                    padding: 4
                    Accessible.name: modelData.title + ". " + modelData.time_label
                    onClicked: { screen.selection=index; screen.observationRequested(modelData) }
                    background: Rectangle { color: Theme.panel; border.color: card.activeFocus || screen.selection === card.index ? Theme.accent : Theme.border; radius: 5 }
                    contentItem: ColumnLayout {
                        spacing: 4
                        ObservationImage { objectName: "observationThumbnail" + card.index; Layout.fillWidth: true; Layout.fillHeight: true; core: screen.core; mediaKey: card.modelData.thumbnail || "" }
                        TerminalText { Layout.fillWidth: true; text: card.modelData.title; font.pixelSize: Theme.caption; elide: Text.ElideRight }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalButton { glyphName: "previous"; Accessible.name: "Previous observation"; enabled: screen.selection > 0; onClicked: screen.selection-- }
            TerminalButton { glyphName: "next"; Accessible.name: "Next observation"; enabled: screen.selection+1 < screen.visibleItems.length; onClicked: screen.selection++ }
            TerminalText { Layout.fillWidth: true; text: screen.visibleItems.length ? (screen.selection+1) + " / " + screen.visibleItems.length : "No results"; color: Theme.muted; font.pixelSize: Theme.caption }
            TerminalButton { text: screen.favorite(screen.current.id) ? "Saved" : "Favorite"; enabled: !!screen.current.id; onClicked: screen.core.favoriteObservation(screen.current) }
            TerminalButton { glyphName: "expand"; Accessible.name: "Open fullscreen observation"; enabled: !!screen.current.id; onClicked: screen.observationRequested(screen.current) }
        }
    }
}
