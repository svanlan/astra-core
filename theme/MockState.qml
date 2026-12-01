pragma Singleton
import QtQuick
import Astra

QtObject {
    id: state

    property bool scanlines: false
    property bool amberTheme: false
    readonly property bool motion: Theme.motion

    readonly property Playback media: Playback {
        catalog: [
            CatalogEntry { title: "Heliopause"; detail: "1979  /  Science fiction"; kind: "Movies"; duration: 6960; resumeAt: 2682; artwork: "../assets/heliopause.jpg"; tint: "#FFAB5C" },
            CatalogEntry { title: "Europa Station"; detail: "S01 E03  /  The relay"; kind: "TV Shows"; duration: 2760; resumeAt: 960; tint: "#91F5A3"; iconName: "orbit" },
            CatalogEntry { title: "Silent Meridian"; detail: "1982  /  Mystery"; kind: "Movies"; duration: 6120; tint: "#AFC9FF"; iconName: "orbit" },
            CatalogEntry { title: "Far Signal"; detail: "S01 E01  /  Arrival"; kind: "TV Shows"; duration: 2520; tint: "#E8B2CB"; iconName: "signal" }
        ]
    }

    readonly property Playback audio: Playback {
        catalog: [
            CatalogEntry { title: "Transmission 04"; detail: "Orbital Drift  /  Night Signals"; duration: 374; resumeAt: 102; tint: "#91F5A3"; iconName: "signal" },
            CatalogEntry { title: "Magnetic North"; detail: "Orbital Drift  /  Night Signals"; duration: 295; tint: "#FFAB5C"; iconName: "signal" },
            CatalogEntry { title: "Antenna Light"; detail: "Orbital Drift  /  Night Signals"; duration: 420; tint: "#AFC9FF"; iconName: "signal" }
        ]
    }

    property int audioOutput: 0
    property int volume: 55
    readonly property list<string> outputs: ["Local terminal", "Bathroom Speaker", "Garage Receiver"]

    property int selectedCamera: 0
    readonly property list<string> cameras: ["Front entry", "Garage", "Driveway", "Back patio"]

    property int selectedRoom: 0
    readonly property ListModel rooms: ListModel {
        ListElement { name: "Living Room"; power: true; level: 72; tint: "#FFC278"; scene: "Manual" }
        ListElement { name: "Kitchen"; power: true; level: 90; tint: "#FFF4D1"; scene: "Manual" }
        ListElement { name: "Bedroom"; power: false; level: 35; tint: "#FFAA66"; scene: "Manual" }
        ListElement { name: "Garage"; power: false; level: 100; tint: "#A7CBFF"; scene: "Manual" }
    }

    function applyScene(name: string, level: int, tint: string): void {
        rooms.set(selectedRoom, { power: true, level: level, tint: tint, scene: name })
    }

    property int transferStage: 0
    property string transferTitle
    property string transferTarget: "ASTRA-02"
    property bool terminalTwoAvailable: true

    function transfer(): void {
        if (transferStage !== 1 && terminalTwoAvailable) {
            transferTitle = media.current.title
            transferStage = 1
        }
    }

    readonly property Timer transferTimer: Timer {
        interval: 1700
        running: state.transferStage === 1
        onTriggered: state.transferStage = state.terminalTwoAvailable ? 2 : 3
    }

    property bool showDiagnostics: false
}
