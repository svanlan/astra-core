import QtQuick
import Astra

Canvas {
    id: glyph
    property string name
    property color ink: Theme.phosphor
    implicitWidth: 20
    implicitHeight: 20
    onNameChanged: requestPaint()
    onInkChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        const c = getContext("2d")
        c.reset()
        const scale = Math.min(width, height) / 24
        c.translate((width - 24 * scale) / 2, (height - 24 * scale) / 2)
        c.scale(scale, scale)
        c.strokeStyle = ink
        c.lineWidth = 1.45
        c.lineCap = "round"
        c.lineJoin = "round"

        function path(points) {
            c.beginPath()
            c.moveTo(points[0], points[1])
            for (let i = 2; i < points.length; i += 2)
                c.lineTo(points[i], points[i + 1])
            c.stroke()
        }

        function circle(x, y, r) {
            c.beginPath()
            c.arc(x, y, r, 0, 2 * Math.PI)
            c.stroke()
        }

        switch (name) {
        case "clock":
            circle(12,12,9); path([12,6,12,12,16,14]); break
        case "search":
            circle(10,10,5.5); path([14,14,21,21]); break
        case "favorite":
            path([12,3,15,9,22,10,17,15,18,22,12,18,6,22,7,15,2,10,9,9,12,3]); break
        case "queue":
            path([3,5,18,5]);path([3,11,18,11]);path([3,17,11,17]);path([18,15,18,23]);path([14,19,22,19]);break
        case "info":
            circle(12,12,9);path([12,10,12,18]);circle(12,6,0.5);break
        case "play":
            path([8,5,19,12,8,19,8,5]); break
        case "pause":
            path([8,5,8,19]); path([16,5,16,19]); break
        case "stop":
            c.strokeRect(6,6,12,12); break
        case "previous":
            path([6,5,6,19]); path([18,5,8,12,18,19,18,5]); break
        case "next":
            path([18,5,18,19]); path([6,5,16,12,6,19,6,5]); break
        case "refresh":
            c.beginPath(); c.arc(12,12,8,0.3,5.5); c.stroke(); path([16,3,19,7,14,8]); break
        case "home":
            path([3, 11, 12, 3, 21, 11])
            path([5, 10, 5, 20, 19, 20, 19, 10])
            path([10, 20, 10, 14, 14, 14, 14, 20])
            break
        case "media":
            c.strokeRect(3, 5, 18, 14)
            path([10, 9, 16, 12, 10, 15, 10, 9])
            break
        case "camera":
            c.strokeRect(3, 6, 12, 12)
            path([15, 10, 21, 7, 21, 17, 15, 14])
            break
        case "light":
            circle(12, 12, 4)
            for (let i = 0; i < 8; ++i) {
                const a = i * Math.PI / 4
                path([12 + 7 * Math.cos(a), 12 + 7 * Math.sin(a),
                      12 + 9 * Math.cos(a), 12 + 9 * Math.sin(a)])
            }
            break
        case "audio":
            path([3, 9, 7, 9, 12, 5, 12, 19, 7, 15, 3, 15, 3, 9])
            c.beginPath()
            c.arc(12, 12, 7, -0.85, 0.85)
            c.stroke()
            break
        case "voice":
            c.beginPath()
            c.roundedRect(9, 3, 6, 12, 3, 3)
            c.stroke()
            c.beginPath()
            c.arc(12, 12, 6, 0, Math.PI)
            c.stroke()
            path([12, 18, 12, 22, 9, 22, 15, 22])
            break
        case "devices":
            c.strokeRect(2, 4, 13, 10)
            path([7, 17, 10, 17, 10, 14])
            c.strokeRect(16, 10, 6, 10)
            break
        case "settings":
            circle(12, 12, 3)
            path([9, 3, 15, 3, 16, 6, 19, 7, 21, 10, 19, 12, 21, 14, 19, 17,
                  16, 18, 15, 21, 9, 21, 8, 18, 5, 17, 3, 14, 5, 12, 3, 10, 5, 7, 8, 6, 9, 3])
            break
        case "expand":
            path([9, 4, 4, 4, 4, 9])
            path([15, 4, 20, 4, 20, 9])
            path([4, 15, 4, 20, 9, 20])
            path([15, 20, 20, 20, 20, 15])
            break
        case "arrow":
            path([4, 12, 20, 12, 14, 6])
            path([20, 12, 14, 18])
            break
        case "signal":
            path([2, 12, 6, 12, 9, 5, 13, 19, 16, 9, 19, 12, 22, 12])
            break
        case "orbit":
            circle(12, 12, 7)
            c.save()
            c.translate(12, 12)
            c.rotate(-0.5)
            c.beginPath()
            c.ellipse(-11, -3, 22, 6)
            c.stroke()
            c.restore()
            break
        case "mark":
            path([3, 19, 12, 3, 21, 19])
            path([7, 15, 17, 15])
            path([12, 11, 12, 19])
            break
        case "bluetooth":
            path([12, 3, 12, 21, 17, 16, 7, 8])
            path([12, 3, 17, 8, 7, 16])
            break
        }
    }
}
