import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: arcade
    property string activeGame: "hub" // hub | racer | rocket | memory | simon | bubbles
    signal backRequested()

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 1.8
    border.color: Qt.rgba(0.68, 0.55, 0.98, 0.55)

    // Crisp pure-vector Canvas sprite helpers (works 100% natively on Android & Fire OS!)
    function drawStar(ctx, x, y, outerR, fillCol, strokeCol) {
        ctx.save()
        ctx.translate(x, y)
        ctx.beginPath()
        for (let i = 0; i < 10; i++) {
            const r = (i % 2 === 0) ? outerR : outerR * 0.46
            const a = (i * Math.PI / 5) - Math.PI / 2
            if (i === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r)
            else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r)
        }
        ctx.closePath()
        ctx.fillStyle = fillCol; ctx.fill()
        if (strokeCol) { ctx.strokeStyle = strokeCol; ctx.lineWidth = 2.5; ctx.stroke() }
        ctx.restore()
    }

    function drawCone(ctx, x, y, s) {
        ctx.save()
        ctx.translate(x, y)
        // Shadow
        ctx.fillStyle = "rgba(0,0,0,0.45)"
        ctx.beginPath(); ctx.ellipse(0, s * 0.52, s * 0.72, s * 0.24, 0, 0, Math.PI * 2); ctx.fill()
        // Base square
        ctx.fillStyle = "#EA580C"
        ctx.fillRect(-s * 0.62, s * 0.30, s * 1.24, s * 0.24)
        // Orange cone triangle
        ctx.fillStyle = "#F97316"
        ctx.beginPath(); ctx.moveTo(0, -s * 0.72); ctx.lineTo(s * 0.48, s * 0.36); ctx.lineTo(-s * 0.48, s * 0.36); ctx.closePath(); ctx.fill()
        ctx.strokeStyle = "#FED7AA"; ctx.lineWidth = 2; ctx.stroke()
        // Reflective white stripes
        ctx.fillStyle = "#FFFFFF"
        ctx.beginPath(); ctx.moveTo(-s * 0.20, -s * 0.22); ctx.lineTo(s * 0.20, -s * 0.22); ctx.lineTo(s * 0.28, -s * 0.02); ctx.lineTo(-s * 0.28, -s * 0.02); ctx.closePath(); ctx.fill()
        ctx.beginPath(); ctx.moveTo(-s * 0.33, s * 0.08); ctx.lineTo(s * 0.33, s * 0.08); ctx.lineTo(s * 0.40, s * 0.24); ctx.lineTo(-s * 0.40, s * 0.24); ctx.closePath(); ctx.fill()
        ctx.restore()
    }

    function drawTurboPad(ctx, x, y, s) {
        ctx.save()
        ctx.translate(x, y)
        ctx.fillStyle = "rgba(6, 182, 212, 0.28)"
        ctx.beginPath(); ctx.arc(0, 0, s * 0.92, 0, Math.PI * 2); ctx.fill()
        ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3
        ctx.beginPath(); ctx.arc(0, 0, s * 0.78, 0, Math.PI * 2); ctx.stroke()
        // Lightning bolt
        ctx.fillStyle = "#FEF08A"
        ctx.beginPath()
        ctx.moveTo(s * 0.12, -s * 0.56); ctx.lineTo(-s * 0.32, s * 0.06); ctx.lineTo(0, s * 0.06)
        ctx.lineTo(-s * 0.14, s * 0.58); ctx.lineTo(s * 0.34, -s * 0.08); ctx.lineTo(0.02 * s, -s * 0.08)
        ctx.closePath(); ctx.fill()
        ctx.restore()
    }

    function drawVectorRocket(ctx, x, y, s, flameLen) {
        ctx.save()
        ctx.translate(x, y)
        // Animated thruster flame pointing left
        if (flameLen > 0) {
            ctx.fillStyle = "#F97316"
            ctx.beginPath(); ctx.moveTo(-s * 0.60, -s * 0.28); ctx.lineTo(-s * 0.60 - flameLen, 0); ctx.lineTo(-s * 0.60, s * 0.28); ctx.closePath(); ctx.fill()
            ctx.fillStyle = "#FDE047"
            ctx.beginPath(); ctx.moveTo(-s * 0.60, -s * 0.14); ctx.lineTo(-s * 0.60 - flameLen * 0.62, 0); ctx.lineTo(-s * 0.60, s * 0.14); ctx.closePath(); ctx.fill()
        }
        // Fins
        ctx.fillStyle = "#EF4444"
        ctx.beginPath(); ctx.moveTo(-s * 0.35, -s * 0.34); ctx.lineTo(-s * 0.72, -s * 0.70); ctx.lineTo(-s * 0.62, -s * 0.22); ctx.closePath(); ctx.fill()
        ctx.beginPath(); ctx.moveTo(-s * 0.35, s * 0.34); ctx.lineTo(-s * 0.72, s * 0.70); ctx.lineTo(-s * 0.62, s * 0.22); ctx.closePath(); ctx.fill()
        // Fuselage pointing right
        ctx.fillStyle = "#E2E8F0"
        ctx.beginPath()
        ctx.moveTo(s * 0.92, 0)
        ctx.quadraticCurveTo(s * 0.35, -s * 0.46, -s * 0.58, -s * 0.36)
        ctx.lineTo(-s * 0.58, s * 0.36)
        ctx.quadraticCurveTo(s * 0.35, s * 0.46, s * 0.92, 0)
        ctx.closePath(); ctx.fill()
        // Red nose cone
        ctx.fillStyle = "#EF4444"
        ctx.beginPath()
        ctx.moveTo(s * 0.92, 0); ctx.lineTo(s * 0.38, -s * 0.28); ctx.lineTo(s * 0.38, s * 0.28); ctx.closePath(); ctx.fill()
        // Glowing blue window
        ctx.fillStyle = "#38BDF8"; ctx.strokeStyle = "#1E3A8A"; ctx.lineWidth = 2.5
        ctx.beginPath(); ctx.arc(s * 0.04, 0, s * 0.20, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
        ctx.restore()
    }

    function drawAsteroid(ctx, x, y, r) {
        ctx.save()
        ctx.translate(x, y)
        ctx.fillStyle = "#7C3AED"; ctx.strokeStyle = "#C4B5FD"; ctx.lineWidth = 2.5
        ctx.beginPath()
        ctx.moveTo(r, 0); ctx.lineTo(r * 0.65, r * 0.78); ctx.lineTo(-r * 0.25, r * 0.95)
        ctx.lineTo(-r * 0.92, r * 0.42); ctx.lineTo(-r * 0.85, -r * 0.52); ctx.lineTo(-r * 0.12, -r * 0.95)
        ctx.lineTo(r * 0.72, -r * 0.65); ctx.closePath(); ctx.fill(); ctx.stroke()
        // Cute craters & goofy eyes
        ctx.fillStyle = "#5B21B6"
        ctx.beginPath(); ctx.arc(-r * 0.35, r * 0.35, r * 0.20, 0, Math.PI * 2); ctx.fill()
        ctx.fillStyle = "#FFFFFF"
        ctx.beginPath(); ctx.arc(-r * 0.20, -r * 0.14, r * 0.18, 0, Math.PI * 2); ctx.fill()
        ctx.beginPath(); ctx.arc(r * 0.22, -r * 0.14, r * 0.18, 0, Math.PI * 2); ctx.fill()
        ctx.fillStyle = "#0F172A"
        ctx.beginPath(); ctx.arc(-r * 0.16, -r * 0.14, r * 0.08, 0, Math.PI * 2); ctx.fill()
        ctx.beginPath(); ctx.arc(r * 0.26, -r * 0.14, r * 0.08, 0, Math.PI * 2); ctx.fill()
        ctx.restore()
    }

    function drawPlanet(ctx, x, y, r, col) {
        ctx.save()
        ctx.translate(x, y)
        ctx.fillStyle = col
        ctx.beginPath(); ctx.arc(0, 0, r * 0.62, 0, Math.PI * 2); ctx.fill()
        ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3
        ctx.beginPath(); ctx.ellipse(0, 0, r * 1.05, r * 0.32, -0.35, 0, Math.PI * 2); ctx.stroke()
        ctx.restore()
    }

    // ==================== 1. ARCADE LAUNCHER HUB ====================
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        visible: arcade.activeGame === "hub"
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "🎮  ASTRA-KIDS ARCADE"
                color: "#FDE68A"; font.family: Theme.display; font.pixelSize: 24; font.letterSpacing: 1.6; font.bold: true
            }
            Item { Layout.fillWidth: true }
            Text { text: "Tap any game to play!"; color: "#A9C4E4"; font.pixelSize: 15 }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 3
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: [
                    { key: "racer",   icon: "🏎️", title: "Supercar Turbo Dash", sub: "Zoom your yellow Lambo & grab stars!", c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" },
                    { key: "rocket",  icon: "🚀", title: "Rocket Star Collector", sub: "Fly through space & catch rainbow stars!", c1: "#3B82F6", c2: "#1E3A8A", rim: "#93C5FD" },
                    { key: "memory",  icon: "🃏", title: "Cosmic Memory Match", sub: "Flip cards to find matching pairs!", c1: "#8B5CF6", c2: "#4C1D95", rim: "#DDD6FE" },
                    { key: "simon",   icon: "✨", title: "ASTRA Glow Simon", sub: "Repeat the glowing light pattern!", c1: "#EC4899", c2: "#9D174D", rim: "#F9A8D4" },
                    { key: "bubbles", icon: "🎈", title: "Neon Bubble Pop", sub: "Pop glowing planets & rainbow bubbles!", c1: "#10B981", c2: "#065F46", rim: "#86EFAC" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 22
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: modelData.c1 }
                        GradientStop { position: 1.0; color: modelData.c2 }
                    }
                    border.width: 2.2
                    border.color: modelData.rim

                    // Glossy highlight sheen
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 4
                        height: parent.height * 0.40; radius: 18
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.26) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
                        }
                    }

                    ColumnLayout {
                        anchors.centerIn: parent; width: parent.width - 24; spacing: 6
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 52 }
                        Text {
                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                            text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 21; font.bold: true
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                            text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.90); font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }
                    KidsTapFeedback {
                        pressedScale: 0.93
                        onTapped: {
                            arcade.activeGame = modelData.key
                            if (modelData.key === "racer") racerGame.reset()
                            else if (modelData.key === "rocket") rocketGame.reset()
                            else if (modelData.key === "memory") memoryGame.start(memoryGame.pairCount)
                            else if (modelData.key === "simon") simonGame.start()
                            else if (modelData.key === "bubbles") bubbleGame.reset()
                        }
                    }
                }
            }
        }
    }

    // ==================== 2. SUPERCAR TURBO DASH (YELLOW LAMBO 3-LANE RACER) ====================
    Item {
        id: racerGame
        anchors.fill: parent; anchors.margins: 14
        visible: arcade.activeGame === "racer"
        property int lane: 1 // 0, 1, 2
        property real carX: 0.5
        property int score: 0
        property int bestScore: 0
        property real roadOffset: 0
        property int turboTicks: 0
        property int bounceTicks: 0
        property var items: [] // { lane, y, kind: "star"|"turbo"|"cone" }
        property var popups: [] // { x, y, txt, col, life }
        property int spawnTick: 0

        function reset() {
            lane = 1; score = 0; turboTicks = 0; bounceTicks = 0; items = []; popups = []; spawnTick = 0
            // Seed immediate visible items on start so the road feels alive right away!
            items = [
                { lane: 0, y: 90, kind: "cone" },
                { lane: 1, y: 170, kind: "star" },
                { lane: 2, y: 40, kind: "turbo" }
            ]
        }

        Timer {
            interval: 16; repeat: true
            running: racerGame.visible && arcade.visible
            onTriggered: {
                const spd = racerGame.turboTicks > 0 ? 11.5 : 6.8
                racerGame.roadOffset = (racerGame.roadOffset + spd) % 72
                if (racerGame.turboTicks > 0) racerGame.turboTicks--
                if (racerGame.bounceTicks > 0) racerGame.bounceTicks--
                const targetX = (racerGame.lane + 0.5) / 3.0
                racerGame.carX += (targetX - racerGame.carX) * 0.25

                racerGame.spawnTick++
                if (racerGame.spawnTick >= (racerGame.turboTicks > 0 ? 22 : 34)) {
                    racerGame.spawnTick = 0
                    const ln = Math.floor(Math.random() * 3)
                    const roll = Math.random()
                    const kind = roll < 0.55 ? "star" : roll < 0.75 ? "turbo" : "cone"
                    racerGame.items.push({ lane: ln, y: -40, kind: kind })
                }

                const h = Math.max(300, racerCanvas.height)
                const carY = h - 92
                const kept = []
                for (let i = 0; i < racerGame.items.length; i++) {
                    const it = racerGame.items[i]
                    it.y += spd
                    if (Math.abs(it.y - carY) < 48 && it.lane === racerGame.lane) {
                        const px = Math.max(40, racerCanvas.width) * (0.14 + 0.72 * ((it.lane + 0.5) / 3))
                        if (it.kind === "star") {
                            racerGame.score += 10
                            racerGame.popups.push({ x: px, y: carY - 30, txt: "+10", col: "#FDE047", life: 28 })
                        } else if (it.kind === "turbo") {
                            racerGame.score += 25
                            racerGame.turboTicks = 130
                            racerGame.popups.push({ x: px, y: carY - 30, txt: "TURBO +25!", col: "#38BDF8", life: 36 })
                        } else if (it.kind === "cone") {
                            racerGame.bounceTicks = 24
                            racerGame.popups.push({ x: px, y: carY - 30, txt: "BONK!", col: "#FB923C", life: 28 })
                        }
                        if (racerGame.score > racerGame.bestScore) racerGame.bestScore = racerGame.score
                        continue
                    }
                    if (it.y < h + 60) kept.push(it)
                }
                racerGame.items = kept
                const kp = []
                for (let p of racerGame.popups) { p.y -= 1.8; p.life--; if (p.life > 0) kp.push(p) }
                racerGame.popups = kp
                racerCanvas.requestPaint()
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: arcade.activeGame = "hub" }
                }
                Text { text: "🏎️ SUPERCAR TURBO DASH"; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    visible: racerGame.turboTicks > 0
                    implicitHeight: 36; implicitWidth: 130; radius: 18; color: "#06B6D4"
                    Text { anchors.centerIn: parent; text: "⚡ TURBO!"; color: "#06101F"; font.bold: true; font.pixelSize: 15 }
                }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 150; radius: 20
                    color: Qt.rgba(0.96, 0.62, 0.04, 0.25); border.width: 1.5; border.color: "#FDE047"
                    Text { anchors.centerIn: parent; text: "★ " + racerGame.score + "  (Best " + racerGame.bestScore + ")"; color: "#FEF08A"; font.bold: true; font.pixelSize: 15 }
                }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 112; radius: 21
                    color: "#2563EB"; border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "↻ Reset"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: racerGame.reset() }
                }
            }

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                color: "#111827"; border.width: 2; border.color: "#FDE047"

                Canvas {
                    id: racerCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        // Grass & asphalt road
                        ctx.fillStyle = "#14532D"; ctx.fillRect(0, 0, w, h)
                        const roadL = w * 0.14, roadW = w * 0.72
                        ctx.fillStyle = "#1F2937"; ctx.fillRect(roadL, 0, roadW, h)
                        // Glowing curbs
                        ctx.fillStyle = "#F59E0B"; ctx.fillRect(roadL - 8, 0, 8, h); ctx.fillRect(roadL + roadW, 0, 8, h)
                        // Dashed lane dividers
                        ctx.strokeStyle = "rgba(255,255,255,0.55)"; ctx.lineWidth = 5
                        for (let div = 1; div <= 2; div++) {
                            const lx = roadL + (roadW / 3) * div
                            for (let y = racerGame.roadOffset - 72; y < h; y += 72) {
                                ctx.beginPath(); ctx.moveTo(lx, y); ctx.lineTo(lx, y + 36); ctx.stroke()
                            }
                        }
                        // Items (crisp vector stars, turbo lightning pads, & orange-white racing cones!)
                        for (let i = 0; i < racerGame.items.length; i++) {
                            const it = racerGame.items[i]
                            const ix = roadL + ((it.lane + 0.5) / 3) * roadW
                            if (it.kind === "star") {
                                ctx.fillStyle = "rgba(250, 204, 21, 0.25)"
                                ctx.beginPath(); ctx.arc(ix, it.y, 30, 0, Math.PI * 2); ctx.fill()
                                arcade.drawStar(ctx, ix, it.y, 24, "#FACC15", "#FEF9C3")
                            } else if (it.kind === "turbo") {
                                arcade.drawTurboPad(ctx, ix, it.y, 30)
                            } else {
                                arcade.drawCone(ctx, ix, it.y, 34)
                            }
                        }
                        // Floating ASCII score popups
                        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.font = "bold 22px sans-serif"
                        for (let p of racerGame.popups) {
                            ctx.save(); ctx.globalAlpha = Math.min(1, p.life / 16)
                            ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y); ctx.restore()
                        }
                        // Sleek Yellow Lamborghini!
                        const cx = roadL + racerGame.carX * roadW
                        const cy = h - 92 + (racerGame.bounceTicks > 0 ? Math.sin(racerGame.bounceTicks * 1.1) * 10 : 0)
                        ctx.save()
                        ctx.translate(cx, cy)
                        if (racerGame.turboTicks > 0) {
                            const fg = ctx.createLinearGradient(0, 34, 0, 92)
                            fg.addColorStop(0, "#38BDF8"); fg.addColorStop(0.5, "#EC4899"); fg.addColorStop(1, "rgba(250,204,21,0)")
                            ctx.fillStyle = fg
                            ctx.beginPath(); ctx.moveTo(-18, 36); ctx.lineTo(0, 92); ctx.lineTo(18, 36); ctx.fill()
                        }
                        // Headlight beams
                        ctx.fillStyle = "rgba(254, 240, 138, 0.22)"
                        ctx.beginPath(); ctx.moveTo(-20, -42); ctx.lineTo(-42, -130); ctx.lineTo(-4, -130); ctx.fill()
                        ctx.beginPath(); ctx.moveTo(20, -42); ctx.lineTo(4, -130); ctx.lineTo(42, -130); ctx.fill()
                        // Lambo body
                        ctx.fillStyle = "#FACC15"
                        ctx.beginPath()
                        ctx.moveTo(0, -48); ctx.lineTo(26, -24); ctx.lineTo(28, 36); ctx.lineTo(20, 44)
                        ctx.lineTo(-20, 44); ctx.lineTo(-28, 36); ctx.lineTo(-26, -24); ctx.closePath(); ctx.fill()
                        ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2; ctx.stroke()
                        // Tinted windshield & rear louvers
                        ctx.fillStyle = "#0F172A"
                        ctx.beginPath(); ctx.moveTo(-16, -16); ctx.lineTo(16, -16); ctx.lineTo(12, 6); ctx.lineTo(-12, 6); ctx.closePath(); ctx.fill()
                        ctx.fillRect(-14, 14, 28, 16)
                        // Rear spoiler
                        ctx.fillStyle = "#111827"; ctx.fillRect(-26, 36, 52, 7)
                        ctx.restore()
                    }
                }

                // Tap or drag any lane to steer!
                MouseArea {
                    anchors.fill: parent
                    function pickLane(mx) {
                        const rel = (mx - width * 0.14) / (width * 0.72)
                        racerGame.lane = Math.max(0, Math.min(2, Math.floor(rel * 3)))
                    }
                    onPressed: mouse => pickLane(mouse.x)
                    onPositionChanged: mouse => { if (pressed) pickLane(mouse.x) }
                }
            }
        }
    }

    // ==================== 3. ROCKET STAR COLLECTOR ====================
    Item {
        id: rocketGame
        anchors.fill: parent; anchors.margins: 14
        visible: arcade.activeGame === "rocket"
        property real rx: 140
        property real ry: 220
        property real targetX: 140
        property real targetY: 220
        property int score: 0
        property int bestScore: 0
        property var objs: []
        property int tick: 0

        function reset() {
            score = 0; objs = []; tick = 0
            rx = 140; targetX = 140
            ry = Math.max(160, rocketCanvas.height * 0.5); targetY = ry
        }

        Timer {
            interval: 16; repeat: true
            running: rocketGame.visible && arcade.visible
            onTriggered: {
                rocketGame.rx += (rocketGame.targetX - rocketGame.rx) * 0.22
                rocketGame.ry += (rocketGame.targetY - rocketGame.ry) * 0.22
                rocketGame.tick++
                const w = Math.max(400, rocketCanvas.width), h = Math.max(300, rocketCanvas.height)
                if (rocketGame.tick % 24 === 0) {
                    const roll = Math.random()
                    const kind = roll < 0.60 ? "star" : roll < 0.76 ? "rainbow" : "rock"
                    rocketGame.objs.push({ x: w + 30, y: 48 + Math.random() * (h - 96), vx: 4.5 + Math.random() * 3.0, kind: kind })
                }
                const kept = []
                for (let i = 0; i < rocketGame.objs.length; i++) {
                    const o = rocketGame.objs[i]
                    o.x -= o.vx
                    const dx = o.x - rocketGame.rx, dy = o.y - rocketGame.ry
                    if (dx * dx + dy * dy < 46 * 46) {
                        if (o.kind === "star") rocketGame.score += 10
                        else if (o.kind === "rainbow") rocketGame.score += 50
                        if (rocketGame.score > rocketGame.bestScore) rocketGame.bestScore = rocketGame.score
                        continue
                    }
                    if (o.x > -50) kept.push(o)
                }
                rocketGame.objs = kept
                rocketCanvas.requestPaint()
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: arcade.activeGame = "hub" }
                }
                Text { text: "🚀 ROCKET STAR COLLECTOR"; color: "#93C5FD"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 164; radius: 20
                    color: Qt.rgba(0.23, 0.51, 0.96, 0.28); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "★ " + rocketGame.score + "  (Best " + rocketGame.bestScore + ")"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 112; radius: 21
                    color: "#2563EB"; border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "↻ Reset"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: rocketGame.reset() }
                }
            }

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                color: "#05091B"; border.width: 2; border.color: "#60A5FA"
                Canvas {
                    id: rocketCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        const g = ctx.createLinearGradient(0, 0, w, h)
                        g.addColorStop(0, "#05091B"); g.addColorStop(1, "#172554")
                        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                        // Moving starfield
                        ctx.fillStyle = "rgba(255,255,255,0.75)"
                        for (let s = 0; s < 36; s++) {
                            const sx = (((s * 137) - rocketGame.tick * (1.2 + (s % 3))) % w + w) % w
                            const sy = ((s * 67) % Math.max(10, Math.floor(h)))
                            ctx.beginPath(); ctx.arc(sx, sy, (s % 2) + 1.2, 0, Math.PI * 2); ctx.fill()
                        }
                        // Collectibles & asteroids (crisp pure-vector sprites!)
                        for (let i = 0; i < rocketGame.objs.length; i++) {
                            const o = rocketGame.objs[i]
                            if (o.kind === "star") {
                                arcade.drawStar(ctx, o.x, o.y, 20, "#FACC15", "#FEF9C3")
                            } else if (o.kind === "rainbow") {
                                ctx.fillStyle = "rgba(236, 72, 153, 0.30)"
                                ctx.beginPath(); ctx.arc(o.x, o.y, 34, 0, Math.PI * 2); ctx.fill()
                                arcade.drawStar(ctx, o.x, o.y, 26, "#38BDF8", "#F472B6")
                            } else {
                                arcade.drawAsteroid(ctx, o.x, o.y, 24)
                            }
                        }
                        // Pure-vector animated rocket ship!
                        const flame = 22 + (rocketGame.tick % 8) * 3.5
                        arcade.drawVectorRocket(ctx, rocketGame.rx, rocketGame.ry, 32, flame)
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    onPressed: mouse => { rocketGame.targetX = mouse.x; rocketGame.targetY = mouse.y }
                    onPositionChanged: mouse => { if (pressed) { rocketGame.targetX = mouse.x; rocketGame.targetY = mouse.y } }
                }
            }
        }
    }

    // ==================== 4. COSMIC MEMORY MATCH ====================
    Item {
        id: memoryGame
        anchors.fill: parent; anchors.margins: 14
        visible: arcade.activeGame === "memory"
        property int pairCount: 6 // 3 (Easy), 6 (Medium), 8 (Big Kid)
        property var cards: []
        property var flippedIdx: []
        property int matchedPairs: 0
        property int moves: 0
        property bool lockBoard: false
        readonly property var iconPool: ["🚀", "🏎️", "🦖", "🪐", "⭐", "🤖", "🌈", "🛸"]

        function start(pairs) {
            pairCount = pairs
            matchedPairs = 0; moves = 0; flippedIdx = []; lockBoard = false
            const deck = []
            for (let i = 0; i < pairs; i++) {
                const ic = iconPool[i % iconPool.length]
                deck.push({ id: i * 2, icon: ic, flipped: false, matched: false })
                deck.push({ id: i * 2 + 1, icon: ic, flipped: false, matched: false })
            }
            for (let j = deck.length - 1; j > 0; j--) {
                const k = Math.floor(Math.random() * (j + 1))
                const tmp = deck[j]; deck[j] = deck[k]; deck[k] = tmp
            }
            cards = deck
        }

        function tapCard(index) {
            if (lockBoard) return
            const next = cards.slice()
            if (!next[index] || next[index].flipped || next[index].matched) return
            next[index] = Object.assign({}, next[index], { flipped: true })
            cards = next
            const fl = flippedIdx.concat([index])
            flippedIdx = fl
            if (fl.length === 2) {
                moves++
                const a = cards[fl[0]], b = cards[fl[1]]
                if (a.icon === b.icon) {
                    const mNext = cards.slice()
                    mNext[fl[0]] = Object.assign({}, mNext[fl[0]], { matched: true })
                    mNext[fl[1]] = Object.assign({}, mNext[fl[1]], { matched: true })
                    cards = mNext
                    matchedPairs++
                    flippedIdx = []
                } else {
                    lockBoard = true
                    unflipTimer.restart()
                }
            }
        }

        Timer {
            id: unflipTimer
            interval: 780
            onTriggered: {
                const next = memoryGame.cards.slice()
                for (let idx of memoryGame.flippedIdx) {
                    if (next[idx]) next[idx] = Object.assign({}, next[idx], { flipped: false })
                }
                memoryGame.cards = next
                memoryGame.flippedIdx = []
                memoryGame.lockBoard = false
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#DDD6FE"
                    Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: arcade.activeGame = "hub" }
                }
                Text { text: "🃏 COSMIC MEMORY"; color: "#DDD6FE"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Repeater {
                    model: [{ p: 3, lbl: "Easy (6)" }, { p: 6, lbl: "Medium (12)" }, { p: 8, lbl: "Big (16)" }]
                    delegate: Rectangle {
                        required property var modelData
                        implicitHeight: 38; implicitWidth: dTxt.implicitWidth + 24; radius: 19
                        color: memoryGame.pairCount === modelData.p ? "#8B5CF6" : Qt.rgba(1, 1, 1, 0.10)
                        border.width: 1.5; border.color: memoryGame.pairCount === modelData.p ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                        Text { id: dTxt; anchors.centerIn: parent; text: modelData.lbl; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                        KidsTapFeedback { onTapped: memoryGame.start(modelData.p) }
                    }
                }
                Rectangle {
                    implicitHeight: 38; implicitWidth: 112; radius: 19
                    color: "#22C55E"
                    Text { anchors.centerIn: parent; text: "★ " + memoryGame.matchedPairs + "/" + memoryGame.pairCount; color: "#06101F"; font.bold: true; font.pixelSize: 15 }
                }
            }

            Item {
                Layout.fillWidth: true; Layout.fillHeight: true
                GridLayout {
                    anchors.fill: parent
                    columns: memoryGame.pairCount === 3 ? 3 : 4
                    rowSpacing: 12; columnSpacing: 12
                    Repeater {
                        model: memoryGame.cards
                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            readonly property bool shown: modelData.flipped || modelData.matched
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: 20
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: modelData.matched ? "#22C55E" : shown ? "#3B82F6" : "#4C1D95" }
                                GradientStop { position: 1.0; color: modelData.matched ? "#15803D" : shown ? "#1D4ED8" : "#1E1B4B" }
                            }
                            border.width: modelData.matched ? 3 : 2
                            border.color: modelData.matched ? "#FEF08A" : shown ? "#93C5FD" : "#A78BFA"
                            Text {
                                anchors.centerIn: parent
                                text: shown ? modelData.icon : "✦"
                                color: "#FFFFFF"
                                font.pixelSize: shown ? 54 : 38
                            }
                            KidsTapFeedback { onTapped: memoryGame.tapCard(index) }
                        }
                    }
                }
                // Win Celebration Overlay
                Rectangle {
                    anchors.centerIn: parent; width: 400; height: 220; radius: 28
                    visible: memoryGame.matchedPairs > 0 && memoryGame.matchedPairs === memoryGame.pairCount
                    color: Qt.rgba(0.06, 0.11, 0.26, 0.96); border.width: 3; border.color: "#FDE047"
                    ColumnLayout {
                        anchors.centerIn: parent; spacing: 10
                        Text { Layout.alignment: Qt.AlignHCenter; text: "🎉 YOU DID IT! ★"; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 32; font.bold: true }
                        Text { Layout.alignment: Qt.AlignHCenter; text: "Matched all " + memoryGame.pairCount + " pairs in " + memoryGame.moves + " tries!"; color: "#DCEBFF"; font.pixelSize: 16 }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter; implicitWidth: 170; implicitHeight: 48; radius: 24; color: "#22C55E"
                            Text { anchors.centerIn: parent; text: "▶ Play Again"; color: "#06101F"; font.bold: true; font.pixelSize: 18 }
                            KidsTapFeedback { onTapped: memoryGame.start(memoryGame.pairCount) }
                        }
                    }
                }
            }
        }
    }

    // ==================== 5. ASTRA GLOW SIMON ====================
    Item {
        id: simonGame
        anchors.fill: parent; anchors.margins: 14
        visible: arcade.activeGame === "simon"
        property var sequence: []
        property int playStep: 0
        property int userStep: 0
        property int litPad: -1
        property bool showing: false
        property string statusMsg: "Watch the glowing lights!"
        property int level: 1

        function start() {
            sequence = [Math.floor(Math.random() * 4)]
            level = 1; userStep = 0
            playSequence()
        }

        function playSequence() {
            showing = true; playStep = 0; litPad = -1
            statusMsg = "Watch closely… (Level " + level + ")"
            simonShowTimer.restart()
        }

        function tapPad(padIdx) {
            if (showing) return
            litPad = padIdx
            padFlashOff.restart()
            if (sequence[userStep] === padIdx) {
                userStep++
                if (userStep >= sequence.length) {
                    statusMsg = "★ AWESOME! Rocket boosted to Level " + (level + 1) + "!"
                    level++
                    sequence = sequence.concat([Math.floor(Math.random() * 4)])
                    userStep = 0
                    showing = true
                    nextRoundTimer.restart()
                }
            } else {
                statusMsg = "Oops! Watch again & try Level " + level + "!"
                userStep = 0
                showing = true
                nextRoundTimer.restart()
            }
        }

        Timer {
            id: simonShowTimer; interval: 620; repeat: true
            onTriggered: {
                if (simonGame.playStep >= simonGame.sequence.length) {
                    stop(); simonGame.litPad = -1; simonGame.showing = false
                    simonGame.statusMsg = "Your turn! Tap the " + simonGame.sequence.length + " lights!"
                    return
                }
                simonGame.litPad = simonGame.sequence[simonGame.playStep]
                simonGame.playStep++
                padFlashOff.restart()
            }
        }
        Timer { id: padFlashOff; interval: 340; onTriggered: simonGame.litPad = -1 }
        Timer { id: nextRoundTimer; interval: 950; onTriggered: simonGame.playSequence() }

        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#F9A8D4"
                    Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: { simonShowTimer.stop(); arcade.activeGame = "hub" } }
                }
                Text { text: "✨ ASTRA GLOW SIMON"; color: "#F9A8D4"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { text: simonGame.statusMsg; color: "#FDE68A"; font.pixelSize: 17; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 122; radius: 21; color: "#EC4899"
                    Text { anchors.centerIn: parent; text: "↻ Restart"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: simonGame.start() }
                }
            }

            GridLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                columns: 2; rowSpacing: 16; columnSpacing: 16
                Repeater {
                    model: [
                        { idx: 0, icon: "🌟", label: "BLUE",   base: "#1D4ED8", lit: "#60A5FA" },
                        { idx: 1, icon: "🚀", label: "GREEN",  base: "#15803D", lit: "#4ADE80" },
                        { idx: 2, icon: "⚡", label: "GOLD",   base: "#B45309", lit: "#FDE047" },
                        { idx: 3, icon: "💖", label: "PINK",   base: "#BE185D", lit: "#F472B6" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool isLit: simonGame.litPad === modelData.idx
                        Layout.fillWidth: true; Layout.fillHeight: true
                        radius: 26
                        color: isLit ? modelData.lit : modelData.base
                        border.width: isLit ? 5 : 2
                        border.color: isLit ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.35)
                        Behavior on color { ColorAnimation { duration: 110 } }
                        ColumnLayout {
                            anchors.centerIn: parent; spacing: 6
                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: isLit ? 64 : 50 }
                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.label; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                        }
                        KidsTapFeedback { tapEnabled: !simonGame.showing; onTapped: simonGame.tapPad(modelData.idx) }
                    }
                }
            }
        }
    }

    // ==================== 6. NEON BUBBLE & PLANET POP ====================
    Item {
        id: bubbleGame
        anchors.fill: parent; anchors.margins: 14
        visible: arcade.activeGame === "bubbles"
        property int popped: 0
        property var bubbles: []
        property var sparks: []
        property int tick: 0
        readonly property var bubbleColors: ["#38BDF8", "#4ADE80", "#FACC15", "#F472B6", "#A78BFA", "#FB923C"]
        readonly property var bubbleIcons: ["⭐", "🪐", "🌙", "🚀", "🎈", "✨"]

        function reset() { popped = 0; bubbles = []; sparks = []; tick = 0 }

        function popAt(mx, my) {
            const kept = []
            let hit = false
            for (let i = 0; i < bubbles.length; i++) {
                const b = bubbles[i]
                const dx = b.x - mx, dy = b.y - my
                if (!hit && dx * dx + dy * dy <= (b.r + 16) * (b.r + 16)) {
                    hit = true
                    popped += b.bonus ? 5 : 1
                    for (let p = 0; p < 10; p++) {
                        const ang = (Math.PI * 2 / 10) * p
                        sparks.push({ x: b.x, y: b.y, vx: Math.cos(ang) * 5, vy: Math.sin(ang) * 5, c: b.c, life: 18 })
                    }
                    continue
                }
                kept.push(b)
            }
            bubbles = kept
        }

        Timer {
            interval: 16; repeat: true
            running: bubbleGame.visible && arcade.visible
            onTriggered: {
                bubbleGame.tick++
                const w = Math.max(400, bubbleCanvas.width), h = Math.max(300, bubbleCanvas.height)
                if (bubbleGame.tick % 20 === 0 && bubbleGame.bubbles.length < 18) {
                    const bonus = Math.random() < 0.14
                    const r = bonus ? 48 : (32 + Math.random() * 18)
                    bubbleGame.bubbles.push({
                        x: r + Math.random() * (w - r * 2),
                        y: h + r,
                        vy: bonus ? 3.4 : (1.6 + Math.random() * 1.8),
                        r: r,
                        c: bonus ? "#FDE047" : bubbleGame.bubbleColors[Math.floor(Math.random() * bubbleGame.bubbleColors.length)],
                        icon: bonus ? "🌟" : bubbleGame.bubbleIcons[Math.floor(Math.random() * bubbleGame.bubbleIcons.length)],
                        bonus: bonus
                    })
                }
                const nb = []
                for (let b of bubbleGame.bubbles) {
                    b.y -= b.vy
                    b.x += Math.sin(b.y * 0.025) * 0.8
                    if (b.y > -b.r - 10) nb.push(b)
                }
                bubbleGame.bubbles = nb
                const ns = []
                for (let sp of bubbleGame.sparks) {
                    sp.x += sp.vx; sp.y += sp.vy; sp.life--
                    if (sp.life > 0) ns.push(sp)
                }
                bubbleGame.sparks = ns
                bubbleCanvas.requestPaint()
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "← All Games"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: arcade.activeGame = "hub" }
                }
                Text { text: "🎈 NEON BUBBLE POP"; color: "#86EFAC"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 150; radius: 20
                    color: Qt.rgba(0.06, 0.72, 0.50, 0.30); border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "Popped: " + bubbleGame.popped + " ★"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 16 }
                }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 112; radius: 21; color: "#10B981"
                    Text { anchors.centerIn: parent; text: "↻ Reset"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: bubbleGame.reset() }
                }
            }

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                color: "#060B1E"; border.width: 2; border.color: "#34D399"
                Canvas {
                    id: bubbleCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.fillStyle = "#060B1E"; ctx.fillRect(0, 0, width, height)
                        ctx.textAlign = "center"; ctx.textBaseline = "middle"
                        for (let b of bubbleGame.bubbles) {
                            ctx.save()
                            ctx.globalAlpha = 0.28
                            ctx.fillStyle = b.c
                            ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill()
                            ctx.globalAlpha = 0.95
                            ctx.strokeStyle = b.c; ctx.lineWidth = 3.5
                            ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.stroke()
                            // Glossy bubble reflection highlight
                            ctx.fillStyle = "rgba(255,255,255,0.45)"
                            ctx.beginPath(); ctx.arc(b.x - b.r * 0.34, b.y - b.r * 0.34, b.r * 0.20, 0, Math.PI * 2); ctx.fill()
                            // Pure vector icon inside bubble
                            if (b.bonus || b.icon === "⭐" || b.icon === "✨") {
                                arcade.drawStar(ctx, b.x, b.y, b.r * 0.48, "#FDE047", "#FFFFFF")
                            } else if (b.icon === "🪐") {
                                arcade.drawPlanet(ctx, b.x, b.y, b.r * 0.56, b.c)
                            } else if (b.icon === "🚀") {
                                arcade.drawVectorRocket(ctx, b.x, b.y, b.r * 0.46, 0)
                            } else {
                                ctx.fillStyle = "#FFFFFF"
                                ctx.beginPath(); ctx.arc(b.x, b.y, b.r * 0.36, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#060B1E"
                                ctx.beginPath(); ctx.arc(b.x + b.r * 0.14, b.y - b.r * 0.08, b.r * 0.30, 0, Math.PI * 2); ctx.fill()
                            }
                            ctx.restore()
                        }
                        for (let sp of bubbleGame.sparks) {
                            ctx.save()
                            ctx.globalAlpha = sp.life / 18
                            ctx.fillStyle = sp.c
                            ctx.beginPath(); ctx.arc(sp.x, sp.y, 6, 0, Math.PI * 2); ctx.fill()
                            ctx.restore()
                        }
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    onPressed: mouse => bubbleGame.popAt(mouse.x, mouse.y)
                    onPositionChanged: mouse => { if (pressed) bubbleGame.popAt(mouse.x, mouse.y) }
                }
            }
        }
    }
}
