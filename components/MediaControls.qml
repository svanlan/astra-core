pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

ColumnLayout {
    id: root
    required property var media
    spacing: 6
    RowLayout {
        Layout.fillWidth: true
        IconControl { glyphName: "previous"; enabled: root.media.current.engine === "sequence" ? (root.media.current.frames || []).length > 1 : root.media.queue.length > 1; Accessible.name: "Previous media item or loop frame"; onClicked: root.media.next(-1) }
        IconControl {
            ring: true
            objectName: "mediaPlayPause"
            glyphName: root.media.playing ? "pause" : "play"
            Accessible.name: (root.media.playing ? "Pause" : "Play") + " current media"
            onClicked: root.media.playing ? root.media.pause() : root.media.resume()
        }
        IconControl { glyphName: "stop"; Accessible.name: "Stop primary media playback"; onClicked: root.media.stop() }
        IconControl { glyphName: "next"; enabled: root.media.current.engine === "sequence" ? (root.media.current.frames || []).length > 1 : root.media.queue.length > 1; Accessible.name: "Next media item or loop frame"; onClicked: root.media.next(1) }
        TerminalButton { text: "Retry"; visible: root.media.state === "Error"; onClicked: root.media.retry() }
        Item { Layout.fillWidth: true }
        TerminalText { text: root.media.volume + "%"; micro: true }
        TerminalSlider {
            Layout.preferredWidth: root.width < 550 ? 80 : 130
            from: 0; to: 100; stepSize: 1
            value: root.media.volume
            Accessible.name: "Media output volume"
            onMoved: root.media.volume = Math.round(value)
        }
    }
    RowLayout {
        visible: root.media.seekable
        Layout.fillWidth: true
        TerminalSlider {
            id: seekSlider
            Layout.fillWidth: true
            from: 0; to: Math.max(1, root.media.duration); value: pressed ? value : root.media.position; stepSize: root.media.current.engine === "sequence" ? 1 : 1000
            Accessible.name: root.media.current.engine === "sequence" ? "Satellite sequence timeline" : "Media playback position"
            onMoved: root.media.seek(Math.round(value))
        }
        TerminalText {
            text: root.media.current.engine === "sequence" ? "Frame " + (root.media.frameIndex + 1) + "/" + (root.media.current.frames || []).length
                : (Math.floor(root.media.position / 60000) + ":" + String(Math.floor(root.media.position / 1000) % 60).padStart(2,"0")
                   + (root.media.duration > 0 ? " / " + Math.floor(root.media.duration / 60000) + ":" + String(Math.floor(root.media.duration / 1000) % 60).padStart(2,"0") : ""))
            micro: true
        }
        TerminalSelect {
            visible: root.media.current.engine === "sequence"
            model: ["0.5×", "1×", "2×", "4×"]
            Accessible.name: "Satellite loop playback speed"
            currentIndex: [0.5, 1, 2, 4].indexOf(root.media.speed)
            onActivated: root.media.speed = [0.5, 1, 2, 4][currentIndex]
        }
    }
    TerminalText {
        Layout.fillWidth: true
        text: root.media.state + " / " + root.media.status
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        color: root.media.state === "Error" ? Theme.accent : Theme.muted
        font.pixelSize: Theme.caption
    }
}
