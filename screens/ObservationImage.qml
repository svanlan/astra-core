import QtQuick
import Astra

Item {
    id: root
    property var core: VoiceController.core
    property string mediaKey
    property int decodeWidth: 480
    property int imageFillMode: Image.PreserveAspectFit
    property string localUrl
    property string errorText
    readonly property string imageState: errorText !== "" || image.status === Image.Error ? "error"
        : image.status === Image.Ready ? "ready" : "loading"

    function request(force): void {
        if (!core) return
        errorText = ""
        localUrl = mediaKey ? core.observationImage(mediaKey, force === true) : ""
        if (!mediaKey)
            errorText = "No image supplied by provider"
    }
    onMediaKeyChanged: request()
    Component.onCompleted: request()
    Connections {
        target: root.core
        function onObservationImageReady(key: string, url: string, error: string): void {
            if (key === root.mediaKey) {
                root.localUrl = url
                root.errorText = error
            }
        }
    }
    Image {
        id: image
        anchors.fill: parent
        source: root.localUrl
        asynchronous: true
        cache: root.decodeWidth <= 480
        sourceSize.width: root.decodeWidth
        sourceSize.height: root.decodeWidth
        fillMode: root.imageFillMode
        Accessible.ignored: true
    }
    TerminalText {
            textFormat: Text.PlainText;
        anchors.centerIn: parent
        width: parent.width - 24
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        visible: root.imageState !== "ready"
        text: root.imageState === "error" ? "Image unavailable / " + (root.errorText || "Decode failed") : "Loading observation…"
        color: Theme.accent
        font.pixelSize: Theme.caption
    }
}
