pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: viewer
    color: Theme.background
    property var core: VoiceController.core
    required property var observation
    property real zoom: 1
    property int frameIndex: frames.length > 1 ? frames.findIndex(frame => frame.media === observation.full) : -1
    property bool playing: false
    readonly property var frames: observation.frames || []
    readonly property string mediaKey: frameIndex >= 0 ? frames[frameIndex].media : observation.full
    readonly property bool isFavorite: core.observationFavorites.some(entry => entry.id === observation.id)
    signal closed
    focus: true
    Component.onCompleted: closeButton.forceActiveFocus()
    function setZoom(value: real): void {
        const next = Math.max(1, Math.min(4, value))
        const ratio = next / zoom
        const x = (viewport.contentX + viewport.width / 2) * ratio - viewport.width / 2
        const y = (viewport.contentY + viewport.height / 2) * ratio - viewport.height / 2
        zoom = next
        viewport.contentX = Math.max(0, Math.min(viewport.contentWidth - viewport.width, x))
        viewport.contentY = Math.max(0, Math.min(viewport.contentHeight - viewport.height, y))
    }
    function step(direction: int): void {
        if (frames.length > 1) frameIndex = (Math.max(0, frameIndex) + direction + frames.length) % frames.length
    }
    Timer {
        interval: 1500
        repeat: true
        running: viewer.playing && picture.imageState === "ready"
        onTriggered: viewer.step(1)
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            TerminalText {
            textFormat: Text.PlainText;
                Layout.fillWidth: true
                text: viewer.observation.title
                font.pixelSize: 19
                elide: Text.ElideRight
            }
            TerminalButton {
                objectName: "observationFavorite"
                text: viewer.isFavorite ? "Unfavorite" : "Favorite"
                Accessible.name: viewer.isFavorite ? "Remove observation from favorites" : "Save observation to favorites"
                onClicked: viewer.core.favoriteObservation(viewer.observation)
            }
            TerminalButton {
                id: closeButton
                objectName: "observationClose"
                text: "Close"
                Accessible.name: "Close fullscreen observation viewer"
                onClicked: viewer.closed()
            }
        }
        PinchArea {
            id: pinch
            Layout.fillWidth: true
            Layout.fillHeight: true
            property real startingZoom: 1
            onPinchStarted: startingZoom = viewer.zoom
            onPinchUpdated: event => viewer.setZoom(startingZoom * event.scale)
            Flickable {
                id: viewport
                objectName: "observationViewport"
                anchors.fill: parent
                clip: true
                contentWidth: width * viewer.zoom
                contentHeight: height * viewer.zoom
                boundsBehavior: Flickable.StopAtBounds
                ObservationImage {
                    id: picture
                    width: viewport.contentWidth
                    height: viewport.contentHeight
                    core: viewer.core
                    mediaKey: viewer.mediaKey
                    decodeWidth: 1600
                }
                WheelHandler {
                    target: null
                    onWheel: event => { viewer.setZoom(viewer.zoom * (event.angleDelta.y > 0 ? 1.2 : 0.8)); event.accepted = true }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            TerminalButton {
                objectName: "observationZoomOut"
                text: "−"
                Accessible.name: "Zoom out"
                enabled: viewer.zoom > 1
                onClicked: viewer.setZoom(viewer.zoom / 1.5)
            }
            TerminalButton {
                objectName: "observationZoomIn"
                text: "+"
                Accessible.name: "Zoom in"
                enabled: viewer.zoom < 4
                onClicked: viewer.setZoom(viewer.zoom * 1.5)
            }
            TerminalButton { text: "Fit"; Accessible.name: "Fit image to screen"; onClicked: viewer.setZoom(1) }
            TerminalText {
            textFormat: Text.PlainText; text: Math.round(viewer.zoom * 100) + "%"; micro: true }
            Item { Layout.fillWidth: true }
            TerminalButton {
                visible: viewer.frames.length > 1
                text: "Previous"
                Accessible.name: "Previous observation in sequence"
                onClicked: { viewer.playing = false; viewer.step(-1) }
            }
            TerminalButton {
                visible: viewer.frames.length > 1
                text: viewer.playing ? "Pause" : "Play sequence"
                Accessible.name: text
                onClicked: { if (viewer.frameIndex < 0) viewer.frameIndex = 0; viewer.playing = !viewer.playing }
            }
            TerminalButton {
                objectName: "observationNext"
                visible: viewer.frames.length > 1
                text: "Next"
                Accessible.name: "Next observation in sequence"
                onClicked: { viewer.playing = false; viewer.step(1) }
            }
            TerminalButton { text: "Retry image"; visible: picture.imageState === "error"; onClicked: picture.request(true) }
        }
        TerminalText {
            textFormat: Text.PlainText;
            Layout.fillWidth: true
            text: viewer.frameIndex >= 0 ? "Sequence frame " + (viewer.frameIndex + 1) + "/" + viewer.frames.length
                + " / Observed UTC: " + viewer.frames[viewer.frameIndex].observed_at : viewer.observation.time_label
            wrapMode: Text.Wrap
            color: Theme.accent
            font.pixelSize: Theme.caption
        }
        ScrollView {
            id: detailsScroll
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(150, details.implicitHeight)
            contentWidth: availableWidth
            clip: true
            Column {
                id: details
                width: detailsScroll.availableWidth
                spacing: 6
                TerminalText {
            textFormat: Text.PlainText;
                    width: parent.width
                    text: viewer.observation.source_name + " / " + viewer.observation.kind + (viewer.observation.stale ? " / CACHED" : "")
                    wrapMode: Text.Wrap
                }
                TerminalText {
            textFormat: Text.PlainText; width: parent.width; text: "Metadata fetched UTC: " + (viewer.observation.fetched_at || "unknown"); wrapMode: Text.Wrap; font.pixelSize: 12 }
                TerminalText {
            textFormat: Text.PlainText; width: parent.width; text: "Subject: " + viewer.observation.target; wrapMode: Text.Wrap }
                TerminalText {
                    textFormat: Text.PlainText
                    width: parent.width
                    text: "Credit: " + viewer.observation.credits
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.caption
                }
                TerminalText {
                    textFormat: Text.PlainText
                    width: parent.width
                    text: viewer.observation.description
                    wrapMode: Text.Wrap
                    color: Theme.muted
                    font.pixelSize: Theme.caption
                }
            }
        }
        RowLayout {
            TerminalButton {
                text: "Provider / credits"
                Accessible.name: "Open provider release and attribution page in external browser"
                onClicked: { const href = viewer.observation.provider_url; if (href.startsWith("https://")) Qt.openUrlExternally(href) }
            }
            TerminalText {
            textFormat: Text.PlainText; Layout.fillWidth: true; text: "Native image viewer / pinch or use zoom controls, then drag to pan"; micro: true; wrapMode: Text.Wrap }
        }
    }
}
