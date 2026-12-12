import QtQuick
import Astra

Item {
    id: orb
    property string stateName: "idle" // "idle" | "listening" | "reasoning" | "speaking"
    property var cosmeticTheme: null // optional equipped orb reward preview: { rim1, rim2, rim3, eye, aura }
    property real phase: 0

    implicitWidth: 132
    implicitHeight: 132

    NumberAnimation on phase {
        from: 0
        to: Math.PI * 2
        duration: orb.stateName === "speaking" ? 1100 : (orb.stateName === "listening" ? 1500 : 3400)
        loops: Animation.Infinite
        running: orb.visible
    }
    onPhaseChanged: canvas.requestPaint()
    onStateNameChanged: canvas.requestPaint()
    onCosmeticThemeChanged: canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent
        antialiasing: true
        onPaint: {
            const ctx = getContext("2d")
            const w = width, h = height
            const cx = w / 2, cy = h / 2
            const r = Math.min(w, h) * 0.37
            ctx.clearRect(0, 0, w, h)

            const active = orb.stateName !== "idle"
            const pulse = 1.0 + Math.sin(orb.phase) * (active ? 0.055 : 0.025)

            const ct = orb.cosmeticTheme || ({})
            // Outer dreamy cyan-violet glow aura (or equipped cosmetic orb theme!)
            const aura = ctx.createRadialGradient(cx, cy, r * 0.6, cx, cy, r * 1.48 * pulse)
            aura.addColorStop(0.0, ct.aura ? String(ct.aura)
                                 : orb.stateName === "listening" ? "rgba(110, 231, 255, 0.55)"
                                 : orb.stateName === "speaking" ? "rgba(196, 132, 252, 0.60)"
                                 : "rgba(128, 222, 244, 0.42)")
            aura.addColorStop(0.55, "rgba(168, 85, 247, 0.25)")
            aura.addColorStop(1.0, "rgba(0, 0, 0, 0)")
            ctx.fillStyle = aura
            ctx.beginPath()
            ctx.arc(cx, cy, r * 1.48 * pulse, 0, Math.PI * 2)
            ctx.fill()

            // Dark translucent glass sphere body
            const body = ctx.createRadialGradient(cx - r * 0.25, cy - r * 0.25, r * 0.1, cx, cy, r)
            body.addColorStop(0.0, "#1C294A")
            body.addColorStop(0.7, "#0E1730")
            body.addColorStop(1.0, "#080E20")
            ctx.fillStyle = body
            ctx.beginPath()
            ctx.arc(cx, cy, r * pulse, 0, Math.PI * 2)
            ctx.fill()

            // Neon cyan-to-magenta glowing rim ring (or equipped cosmetic palette)
            const rim = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r)
            rim.addColorStop(0.0, ct.rim1 ? String(ct.rim1) : "#67E8F9")
            rim.addColorStop(0.45, ct.rim2 ? String(ct.rim2) : "#818CF8")
            rim.addColorStop(0.85, ct.rim3 ? String(ct.rim3) : "#E879F9")
            rim.addColorStop(1.0, ct.rim1 ? String(ct.rim1) : "#F9A8D4")
            ctx.strokeStyle = rim
            ctx.lineWidth = Math.max(4, r * 0.13)
            ctx.beginPath()
            ctx.arc(cx, cy, r * pulse, 0, Math.PI * 2)
            ctx.stroke()

            // Expressive happy glowing eyes
            const eyeColor = ct.eye ? String(ct.eye) : "#8DF5FF"
            const eyeY = cy + r * 0.05 + Math.sin(orb.phase) * (orb.stateName === "speaking" ? 2.5 : 1.0)
            const eyeSpread = r * 0.34
            const eyeR = r * 0.17
            ctx.strokeStyle = eyeColor
            ctx.lineWidth = Math.max(3.5, r * 0.095)
            ctx.lineCap = "round"

            if (orb.stateName === "reasoning") {
                // Thinking playful dot eyes orbiting subtly
                for (let side of [-1, 1]) {
                    ctx.fillStyle = eyeColor
                    ctx.beginPath()
                    ctx.arc(cx + side * eyeSpread + Math.cos(orb.phase) * 3, eyeY - 3, eyeR * 0.45, 0, Math.PI * 2)
                    ctx.fill()
                }
            } else if (orb.stateName === "listening") {
                // Wide attentive bright ovals
                ctx.fillStyle = eyeColor
                for (let side of [-1, 1]) {
                    ctx.beginPath()
                    ctx.ellipse(cx + side * eyeSpread, eyeY - 2, eyeR * 0.42, eyeR * 0.68, 0, 0, Math.PI * 2)
                    ctx.fill()
                }
            } else {
                // Happy smiling curved arcs (^ ^) matching the reference image
                for (let side of [-1, 1]) {
                    ctx.beginPath()
                    ctx.arc(cx + side * eyeSpread, eyeY + eyeR * 0.35, eyeR, Math.PI * 1.15, Math.PI * 1.85, false)
                    ctx.stroke()
                }
            }

            // Sparkle star highlight on top-right rim
            const sx = cx + r * 0.72, sy = cy - r * 0.42
            const sp = r * (0.20 + 0.04 * Math.sin(orb.phase * 2))
            ctx.fillStyle = "#FFFFFF"
            ctx.beginPath()
            ctx.moveTo(sx, sy - sp); ctx.quadraticCurveTo(sx, sy, sx + sp, sy)
            ctx.quadraticCurveTo(sx, sy, sx, sy + sp); ctx.quadraticCurveTo(sx, sy, sx - sp, sy)
            ctx.quadraticCurveTo(sx, sy, sx, sy - sp)
            ctx.fill()
        }
    }
}
