pragma ComponentBehavior: Bound
import QtQuick
import Astra

Rectangle {
    id: root
    property var core: VoiceController.core
    property string artKey: ""
    property int decodeWidth: 320
    property int glyphSize: Math.max(18, Math.round(Math.min(width, height) * 0.45))
    property string localUrl: ""

    color: "#060B13"
    radius: 12
    border.color: Qt.rgba(1, 1, 1, 0.10)
    clip: true

    function loadArt(): void {
        if (!artKey) {
            localUrl = ""
            return
        }
        if (artKey.startsWith("file://") || artKey.startsWith("qrc:")) {
            localUrl = artKey
            return
        }
        if (!core) {
            localUrl = ""
            return
        }
        localUrl = core.musicArtwork(artKey, false)
    }

    onArtKeyChanged: loadArt()
    onCoreChanged: loadArt()
    Component.onCompleted: loadArt()

    Connections {
        target: root.core
        ignoreUnknownSignals: true
        function onMusicArtworkReady(key: string, url: string): void {
            if (key === root.artKey && url)
                root.localUrl = url
        }
    }

    Image {
        id: img
        anchors.fill: parent
        anchors.margins: 1
        source: root.localUrl
        asynchronous: true
        cache: true
        sourceSize.width: root.decodeWidth
        sourceSize.height: root.decodeWidth
        fillMode: Image.PreserveAspectCrop
        visible: status === Image.Ready
        Accessible.ignored: true
    }

    Glyph {
        anchors.centerIn: parent
        width: root.glyphSize
        height: root.glyphSize
        name: "audio"
        ink: Theme.muted
        visible: img.status !== Image.Ready
    }
}
