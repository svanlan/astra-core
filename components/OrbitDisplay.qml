import QtQuick
import Astra

Canvas {
    id: display
    property color ink: Theme.secondary

    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onInkChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        const step = 24
        c.strokeStyle = "#1B3B27"
        c.lineWidth = 1
        c.beginPath()
        for (let x = 0.5; x < width; x += step) {
            c.moveTo(x, 0)
            c.lineTo(x, height)
        }
        for (let y = 0.5; y < height; y += step) {
            c.moveTo(0, y)
            c.lineTo(width, y)
        }
        c.stroke()

        const radius = Math.min(width * 0.34, height * 0.39)
        c.translate(width / 2, height / 2)
        c.strokeStyle = ink
        c.beginPath()
        c.moveTo(-radius - 18, 0)
        c.lineTo(radius + 18, 0)
        c.moveTo(0, -radius - 12)
        c.lineTo(0, radius + 12)
        c.stroke()
        for (const ratio of [0.37, 0.69, 1.0]) {
            c.beginPath()
            c.arc(0, 0, radius * ratio, 0, 2 * Math.PI)
            c.stroke()
        }

        c.rotate(-0.55)
        c.strokeStyle = Theme.accentEdge
        c.beginPath()
        c.ellipse(-radius, -radius * 0.31, radius * 2, radius * 0.62)
        c.stroke()
        c.fillStyle = Theme.accent
        c.fillRect(radius - 3, -3, 6, 6)
        c.fillStyle = ink
        c.fillRect(-radius * 0.69 - 2, -radius * 0.22, 4, 4)
    }
}
