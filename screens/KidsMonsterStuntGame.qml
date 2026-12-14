import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Item {
    id: game
    signal backRequested()

    property real truckY: 0
    property real truckVy: 0
    property real truckAngle: 0
    property int flipSpin: 0
    property real wheelRot: 0
    property int nitro: 0
    property int score: 0
    property int best: 0
    property int combo: 1
    property int comboTimer: 0
    property real shake: 0
    property real dist: 0
    property real spawnCd: 34
    property var obstacles: []
    property var stars: []
    property var particles: []
    property var popups: []

    function reset() {
        truckY = 0; truckVy = 0; truckAngle = 0; flipSpin = 0; nitro = 0; score = 0; combo = 1; comboTimer = 0; shake = 0; dist = 0; spawnCd = 34
        obstacles = [
            { x: 480, kind: "ramp", w: 110, h: 46, hit: false },
            { x: 720, kind: "ring", y: 126, r: 44, hit: false },
            { x: 930, kind: "junkcar", w: 94, h: 40, col: "#38BDF8", crushed: false }
        ]
        stars = [
            { x: 600, y: 118, taken: false },
            { x: 680, y: 144, taken: false },
            { x: 740, y: 126, taken: false }
        ]
        particles = []; popups = []
        stuntCanvas.requestPaint()
    }

    function addScore(pts, label, col, px, py) {
        const gain = pts * combo
        score += gain
        if (score > best) best = score
        combo = Math.min(5, combo + 1)
        comboTimer = 110
        const np = popups.slice()
        np.push({ x: px, y: py, txt: label + " +" + gain, col: col, life: 30 })
        popups = np
    }

    function spawnBurst(x, y, cols, count) {
        const next = particles.slice()
        for (let i = 0; i < count; i++) {
            const a = Math.random() * Math.PI * 2, sp = 2.5 + Math.random() * 6.0
            next.push({ x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 2.5, r: 3 + Math.random() * 5, col: cols[i % cols.length], life: 22 + Math.random() * 14 })
        }
        particles = next.slice(-60)
    }

    function doJump() {
        if (truckY <= 6) {
            truckVy = 16.5
            spawnBurst(180, stuntCanvas.height - 62, ["#F97316", "#FACC15", "#CBD5E1"], 12)
        } else if (flipSpin === 0) {
            doFlip()
        }
    }

    function doFlip() {
        if (truckY > 18 && flipSpin === 0) {
            flipSpin = 18
            addScore(80, "MEGA BACKFLIP!", "#F472B6", 220, 150)
            spawnBurst(190, stuntCanvas.height - 110 - truckY, ["#EC4899", "#FDE047", "#38BDF8"], 18)
        } else if (truckY <= 18) {
            truckVy = 17.5; flipSpin = 18
            addScore(60, "LAUNCH FLIP!", "#F472B6", 220, 190)
        }
    }

    function doNitro() {
        nitro = 85; shake = 8
        const np = popups.slice()
        np.push({ x: 210, y: Math.max(80, stuntCanvas.height - 150 - truckY), txt: "VOLCANO NITRO!", col: "#38BDF8", life: 28 })
        popups = np
    }

    Timer {
        interval: 28
        running: game.visible
        repeat: true
        onTriggered: {
            const w = stuntCanvas.width || 900, h = stuntCanvas.height || 400
            const groundY = h - 60, truckX = Math.min(200, w * 0.24)
            const curSpd = (game.nitro > 0 ? 12.2 : 6.8) + Math.min(3, game.score / 900)
            if (game.nitro > 0) game.nitro--
            if (game.comboTimer > 0) { game.comboTimer--; if (game.comboTimer === 0) game.combo = 1 }
            if (game.shake > 0) game.shake *= 0.85
            game.dist += curSpd
            game.wheelRot += curSpd * 0.065

            game.truckY += game.truckVy
            if (game.truckY > 0 || game.truckVy > 0) {
                game.truckVy -= 0.82
                if (game.flipSpin > 0) {
                    game.truckAngle -= (Math.PI * 2) / 18
                    game.flipSpin--
                } else {
                    game.truckAngle += (Math.max(-0.35, Math.min(0.28, -game.truckVy * 0.025)) - game.truckAngle) * 0.16
                }
            }
            if (game.truckY <= 0) {
                if (game.truckVy < -9) { game.shake = 7; game.spawnBurst(truckX, groundY, ["#D97706", "#FDE047"], 10) }
                game.truckY = 0; game.truckVy = 0; game.flipSpin = 0
                game.truckAngle += (0 - game.truckAngle) * 0.28
            }

            game.spawnCd -= curSpd * 0.18
            const obs = game.obstacles.slice()
            const sts = game.stars.slice()
            if (game.spawnCd <= 0) {
                game.spawnCd = 34 + Math.random() * 24
                const r = Math.random()
                if (r < 0.36) {
                    obs.push({ x: w + 80, kind: "ramp", w: 112, h: 48, hit: false })
                    obs.push({ x: w + 310, kind: "ring", y: 120 + Math.random() * 48, r: 44, hit: false })
                    for (let s = 0; s < 3; s++) sts.push({ x: w + 215 + s * 56, y: 105 + Math.sin(s * 1.1) * 40, taken: false })
                } else {
                    const cols = ["#38BDF8", "#A855F7", "#22C55E", "#FACC15", "#EC4899"]
                    obs.push({ x: w + 80, kind: "junkcar", w: 94, h: 40, col: cols[Math.floor(Math.random() * cols.length)], crushed: false })
                    sts.push({ x: w + 125, y: 95, taken: false })
                }
            }

            const keptObs = []
            for (let o of obs) {
                o.x -= curSpd
                if (o.kind === "ramp" && !o.hit && Math.abs(o.x + o.w * 0.5 - truckX) < 58 && game.truckY < 36) {
                    o.hit = true; game.truckVy = 19.5
                    game.addScore(25, "MEGA RAMP!", "#38BDF8", truckX + 20, groundY - 85)
                    game.spawnBurst(truckX, groundY - 10, ["#38BDF8", "#FEF08A"], 14)
                } else if (o.kind === "ring" && !o.hit && Math.abs(o.x - truckX) < 54 && Math.abs((groundY - o.y) - (groundY - 46 - game.truckY)) < 68) {
                    o.hit = true
                    game.addScore(50, "RING OF FIRE!", "#FACC15", o.x, groundY - o.y - 30)
                    game.spawnBurst(o.x, groundY - o.y, ["#EF4444", "#F97316", "#FEF08A"], 20)
                } else if (o.kind === "junkcar" && !o.crushed && Math.abs(o.x + o.w * 0.5 - truckX) < 62 && game.truckY < 56) {
                    o.crushed = true; game.shake = 12; game.truckVy = Math.max(game.truckVy, 8.8)
                    game.addScore(35, "MONSTER CRUSH!", "#FB923C", o.x + 30, groundY - 60)
                    game.spawnBurst(o.x + 45, groundY - 18, [o.col, "#F97316", "#FEF08A"], 20)
                }
                if (o.x > -160) keptObs.push(o)
            }
            game.obstacles = keptObs

            const keptStars = []
            for (let st of sts) {
                st.x -= curSpd
                if (!st.taken && Math.abs(st.x - truckX) < 54 && Math.abs((groundY - st.y) - (groundY - 46 - game.truckY)) < 64) {
                    st.taken = true
                    game.addScore(15, "STAR!", "#FDE047", st.x, groundY - st.y - 20)
                }
                if (!st.taken && st.x > -60) keptStars.push(st)
            }
            game.stars = keptStars

            const keptP = []
            for (let p of game.particles) { p.x += p.vx; p.y += p.vy; p.vy += 0.25; p.life--; if (p.life > 0) keptP.push(p) }
            game.particles = keptP
            const keptPop = []
            for (let p of game.popups) { p.y -= 1.8; p.life--; if (p.life > 0) keptPop.push(p) }
            game.popups = keptPop

            stuntCanvas.requestPaint()
        }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Rectangle {
                implicitHeight: 40; implicitWidth: 132; radius: 20
                color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#FCA5A5"
                Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                KidsTapFeedback { onTapped: game.backRequested() }
            }
            Text { text: "🛻 MONSTER TRUCK VOLCANO STUNT!"; color: "#FCA5A5"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
            Item { Layout.fillWidth: true }
            Rectangle {
                implicitHeight: 36; implicitWidth: scLbl.implicitWidth + 24; radius: 18; color: "#F59E0B"
                Text { id: scLbl; anchors.centerIn: parent; text: "🏆 " + game.score + "  (Best " + game.best + ")"; color: "#0F172A"; font.bold: true; font.pixelSize: 14 }
            }
            Rectangle {
                implicitHeight: 36; implicitWidth: 88; radius: 18; color: "#7C3AED"
                Text { anchors.centerIn: parent; text: "↻ Reset"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                KidsTapFeedback { onTapped: game.reset() }
            }
        }

        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
            color: "#090821"; border.width: 2; border.color: "#F97316"
            Canvas {
                id: stuntCanvas
                anchors.fill: parent
                onPaint: {
                    const ctx = getContext("2d")
                    const w = width, h = height
                    if (w <= 10 || h <= 10) return
                    const groundY = h - 60, truckX = Math.min(200, w * 0.24)
                    ctx.save()
                    if (game.shake > 0.6) ctx.translate((Math.random() - 0.5) * game.shake, (Math.random() - 0.5) * game.shake)

                    const sky = ctx.createLinearGradient(0, 0, 0, groundY)
                    sky.addColorStop(0, "#090821"); sky.addColorStop(0.55, "#3B0764"); sky.addColorStop(1, "#9A3412")
                    ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h)

                    // Crescent Moon
                    ctx.fillStyle = "#FEF3C7"; ctx.beginPath(); ctx.arc(w * 0.84, 56, 28, 0, Math.PI * 2); ctx.fill()
                    ctx.fillStyle = "#1E1148"; ctx.beginPath(); ctx.arc(w * 0.84 + 10, 48, 24, 0, Math.PI * 2); ctx.fill()

                    // Parallax Erupting Volcano
                    const vx = ((w * 0.68 - (game.dist * 0.08) % (w + 360)) + (w + 360)) % (w + 360) - 180
                    const lg = ctx.createRadialGradient(vx, groundY - 185, 10, vx, groundY - 185, 115)
                    lg.addColorStop(0, "rgba(251,146,60,0.85)"); lg.addColorStop(1, "rgba(251,146,60,0)")
                    ctx.fillStyle = lg; ctx.beginPath(); ctx.arc(vx, groundY - 185, 115, 0, Math.PI * 2); ctx.fill()
                    ctx.fillStyle = "#1E1B4B"
                    ctx.beginPath(); ctx.moveTo(vx - 190, groundY); ctx.lineTo(vx - 34, groundY - 185); ctx.lineTo(vx + 34, groundY - 185); ctx.lineTo(vx + 190, groundY); ctx.closePath(); ctx.fill()
                    ctx.strokeStyle = "#F97316"; ctx.lineWidth = 6
                    ctx.beginPath(); ctx.moveTo(vx - 10, groundY - 184); ctx.quadraticCurveTo(vx - 38, groundY - 110, vx - 24, groundY - 40); ctx.stroke()
                    ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 3; ctx.stroke()

                    // Arena Floor
                    ctx.fillStyle = "#78350F"; ctx.fillRect(0, groundY, w, h - groundY)
                    ctx.fillStyle = "#F59E0B"; ctx.fillRect(0, groundY, w, 5)
                    ctx.fillStyle = "rgba(254,240,138,0.22)"
                    for (let gx = -(game.dist % 90); gx < w; gx += 90) ctx.fillRect(gx, groundY + 18, 42, 6)

                    // Obstacles
                    for (let o of game.obstacles) {
                        if (o.kind === "ramp") {
                            ctx.fillStyle = "#2563EB"; ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3
                            ctx.beginPath(); ctx.moveTo(o.x, groundY); ctx.lineTo(o.x + o.w, groundY - o.h); ctx.lineTo(o.x + o.w, groundY); ctx.closePath(); ctx.fill(); ctx.stroke()
                        } else if (o.kind === "ring") {
                            ctx.save(); ctx.translate(o.x, groundY - o.y)
                            ctx.strokeStyle = o.hit ? "#4ADE80" : "#F97316"; ctx.lineWidth = 8
                            ctx.beginPath(); ctx.ellipse(-18, -o.r, 36, o.r * 2); ctx.stroke()
                            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3
                            ctx.beginPath(); ctx.ellipse(-14, -(o.r - 4), 28, (o.r - 4) * 2); ctx.stroke()
                            ctx.restore()
                        } else if (o.kind === "junkcar") {
                            const ch = o.crushed ? 14 : o.h
                            ctx.fillStyle = o.col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2
                            ctx.fillRect(o.x, groundY - ch, o.w, ch - 6); ctx.strokeRect(o.x, groundY - ch, o.w, ch - 6)
                            if (!o.crushed) {
                                ctx.fillStyle = "#0F172A"; ctx.fillRect(o.x + 20, groundY - ch - 14, o.w - 40, 14)
                                ctx.beginPath(); ctx.arc(o.x + 20, groundY - 8, 12, 0, Math.PI * 2); ctx.fill()
                                ctx.beginPath(); ctx.arc(o.x + o.w - 20, groundY - 8, 12, 0, Math.PI * 2); ctx.fill()
                            }
                        }
                    }

                    // Stars
                    for (let st of game.stars) {
                        ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2
                        ctx.beginPath()
                        for (let i = 0; i < 10; i++) {
                            const a = (i * Math.PI / 5) - Math.PI / 2, rr = i % 2 === 0 ? 18 : 8
                            if (i === 0) ctx.moveTo(st.x + Math.cos(a) * rr, groundY - st.y + Math.sin(a) * rr)
                            else ctx.lineTo(st.x + Math.cos(a) * rr, groundY - st.y + Math.sin(a) * rr)
                        }
                        ctx.closePath(); ctx.fill(); ctx.stroke()
                    }

                    // Monster Truck
                    ctx.save(); ctx.translate(truckX, groundY - 48 - game.truckY); ctx.rotate(game.truckAngle)
                    const fl = (game.nitro > 0 ? 74 : 28) + Math.random() * 16
                    ctx.fillStyle = game.nitro > 0 ? "#38BDF8" : "#F97316"
                    ctx.beginPath(); ctx.moveTo(-64, -6); ctx.lineTo(-64 - fl, 2); ctx.lineTo(-64, 10); ctx.closePath(); ctx.fill()
                    ctx.fillStyle = "#FEF08A"
                    ctx.beginPath(); ctx.moveTo(-64, -2); ctx.lineTo(-64 - fl * 0.55, 2); ctx.lineTo(-64, 6); ctx.closePath(); ctx.fill()
                    ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 4
                    ctx.beginPath(); ctx.moveTo(-38, 0); ctx.lineTo(-42, 22); ctx.moveTo(38, 0); ctx.lineTo(42, 22); ctx.stroke()
                    ctx.fillStyle = "#EF4444"; ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2.5
                    ctx.beginPath()
                    ctx.moveTo(-64, 6); ctx.lineTo(-64, -20); ctx.lineTo(-30, -22); ctx.lineTo(-16, -48)
                    ctx.lineTo(28, -48); ctx.lineTo(44, -20); ctx.lineTo(68, -14); ctx.lineTo(68, 6); ctx.closePath(); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-10, -22); ctx.lineTo(-2, -42); ctx.lineTo(24, -42); ctx.lineTo(36, -22); ctx.closePath(); ctx.fill()
                    for (let wx of [-42, 42]) {
                        ctx.save(); ctx.translate(wx, 24); ctx.rotate(game.wheelRot)
                        ctx.fillStyle = "#090D16"; ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2); ctx.fill()
                        ctx.strokeStyle = "#475569"; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(0, 0, 23, 0, Math.PI * 2); ctx.stroke()
                        ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.arc(0, 0, 11, 0, Math.PI * 2); ctx.fill()
                        ctx.strokeStyle = "#EF4444"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-10, 0); ctx.lineTo(10, 0); ctx.moveTo(0, -10); ctx.lineTo(0, 10); ctx.stroke()
                        ctx.restore()
                    }
                    ctx.restore()

                    for (let p of game.particles) { ctx.fillStyle = p.col; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill() }
                    ctx.font = "bold 20px sans-serif"; ctx.textAlign = "center"
                    for (let p of game.popups) { ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y) }
                    ctx.restore()
                }
            }
            MouseArea { anchors.fill: parent; onPressed: game.doJump() }
        }

        // Giant Kid-Friendly Stunt Buttons
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 56; radius: 18; color: "#16A34A"; border.width: 2.5; border.color: "#86EFAC"
                Text { anchors.centerIn: parent; text: "🚀 MEGA JUMP!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 19; font.bold: true }
                KidsTapFeedback { onTapped: game.doJump() }
            }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 56; radius: 18; color: "#DB2777"; border.width: 2.5; border.color: "#F9A8D4"
                Text { anchors.centerIn: parent; text: "🌀 BACKFLIP!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 19; font.bold: true }
                KidsTapFeedback { onTapped: game.doFlip() }
            }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 56; radius: 18; color: "#EA580C"; border.width: 2.5; border.color: "#FEF08A"
                Text { anchors.centerIn: parent; text: "🔥 VOLCANO NITRO!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 19; font.bold: true }
                KidsTapFeedback { onTapped: game.doNitro() }
            }
        }
    }
}
