import QtQuick
import Astra

Item {
    id: snapshot
    property string entity: ""
    property bool available: false
    property int refreshInterval: 0
    property string imageUrl: ""
    readonly property var core: VoiceController.core

    function refresh() {
        if (available && entity && core.connected) core.fetchCameraSnapshot(entity)
    }
    onEntityChanged: { imageUrl = ""; refresh() }
    onAvailableChanged: { if (!available) imageUrl = ""; else refresh() }
    Component.onCompleted: if (!imageUrl) refresh()
    Connections {
        target: snapshot.core
        ignoreUnknownSignals: true
        function onCameraSnapshotReady(entity, url) {
            if (entity === snapshot.entity && snapshot.available) snapshot.imageUrl = url
        }
    }
    Timer {
        interval: Math.max(1000, snapshot.refreshInterval)
        running: snapshot.visible && snapshot.available && snapshot.refreshInterval > 0
        repeat: true
        onTriggered: snapshot.refresh()
    }
    Glyph {
        anchors.centerIn: parent
        width: 34; height: 34; name: "camera"; ink: Theme.muted
        visible: picture.status !== Image.Ready
    }
    Image {
        id: picture
        anchors.fill: parent
        source: snapshot.imageUrl
        fillMode: Image.PreserveAspectFit
        cache: false
    }
}
