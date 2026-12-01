import QtQuick
import Astra

QtObject {
    id: deck

    required property list<CatalogEntry> catalog
    property int index: 0
    property bool playing: false
    property var positions: ({})
    readonly property CatalogEntry current: catalog[index]
    readonly property int position: positions[index] ?? current.resumeAt
    readonly property real progress: position / current.duration

    function select(itemIndex: int): void {
        index = itemIndex
    }

    function seek(seconds: real): void {
        const next = Object.assign({}, positions)
        next[index] = Math.max(0, Math.min(current.duration, Math.round(seconds)))
        positions = next
    }

    function toggle(): void {
        if (!playing && position === current.duration)
            seek(0)
        playing = !playing
    }

    function step(direction: int): void {
        select((index + direction + catalog.length) % catalog.length)
    }

    function timecode(seconds: int): string {
        const hours = Math.floor(seconds / 3600)
        const minutes = Math.floor(seconds / 60) % 60
        const prefix = hours > 0 ? hours + ":" + String(minutes).padStart(2, "0") : String(minutes)
        return prefix + ":" + String(seconds % 60).padStart(2, "0")
    }

    property Timer clock: Timer {
        interval: 1000
        repeat: true
        running: deck.playing
        onTriggered: {
            deck.seek(deck.position + 1)
            if (deck.position >= deck.current.duration)
                deck.playing = false
        }
    }
}
