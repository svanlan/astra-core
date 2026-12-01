pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

Rectangle {
    id: root
    required property var media
    required property var core
    color: "black"
    property int seenGeneration: -1
    Component.onCompleted: seenGeneration = media.videoGeneration
    readonly property string engine: media.current.engine || ""
    EmbeddedVideo {
        anchors.fill: parent
        visible: root.engine === "youtube" && Qt.platform.os === "android"
        source: visible ? root.media.current.embed_url || "" : ""
        generation: root.media.videoGeneration
    }
    ObservationImage {
        id: framePicture
        anchors.fill: parent
        visible: root.engine === "sequence"
        core: root.core
        mediaKey: visible ? (root.media.current.frames || [])[root.media.frameIndex]?.media || "" : ""
        decodeWidth: 1200
        opacity: imageState === "ready" ? 1 : 0.4
        Behavior on opacity { NumberAnimation { duration: 100 } }
        onImageStateChanged: if (visible && imageState === "error" && root.media.state === "Playing") root.media.reportFrameFailure()
    }
    Connections {
        target: root.media
        function onChanged() {
            if (root.seenGeneration >= 0 && root.media.videoGeneration !== root.seenGeneration && root.engine === "sequence") framePicture.request(true)
            root.seenGeneration = root.media.videoGeneration
        }
    }
    Item {
        anchors.fill: parent
        visible: root.engine === "music"

        MusicArt {
            anchors.fill: parent
            core: root.core
            artKey: root.media.current.artwork_key || ""
            decodeWidth: 640
            opacity: 0.16
            visible: !!artKey
        }

        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#B003090E" }
                GradientStop { position: 0.5; color: "#8003090E" }
                GradientStop { position: 1.0; color: "#E003090E" }
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.margins: 24
            spacing: 28

            Item {
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(parent.height - 16, parent.width * 0.42, 360)
                Layout.maximumWidth: 360

                MusicArt {
                    anchors.centerIn: parent
                    width: Math.min(parent.width, parent.height)
                    height: width
                    core: root.core
                    artKey: root.media.current.artwork_key || ""
                    decodeWidth: 640
                    radius: 16
                    glyphSize: 72
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 8

                Item { Layout.fillHeight: true; Layout.maximumHeight: 24 }

                TerminalText {
                    Layout.fillWidth: true
                    text: root.media.current.title || "Music"
                    font.family: Theme.display
                    font.pixelSize: 32
                    font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }

                TerminalText {
                    Layout.fillWidth: true
                    text: root.media.current.source_name || ""
                    color: Theme.muted
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    visible: text !== ""
                }

                TerminalText {
                    Layout.fillWidth: true
                    text: root.media.current.classification || ""
                    color: Theme.cyan
                    font.pixelSize: 16
                    elide: Text.ElideRight
                    visible: text !== ""
                }

                SignalSpectrum {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 80
                    Layout.topMargin: 8
                    media: root.media
                }
            }
        }
    }
    SignalSpectrum {
        anchors.fill: parent
        anchors.margins: 12
        visible: root.engine === "radio" || root.engine === "recording"
        media: root.media
    }
    TerminalText {
        anchors.centerIn: parent
        width: parent.width - 24
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        visible: root.engine === "youtube" && Qt.platform.os !== "android"
        text: "Official embedded YouTube player / Android WebView build required\nYouTube watch URLs are not passed to Qt Multimedia."
    }
}
