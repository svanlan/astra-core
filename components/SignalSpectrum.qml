import QtQuick
import Astra

Item {
    id: root
    required property var media
    Accessible.name: "Decoded audio amplitude spectrum, frequency in hertz. Not calibrated radio-frequency power."
    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.bottomMargin: 24
        onPaint: {
            const context = getContext("2d")
            context.clearRect(0, 0, width, height)
            const bins = root.media.spectrum || []
            context.fillStyle = "#32E5A1"
            for (let i = 0; i < bins.length; ++i) {
                const value = Math.max(0, Math.min(1, bins[i]))
                context.fillRect(i * width / bins.length, height * (1 - value), Math.max(1, width / bins.length - 2), height * value)
            }
        }
        Connections { target: root.media; function onSpectrumChanged() { canvas.requestPaint() } }
    }
    TerminalText {
        anchors.centerIn: parent
        visible: !root.media.spectrum || root.media.spectrum.length === 0
        text: "No decoded audio"
        horizontalAlignment: Text.AlignHCenter
        color: Theme.muted
    }
    TerminalText { anchors.left: parent.left; anchors.bottom: parent.bottom; micro: true; text: "0 Hz" }
    TerminalText { anchors.right: parent.right; anchors.bottom: parent.bottom; micro: true; text: Math.round(root.media.sampleRate / 2) + " Hz / decoded audio" }
}
