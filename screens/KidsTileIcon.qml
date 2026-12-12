import QtQuick

Item {
    id: root
    property string iconKey: "games"
    implicitWidth: 68
    implicitHeight: 68
    onIconKeyChanged: art.requestPaint()

    Canvas {
        id: art
        anchors.fill: parent
        antialiasing: true
        onPaint: {
            const ctx = getContext("2d")
            const w = width, h = height, cx = w / 2, cy = h / 2
            ctx.clearRect(0, 0, w, h)
            ctx.lineCap = "round"
            ctx.lineJoin = "round"

            if (root.iconKey === "games") {
                // Lavender gamepad with colored face buttons
                ctx.fillStyle = "#C4B5FD"
                ctx.beginPath()
                ctx.roundedRect(w * 0.14, h * 0.28, w * 0.72, h * 0.42, 16, 16)
                ctx.fill()
                ctx.beginPath()
                ctx.arc(w * 0.26, h * 0.62, w * 0.16, 0, Math.PI * 2)
                ctx.arc(w * 0.74, h * 0.62, w * 0.16, 0, Math.PI * 2)
                ctx.fill()
                // D-pad
                ctx.fillStyle = "#4C1D95"
                ctx.fillRect(w * 0.23, h * 0.44, w * 0.15, h * 0.06)
                ctx.fillRect(w * 0.275, h * 0.395, w * 0.06, h * 0.15)
                // Colored buttons
                const btns = [[0.68, 0.41, "#60A5FA"], [0.76, 0.47, "#F87171"], [0.68, 0.53, "#4ADE80"], [0.60, 0.47, "#FACC15"]]
                for (let b of btns) { ctx.fillStyle = b[2]; ctx.beginPath(); ctx.arc(w * b[0], h * b[1], w * 0.042, 0, Math.PI * 2); ctx.fill() }
            } else if (root.iconKey === "watch") {
                // Cinema clapperboard + play triangle
                ctx.fillStyle = "#60A5FA"
                ctx.beginPath(); ctx.roundedRect(w * 0.18, h * 0.36, w * 0.64, h * 0.44, 8, 8); ctx.fill()
                ctx.fillStyle = "#DBEAFE"
                ctx.beginPath(); ctx.roundedRect(w * 0.16, h * 0.22, w * 0.66, h * 0.15, 5, 5); ctx.fill()
                ctx.fillStyle = "#1D4ED8"
                for (let i = 0; i < 4; i++) {
                    ctx.beginPath()
                    ctx.moveTo(w * (0.22 + i * 0.16), h * 0.22); ctx.lineTo(w * (0.30 + i * 0.16), h * 0.22)
                    ctx.lineTo(w * (0.26 + i * 0.16), h * 0.37); ctx.lineTo(w * (0.18 + i * 0.16), h * 0.37)
                    ctx.fill()
                }
                ctx.fillStyle = "#FFFFFF"
                ctx.beginPath()
                ctx.moveTo(w * 0.44, h * 0.47); ctx.lineTo(w * 0.62, h * 0.58); ctx.lineTo(w * 0.44, h * 0.69)
                ctx.closePath(); ctx.fill()
            } else if (root.iconKey === "listen") {
                // Glowing pink headphones + music note
                ctx.strokeStyle = "#F5D0FE"; ctx.lineWidth = 6
                ctx.beginPath(); ctx.arc(cx, cy + 4, w * 0.30, Math.PI, 0, false); ctx.stroke()
                ctx.fillStyle = "#E879F9"
                ctx.beginPath(); ctx.roundedRect(w * 0.14, h * 0.46, w * 0.16, h * 0.30, 8, 8); ctx.fill()
                ctx.beginPath(); ctx.roundedRect(w * 0.70, h * 0.46, w * 0.16, h * 0.30, 8, 8); ctx.fill()
                ctx.fillStyle = "#FFFFFF"
                ctx.fillRect(w * 0.46, h * 0.42, 4, h * 0.24)
                ctx.fillRect(w * 0.58, h * 0.38, 4, h * 0.24)
                ctx.fillRect(w * 0.46, h * 0.38, w * 0.16, 5)
                ctx.beginPath(); ctx.arc(w * 0.44, h * 0.66, 5, 0, Math.PI * 2); ctx.arc(w * 0.56, h * 0.62, 5, 0, Math.PI * 2); ctx.fill()
            } else if (root.iconKey === "learn") {
                // Open glowing mint storybook
                ctx.fillStyle = "#A7F3D0"
                ctx.beginPath(); ctx.roundedRect(w * 0.14, h * 0.26, w * 0.35, h * 0.48, 6, 6); ctx.fill()
                ctx.beginPath(); ctx.roundedRect(w * 0.51, h * 0.26, w * 0.35, h * 0.48, 6, 6); ctx.fill()
                ctx.strokeStyle = "#047857"; ctx.lineWidth = 3
                for (let row = 0; row < 3; row++) {
                    const y = h * (0.38 + row * 0.11)
                    ctx.beginPath(); ctx.moveTo(w * 0.21, y); ctx.lineTo(w * 0.42, y); ctx.stroke()
                    ctx.beginPath(); ctx.moveTo(w * 0.58, y); ctx.lineTo(w * 0.79, y); ctx.stroke()
                }
            } else if (root.iconKey === "create") {
                // Artist palette + paintbrush
                ctx.fillStyle = "#FDE68A"
                ctx.beginPath(); ctx.arc(cx - 4, cy + 4, w * 0.31, 0, Math.PI * 2); ctx.fill()
                const dots = [[0.32, 0.42, "#EF4444"], [0.46, 0.34, "#3B82F6"], [0.58, 0.44, "#22C55E"], [0.38, 0.60, "#A855F7"]]
                for (let d of dots) { ctx.fillStyle = d[2]; ctx.beginPath(); ctx.arc(w * d[0], h * d[1], 5.5, 0, Math.PI * 2); ctx.fill() }
                ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 5
                ctx.beginPath(); ctx.moveTo(w * 0.56, h * 0.72); ctx.lineTo(w * 0.82, h * 0.24); ctx.stroke()
            } else if (root.iconKey === "explore") {
                // Launching rocket ship
                ctx.fillStyle = "#F8FAFC"
                ctx.beginPath()
                ctx.moveTo(w * 0.72, h * 0.20)
                ctx.quadraticCurveTo(w * 0.40, h * 0.28, w * 0.28, h * 0.60)
                ctx.lineTo(w * 0.40, h * 0.72)
                ctx.quadraticCurveTo(w * 0.72, h * 0.60, w * 0.72, h * 0.20)
                ctx.fill()
                ctx.fillStyle = "#38BDF8"
                ctx.beginPath(); ctx.arc(w * 0.54, h * 0.46, 7, 0, Math.PI * 2); ctx.fill()
                ctx.fillStyle = "#FB923C"
                ctx.beginPath(); ctx.moveTo(w * 0.28, h * 0.62); ctx.lineTo(w * 0.16, h * 0.82); ctx.lineTo(w * 0.38, h * 0.72); ctx.fill()
            } else if (root.iconKey === "challenges") {
                // Golden trophy with star
                ctx.fillStyle = "#FDE047"
                ctx.beginPath(); ctx.roundedRect(w * 0.28, h * 0.22, w * 0.44, h * 0.36, 12, 12); ctx.fill()
                ctx.fillRect(w * 0.45, h * 0.56, w * 0.10, h * 0.16)
                ctx.fillRect(w * 0.32, h * 0.70, w * 0.36, h * 0.08)
                ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 4
                ctx.beginPath(); ctx.arc(w * 0.26, h * 0.38, 9, Math.PI * 0.5, Math.PI * 1.5); ctx.stroke()
                ctx.beginPath(); ctx.arc(w * 0.74, h * 0.38, 9, -Math.PI * 0.5, Math.PI * 0.5); ctx.stroke()
            } else if (root.iconKey === "bedtime") {
                // Cute glowing sleeping yellow star
                ctx.fillStyle = "#FEF08A"
                ctx.beginPath()
                for (let i = 0; i < 10; i++) {
                    const rad = (i % 2 === 0) ? w * 0.34 : w * 0.17
                    const ang = -Math.PI / 2 + i * Math.PI / 5
                    const x = cx + Math.cos(ang) * rad, y = cy + Math.sin(ang) * rad
                    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                }
                ctx.closePath(); ctx.fill()
                ctx.strokeStyle = "#78350F"; ctx.lineWidth = 2.5
                ctx.beginPath(); ctx.arc(cx - 7, cy, 3.5, Math.PI, 0, false); ctx.stroke()
                ctx.beginPath(); ctx.arc(cx + 7, cy, 3.5, Math.PI, 0, false); ctx.stroke()
                ctx.beginPath(); ctx.arc(cx, cy + 5, 4, 0, Math.PI, false); ctx.stroke()
            } else if (root.iconKey === "build") {
                // 3D stacked purple/lavender LEGO bricks
                const brick = (x, y, col) => {
                    ctx.fillStyle = col
                    ctx.beginPath(); ctx.roundedRect(x, y, w * 0.36, h * 0.22, 4, 4); ctx.fill()
                    ctx.fillStyle = "#EDE9FE"
                    ctx.fillRect(x + 5, y - 4, 7, 4); ctx.fillRect(x + w * 0.36 - 12, y - 4, 7, 4)
                }
                brick(w * 0.14, h * 0.54, "#A78BFA")
                brick(w * 0.50, h * 0.54, "#8B5CF6")
                brick(w * 0.32, h * 0.30, "#C4B5FD")
            } else {
                // Discover: glowing mint sprouting leaf
                ctx.fillStyle = "#6EE7B7"
                ctx.beginPath()
                ctx.moveTo(cx, h * 0.72)
                ctx.quadraticCurveTo(w * 0.16, h * 0.54, w * 0.26, h * 0.26)
                ctx.quadraticCurveTo(w * 0.52, h * 0.32, cx, h * 0.58)
                ctx.fill()
                ctx.fillStyle = "#A7F3D0"
                ctx.beginPath()
                ctx.moveTo(cx, h * 0.72)
                ctx.quadraticCurveTo(w * 0.84, h * 0.52, w * 0.74, h * 0.24)
                ctx.quadraticCurveTo(w * 0.48, h * 0.30, cx, h * 0.56)
                ctx.fill()
                ctx.strokeStyle = "#ECFDF5"; ctx.lineWidth = 3.5
                ctx.beginPath(); ctx.moveTo(cx, h * 0.56); ctx.lineTo(cx, h * 0.80); ctx.stroke()
            }
        }
    }
}
