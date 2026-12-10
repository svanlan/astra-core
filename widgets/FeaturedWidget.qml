import QtQuick
import QtQuick.Layouts
import Astra

DashboardWidget {
    id: tile
    heading: cameraMode ? "TAPO CAMERA" : "HOME OVERVIEW"
    readonly property bool cameraMode: core.featuredMode === "camera"
    readonly property var camera: (core.cameras?.cameras || []).find(camera => camera.id === core.homeCamera)
    readonly property bool streamable: core.connected && !!camera?.online && !!camera?.stream
    readonly property var home: core.home || ({})

    function refreshCamera() {
        if (tile.cameraMode && tile.core.connected && tile.core.refreshCameras) tile.core.refreshCameras()
    }
    Component.onCompleted: refreshCamera()
    Connections {
        target: tile.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { tile.refreshCamera() }
    }
    function openCard() {
        if (!cameraMode) navigate("lighting")
        else if (streamable && feed.item) {
            feed.item.stop()
            core.cameraRequested(camera.id, camera.name)
        }
    }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: cameraMode ? (camera?.name || "Camera preview") : "Open Home Control"
    Accessible.onPressAction: openCard()
    Keys.onReturnPressed: openCard()
    Keys.onSpacePressed: openCard()
    TapHandler {
        onTapped: point => {
            if (!feed.item?.audioControlContains(tile, point.position))
                tile.openCard()
        }
    }

    Loader {
        id: feed
        Layout.fillWidth: true
        Layout.fillHeight: true
        active: tile.visible && tile.cameraMode && tile.streamable
            && tile.Window.window?.previewKind !== "camera"
        sourceComponent: LiveCameraView {
            initialEntity: tile.camera?.id || ""
            initialName: tile.camera?.name || ""
            preview: true
            entity: initialEntity
            cameraName: initialName
            onEntityChanged: if (ready) start()
        }
    }
    TerminalText {
        visible: tile.cameraMode && !tile.streamable
        Layout.fillWidth: true
        Layout.fillHeight: true
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
        text: tile.camera?.name ? tile.camera.name + " is unavailable" : tile.core.homeCamera
            ? "Selected camera unavailable" : "Choose a camera in Home Screen settings"
        color: Theme.muted
    }
    ColumnLayout {
        visible: !tile.cameraMode
        Layout.fillWidth: true
        Layout.fillHeight: true
        TerminalText {
            text: tile.home.status === "connected" ? (tile.home.on || 0) + " lights on" : "Home Assistant unavailable"
            color: tile.home.status === "connected" ? Theme.success : Theme.muted
        }
        TerminalText { visible: tile.home.status === "connected"; text: (tile.home.areas || []).length + " rooms"; color: Theme.muted }
        TerminalText { text: "Open Home Control"; color: Theme.accent }
    }
}
