import QtQuick

Canvas {
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.fillStyle = "#0B000000"
        for (let y = 0; y < height; y += 4)
            c.fillRect(0, y, width, 1)
    }
}
