import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: studio
    required property var core
    signal backRequested()

    // 10 Magic Brushes & FX
    property string activeTool: "glow" // paint | glow | rainbow | lightning | flame | glitter | firework | fill | sticker | eraser
    property string activeSticker: "eyes" // eyes | rocket | car | dino | robot | crown | star | bolt | flame | planet
    property string activeColor: "#38BDF8"
    property int brushSize: 14
    property int symmetryMode: 1 // 1 | 2 | 4 | 8
    property string paperMode: "night" // night | white | space | garage | launchpad | blueprint
    property string coloringPage: "none" // none | lambo | monster | rocket | dino | robot | shark | dragon | castle | space | track
    property bool discoPulse: false
    property int pulseTick: 0
    property bool replaying: false
    property int replayLimit: -1

    property var ops: []
    property var redoStack: []
    property var curOp: null
    property int rainbowIdx: 0
    property string statusBanner: ""

    // 100% Free Local Animated Magic Poster ("Bring My Drawing to Life!") state
    property bool magicModalOpen: false
    property string magicStyle: "space" // space | comic | fireworks | storybook
    property string magicSnapUrl: ""
    property real magicTime: 0.0
    readonly property string childUpper: {
        const p = (core && core.juniorState && core.juniorState.profile) ? core.juniorState.profile : ({})
        return String(p.child_name || "Jensen").toUpperCase()
    }

    readonly property var paletteColors: [
        "#EF4444", "#F97316", "#FACC15", "#22C55E",
        "#06B6D4", "#3B82F6", "#A855F7", "#EC4899",
        "#FFFFFF", "#94A3B8", "#78350F", "#111827"
    ]
    readonly property var rainbowCycle: [
        "#EF4444", "#F97316", "#FACC15", "#4ADE80", "#38BDF8", "#818CF8", "#EC4899"
    ]

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 2
    border.color: Qt.rgba(0.98, 0.75, 0.14, 0.58)

    onPaperModeChanged: artCanvas.requestPaint()
    onColoringPageChanged: artCanvas.requestPaint()
    onSymmetryModeChanged: artCanvas.requestPaint()
    onDiscoPulseChanged: artCanvas.requestPaint()

    Timer {
        interval: 90
        running: studio.visible && studio.discoPulse
        repeat: true
        onTriggered: { studio.pulseTick++; artCanvas.requestPaint() }
    }

    Timer {
        id: replayTimer
        interval: 95
        repeat: true
        onTriggered: {
            if (!studio.replaying) { stop(); return }
            studio.replayLimit++
            artCanvas.requestPaint()
            if (studio.replayLimit >= studio.ops.length) {
                studio.replaying = false
                studio.replayLimit = -1
                stop()
                artCanvas.requestPaint()
            }
        }
    }

    Timer {
        id: bannerClear
        interval: 2800
        onTriggered: studio.statusBanner = ""
    }

    Connections {
        target: studio.core
        function onJuniorArtworkSaved(ok, message) {
            studio.statusBanner = ok ? ("✓ " + message) : ("⚠ " + message)
            bannerClear.restart()
        }
    }

    Timer {
        interval: 33
        running: studio.visible && studio.magicModalOpen
        repeat: true
        onTriggered: {
            studio.magicTime += 0.055
            magicPosterCanvas.requestPaint()
        }
    }

    function openMagicWand() {
        magicSnapUrl = artCanvas.toDataURL("image/png")
        magicTime = 0.0
        magicModalOpen = true
        magicPosterCanvas.requestPaint()
        if (core && core.speakKids) core.speakKids("Whoa! Look at your drawing come to life!")
    }

    function saveMagicPoster() {
        if (!core || !core.saveJuniorArtwork) {
            magicModalOpen = false
            return
        }
        const titles = {
            space: "✨ Space Adventure Poster",
            comic: "✨ Super Comic Cover",
            fireworks: "✨ Neon Firework Show",
            storybook: "✨ Golden Storybook Poster"
        }
        const url = magicPosterCanvas.toDataURL("image/png")
        if (url && url.length > 32) {
            core.saveJuniorArtwork(titles[magicStyle] || "✨ Magic Poster", url)
            if (core.speakKids) core.speakKids("Awesome! Saved your magic poster to My Stuff!")
        }
        magicModalOpen = false
    }

    function startReplay() {
        if (!ops.length || replaying) return
        replaying = true
        replayLimit = 0
        replayTimer.interval = Math.max(45, Math.min(200, Math.floor(2400 / ops.length)))
        replayTimer.restart()
        if (core && core.speakKids) core.speakKids("Watch me draw!")
    }

    function undoOp() {
        if (!ops.length) return
        const next = ops.slice()
        const popped = next.pop()
        const nextRedo = redoStack.slice()
        nextRedo.push(popped)
        ops = next
        redoStack = nextRedo
        artCanvas.requestPaint()
    }

    function redoOp() {
        if (!redoStack.length) return
        const nextRedo = redoStack.slice()
        const restored = nextRedo.pop()
        const next = ops.slice()
        next.push(restored)
        ops = next
        redoStack = nextRedo
        artCanvas.requestPaint()
    }

    function clearCanvas() {
        replaying = false; replayTimer.stop(); replayLimit = -1
        ops = []; redoStack = []; curOp = null
        artCanvas.requestPaint()
    }

    function saveDrawing() {
        if (!core || !core.saveJuniorArtwork) {
            statusBanner = "Save ready on connected tablet"
            bannerClear.restart()
            return
        }
        statusBanner = "Saving..."
        const url = artCanvas.toDataURL("image/png")
        if (url && url.length > 32) {
            core.saveJuniorArtwork("Jensen's Masterpiece", url)
        } else {
            statusBanner = "Could not export drawing"
            bannerClear.restart()
        }
    }

    function mirroredPts(p, w, h, sym) {
        const cx = w / 2, cy = h / 2, dx = p.x - cx, dy = p.y - cy
        if (sym === 1) return [p]
        if (sym === 2) return [p, { x: cx - dx, y: p.y }]
        if (sym === 4) return [p, { x: cx - dx, y: p.y }, { x: p.x, y: cy - dy }, { x: cx - dx, y: cy - dy }]
        const out = []
        for (let i = 0; i < 8; i++) {
            const a = i * (Math.PI / 4)
            out.push({ x: cx + dx * Math.cos(a) - dy * Math.sin(a), y: cy + dx * Math.sin(a) + dy * Math.cos(a) })
        }
        return out
    }

    function hexToRgba(hex) {
        const h = String(hex || "#38BDF8").replace("#", "")
        const n = parseInt(h, 16)
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255, 255]
    }

    function floodFill(ctx, w, h, sx, sy, fillHex) {
        const x0 = Math.floor(sx), y0 = Math.floor(sy)
        if (x0 < 0 || y0 < 0 || x0 >= w || y0 >= h) return
        const img = ctx.getImageData(0, 0, w, h)
        const d = img.data
        const idx0 = (y0 * w + x0) * 4
        const tr = d[idx0], tg = d[idx0 + 1], tb = d[idx0 + 2], ta = d[idx0 + 3]
        const frgb = hexToRgba(fillHex)
        const fr = frgb[0], fg = frgb[1], fb = frgb[2], fa = frgb[3]
        if (Math.abs(tr - fr) < 12 && Math.abs(tg - fg) < 12 && Math.abs(tb - fb) < 12 && Math.abs(ta - fa) < 12) return
        const tol = 48
        const seen = new Uint8Array(w * h)
        const stack = [x0, y0]
        let guard = 0
        while (stack.length > 0 && guard++ < w * h) {
            const y = stack.pop()
            const x = stack.pop()
            let lx = x
            while (lx >= 0) {
                const p = y * w + lx, pi = p * 4
                if (seen[p] || Math.abs(d[pi] - tr) > tol || Math.abs(d[pi + 1] - tg) > tol || Math.abs(d[pi + 2] - tb) > tol || Math.abs(d[pi + 3] - ta) > tol) break
                lx--
            }
            lx++
            let spanUp = false, spanDown = false
            while (lx < w) {
                const p = y * w + lx, pi = p * 4
                if (seen[p] || Math.abs(d[pi] - tr) > tol || Math.abs(d[pi + 1] - tg) > tol || Math.abs(d[pi + 2] - tb) > tol || Math.abs(d[pi + 3] - ta) > tol) break
                seen[p] = 1
                d[pi] = fr; d[pi + 1] = fg; d[pi + 2] = fb; d[pi + 3] = fa
                if (y > 0) {
                    const pu = (y - 1) * w + lx, pui = pu * 4
                    const mu = !seen[pu] && Math.abs(d[pui] - tr) <= tol && Math.abs(d[pui + 1] - tg) <= tol && Math.abs(d[pui + 2] - tb) <= tol && Math.abs(d[pui + 3] - ta) <= tol
                    if (!spanUp && mu) { stack.push(lx, y - 1); spanUp = true } else if (spanUp && !mu) spanUp = false
                }
                if (y < h - 1) {
                    const pd = (y + 1) * w + lx, pdi = pd * 4
                    const md = !seen[pd] && Math.abs(d[pdi] - tr) <= tol && Math.abs(d[pdi + 1] - tg) <= tol && Math.abs(d[pdi + 2] - tb) <= tol && Math.abs(d[pdi + 3] - ta) <= tol
                    if (!spanDown && md) { stack.push(lx, y + 1); spanDown = true } else if (spanDown && !md) spanDown = false
                }
                lx++
            }
        }
        ctx.putImageData(img, 0, 0)
    }

    function drawSticker(ctx, kind, x, y, r, col) {
        ctx.save()
        ctx.translate(x, y)
        if (kind === "eyes") {
            for (let sx of [-r * 0.56, r * 0.56]) {
                ctx.fillStyle = "#FFFFFF"; ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 3
                ctx.beginPath(); ctx.arc(sx, 0, r * 0.54, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                ctx.fillStyle = "#090D16"
                ctx.beginPath(); ctx.arc(sx + r * 0.14, r * 0.06, r * 0.24, 0, Math.PI * 2); ctx.fill()
                ctx.fillStyle = "#FFFFFF"
                ctx.beginPath(); ctx.arc(sx + r * 0.20, -r * 0.04, r * 0.09, 0, Math.PI * 2); ctx.fill()
            }
        } else if (kind === "star") {
            ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5
            ctx.beginPath()
            for (let i = 0; i < 10; i++) {
                const a = i * Math.PI / 5 - Math.PI / 2, rad = i % 2 === 0 ? r : r * 0.45
                if (i === 0) ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad)
                else ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad)
            }
            ctx.closePath(); ctx.fill(); ctx.stroke()
        } else if (kind === "rocket") {
            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(-r * 0.28, r * 0.6); ctx.lineTo(0, r * 1.15); ctx.lineTo(r * 0.28, r * 0.6); ctx.closePath(); ctx.fill()
            ctx.fillStyle = "#EF4444"
            ctx.beginPath(); ctx.moveTo(-r * 0.36, r * 0.2); ctx.lineTo(-r * 0.78, r * 0.72); ctx.lineTo(-r * 0.36, r * 0.62); ctx.closePath(); ctx.fill()
            ctx.beginPath(); ctx.moveTo(r * 0.36, r * 0.2); ctx.lineTo(r * 0.78, r * 0.72); ctx.lineTo(r * 0.36, r * 0.62); ctx.closePath(); ctx.fill()
            ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.moveTo(0, -r * 0.95); ctx.quadraticCurveTo(r * 0.48, -r * 0.3, r * 0.38, r * 0.65); ctx.lineTo(-r * 0.38, r * 0.65); ctx.quadraticCurveTo(-r * 0.48, -r * 0.3, 0, -r * 0.95); ctx.closePath(); ctx.fill()
            ctx.fillStyle = col; ctx.beginPath(); ctx.arc(0, -r * 0.1, r * 0.24, 0, Math.PI * 2); ctx.fill(); ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2; ctx.stroke()
        } else if (kind === "car") {
            ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2
            ctx.beginPath(); ctx.moveTo(-r, r * 0.2); ctx.lineTo(-r * 0.9, -r * 0.12); ctx.lineTo(-r * 0.35, -r * 0.48); ctx.lineTo(r * 0.25, -r * 0.48); ctx.lineTo(r * 0.95, -r * 0.05); ctx.lineTo(r, r * 0.25); ctx.closePath(); ctx.fill(); ctx.stroke()
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.fill(); ctx.beginPath(); ctx.arc(r * 0.54, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.fill()
            ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.fill(); ctx.beginPath(); ctx.arc(r * 0.54, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.fill()
        } else if (kind === "crown") {
            ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FEF9C3"; ctx.lineWidth = 2.5
            ctx.beginPath(); ctx.moveTo(-r * 0.85, r * 0.55); ctx.lineTo(-r * 0.92, -r * 0.45); ctx.lineTo(-r * 0.38, r * 0.05); ctx.lineTo(0, -r * 0.65); ctx.lineTo(r * 0.38, r * 0.05); ctx.lineTo(r * 0.92, -r * 0.45); ctx.lineTo(r * 0.85, r * 0.55); ctx.closePath(); ctx.fill(); ctx.stroke()
            ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(0, r * 0.22, r * 0.14, 0, Math.PI * 2); ctx.fill()
        } else if (kind === "bolt") {
            ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2.5
            ctx.beginPath(); ctx.moveTo(r * 0.18, -r * 0.92); ctx.lineTo(-r * 0.52, r * 0.05); ctx.lineTo(0, r * 0.05); ctx.lineTo(-r * 0.22, r * 0.92); ctx.lineTo(r * 0.55, -r * 0.12); ctx.lineTo(r * 0.04, -r * 0.12); ctx.closePath(); ctx.fill(); ctx.stroke()
        } else if (kind === "flame") {
            ctx.fillStyle = "#F97316"
            ctx.beginPath(); ctx.moveTo(0, -r); ctx.quadraticCurveTo(r * 0.85, -r * 0.1, r * 0.58, r * 0.68); ctx.quadraticCurveTo(0, r, -r * 0.58, r * 0.68); ctx.quadraticCurveTo(-r * 0.85, -r * 0.1, 0, -r); ctx.closePath(); ctx.fill()
            ctx.fillStyle = "#FEF08A"
            ctx.beginPath(); ctx.moveTo(0, -r * 0.45); ctx.quadraticCurveTo(r * 0.42, r * 0.1, r * 0.26, r * 0.65); ctx.quadraticCurveTo(0, r * 0.85, -r * 0.26, r * 0.65); ctx.quadraticCurveTo(-r * 0.42, r * 0.1, 0, -r * 0.45); ctx.closePath(); ctx.fill()
        } else if (kind === "planet") {
            ctx.fillStyle = col; ctx.beginPath(); ctx.arc(0, 0, r * 0.62, 0, Math.PI * 2); ctx.fill()
            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4
            ctx.beginPath(); ctx.ellipse(-r * 1.15, -r * 0.34, r * 2.30, r * 0.68); ctx.stroke()
        } else if (kind === "dino") {
            ctx.fillStyle = col; ctx.strokeStyle = "#DCFCE7"; ctx.lineWidth = 2.2
            ctx.beginPath(); ctx.ellipse(-r * 0.65, -r * 0.14, r * 1.10, r * 0.72); ctx.fill(); ctx.stroke()
            ctx.beginPath(); ctx.arc(r * 0.48, -r * 0.38, r * 0.32, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
            ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(r * 0.58, -r * 0.46, r * 0.09, 0, Math.PI * 2); ctx.fill()
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(r * 0.60, -r * 0.46, r * 0.04, 0, Math.PI * 2); ctx.fill()
        } else {
            ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5
            ctx.fillRect(-r * 0.58, -r * 0.52, r * 1.16, r * 1.0); ctx.strokeRect(-r * 0.58, -r * 0.52, r * 1.16, r * 1.0)
            ctx.beginPath(); ctx.moveTo(0, -r * 0.52); ctx.lineTo(0, -r * 0.85); ctx.stroke()
            ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.arc(0, -r * 0.9, r * 0.14, 0, Math.PI * 2); ctx.fill()
            ctx.fillStyle = "#38BDF8"; ctx.fillRect(-r * 0.36, -r * 0.22, r * 0.24, r * 0.22); ctx.fillRect(r * 0.12, -r * 0.22, r * 0.24, r * 0.22)
            ctx.fillStyle = "#0F172A"; ctx.fillRect(-r * 0.32, r * 0.16, r * 0.64, r * 0.14)
        }
        ctx.restore()
    }

    function drawColoring(ctx, page, w, h, darkPaper) {
        if (page === "none") return
        ctx.save()
        ctx.strokeStyle = darkPaper ? "rgba(241, 245, 249, 0.92)" : "#0F172A"
        ctx.lineWidth = 4.5; ctx.lineCap = "round"; ctx.lineJoin = "round"
        const cx = w / 2, cy = h / 2, s = Math.min(w / 720, h / 460)
        ctx.translate(cx, cy); ctx.scale(s, s)
        if (page === "lambo") {
            ctx.beginPath(); ctx.moveTo(-240, 48); ctx.lineTo(-246, 2); ctx.lineTo(-210, -24); ctx.lineTo(-105, -42); ctx.lineTo(-40, -82); ctx.lineTo(36, -82); ctx.lineTo(138, -28); ctx.lineTo(222, -8); ctx.quadraticCurveTo(254, 8, 248, 48); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-88, -32); ctx.lineTo(-34, -72); ctx.lineTo(30, -72); ctx.lineTo(116, -30); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-228, -24); ctx.lineTo(-238, -68); ctx.lineTo(-182, -62); ctx.lineTo(-188, -28); ctx.stroke()
            ctx.beginPath(); ctx.arc(-138, 52, 46, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(-138, 52, 24, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(142, 52, 46, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(142, 52, 24, 0, Math.PI * 2); ctx.stroke()
        } else if (page === "monster") {
            ctx.beginPath(); ctx.moveTo(-210, 12); ctx.lineTo(-210, -56); ctx.lineTo(-96, -56); ctx.lineTo(-68, -118); ctx.lineTo(74, -118); ctx.lineTo(112, -52); ctx.lineTo(212, -40); ctx.lineTo(212, 12); ctx.closePath(); ctx.stroke()
            ctx.strokeRect(-56, -104, 118, 48)
            ctx.beginPath(); ctx.arc(-125, 62, 74, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(-125, 62, 34, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(125, 62, 74, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(125, 62, 34, 0, Math.PI * 2); ctx.stroke()
        } else if (page === "rocket") {
            ctx.beginPath(); ctx.moveTo(0, -172); ctx.quadraticCurveTo(78, -82, 62, 108); ctx.lineTo(-62, 108); ctx.quadraticCurveTo(-78, -82, 0, -172); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-54, -76); ctx.lineTo(54, -76); ctx.stroke()
            ctx.beginPath(); ctx.arc(0, -18, 34, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-62, 28); ctx.lineTo(-124, 124); ctx.lineTo(-62, 108); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(62, 28); ctx.lineTo(124, 124); ctx.lineTo(62, 108); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-36, 108); ctx.lineTo(0, 178); ctx.lineTo(36, 108); ctx.closePath(); ctx.stroke()
        } else if (page === "dino") {
            ctx.beginPath(); ctx.ellipse(-126, -30, 216, 132); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(54, -14); ctx.lineTo(94, -76); ctx.lineTo(166, -76); ctx.lineTo(176, -34); ctx.lineTo(116, -24); ctx.lineTo(82, 18); ctx.stroke()
            ctx.beginPath(); ctx.arc(130, -56, 10, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-120, 26); ctx.lineTo(-235, 76); ctx.lineTo(-110, 74); ctx.closePath(); ctx.stroke()
            ctx.strokeRect(-58, 96, 36, 68); ctx.strokeRect(24, 96, 36, 68)
        } else if (page === "robot") {
            ctx.strokeRect(-86, -148, 172, 104); ctx.strokeRect(-108, -32, 216, 146)
            ctx.beginPath(); ctx.moveTo(0, -148); ctx.lineTo(0, -184); ctx.stroke()
            ctx.beginPath(); ctx.arc(0, -192, 14, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(-38, -98, 22, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(38, -98, 22, 0, Math.PI * 2); ctx.stroke()
            ctx.strokeRect(-56, 4, 112, 68); ctx.strokeRect(-162, -16, 54, 106); ctx.strokeRect(108, -16, 54, 106)
            ctx.strokeRect(-72, 114, 52, 68); ctx.strokeRect(20, 114, 52, 68)
        } else if (page === "shark") {
            ctx.beginPath(); ctx.moveTo(210, 0); ctx.quadraticCurveTo(100, -86, -80, -48); ctx.lineTo(-190, -102); ctx.lineTo(-152, 0); ctx.lineTo(-194, 98); ctx.lineTo(-80, 48); ctx.quadraticCurveTo(100, 86, 210, 0); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-10, -64); ctx.lineTo(-54, -144); ctx.lineTo(44, -64); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.arc(124, -16, 12, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(186, 14); ctx.lineTo(132, 34); ctx.lineTo(118, 16); ctx.stroke()
        } else if (page === "dragon") {
            ctx.beginPath(); ctx.ellipse(-105, -18, 210, 124); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-24, -12); ctx.lineTo(-136, -134); ctx.lineTo(-44, -68); ctx.lineTo(12, -142); ctx.lineTo(48, -16); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.arc(130, -56, 42, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-104, 48); ctx.quadraticCurveTo(-210, 86, -242, 18); ctx.stroke()
        } else if (page === "castle") {
            ctx.strokeRect(-130, -32, 260, 168); ctx.strokeRect(-208, -96, 78, 232); ctx.strokeRect(130, -96, 78, 232)
            ctx.beginPath(); ctx.moveTo(-218, -96); ctx.lineTo(-169, -172); ctx.lineTo(-120, -96); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(120, -96); ctx.lineTo(169, -172); ctx.lineTo(218, -96); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(-48, 136); ctx.lineTo(-48, 48); ctx.arc(0, 48, 48, Math.PI, 0); ctx.lineTo(48, 136); ctx.closePath(); ctx.stroke()
        } else if (page === "space") {
            ctx.beginPath(); ctx.arc(-155, -80, 56, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(54, 24, 68, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.ellipse(-82, -14, 272, 76); ctx.stroke()
            ctx.beginPath(); ctx.arc(204, -92, 34, 0, Math.PI * 2); ctx.stroke()
        } else if (page === "track") {
            ctx.beginPath(); ctx.ellipse(-260, -146, 520, 292); ctx.stroke()
            ctx.beginPath(); ctx.ellipse(-152, -68, 304, 136); ctx.stroke()
            ctx.strokeRect(-14, 68, 28, 78)
        }
        ctx.restore()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        // ==================== TOP STUDIO ACTION BAR ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 7

            Text { text: "🎨 CREATE"; color: "#FDE68A"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }

            Rectangle {
                implicitHeight: 36; implicitWidth: 50; radius: 18
                color: Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
                opacity: studio.ops.length > 0 ? 1.0 : 0.40
                Text { anchors.centerIn: parent; text: "↩"; color: "#FFFFFF"; font.pixelSize: 16; font.bold: true }
                KidsTapFeedback { tapEnabled: studio.ops.length > 0; onTapped: studio.undoOp() }
            }
            Rectangle {
                implicitHeight: 36; implicitWidth: 50; radius: 18
                color: Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
                opacity: studio.redoStack.length > 0 ? 1.0 : 0.40
                Text { anchors.centerIn: parent; text: "↪"; color: "#FFFFFF"; font.pixelSize: 16; font.bold: true }
                KidsTapFeedback { tapEnabled: studio.redoStack.length > 0; onTapped: studio.redoOp() }
            }
            Rectangle {
                implicitHeight: 36; implicitWidth: 96; radius: 18
                color: studio.replaying ? "#2563EB" : Qt.rgba(1, 1, 1, 0.12)
                border.width: 1; border.color: "#93C5FD"
                Text { anchors.centerIn: parent; text: "🎬 Replay"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                KidsTapFeedback { onTapped: studio.startReplay() }
            }
            Rectangle {
                implicitHeight: 36; implicitWidth: 88; radius: 18
                color: studio.discoPulse ? "#9333EA" : Qt.rgba(1, 1, 1, 0.12)
                border.width: studio.discoPulse ? 2 : 1; border.color: studio.discoPulse ? "#FDE047" : "#C4B5FD"
                Text { anchors.centerIn: parent; text: "🪩 Pulse"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                KidsTapFeedback { onTapped: studio.discoPulse = !studio.discoPulse }
            }

            Item { Layout.fillWidth: true }
            Text { visible: studio.statusBanner.length > 0; text: studio.statusBanner; color: "#4ADE80"; font.pixelSize: 13; font.bold: true }

            // MAGIC WAND ("Bring My Drawing to Life!")
            Rectangle {
                implicitHeight: 40; implicitWidth: 168; radius: 20
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#EC4899" }
                    GradientStop { position: 1.0; color: "#7C3AED" }
                }
                border.width: 2; border.color: "#FDE047"
                Text { anchors.centerIn: parent; text: "🪄 Bring to Life!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 15; font.bold: true }
                KidsTapFeedback {
                    onTapped: studio.openMagicWand()
                }
            }

            Rectangle {
                implicitHeight: 38; implicitWidth: 46; radius: 19
                color: Qt.rgba(0.94, 0.27, 0.27, 0.30); border.width: 1; border.color: "#FCA5A5"
                Text { anchors.centerIn: parent; text: "🗑"; font.pixelSize: 16 }
                KidsTapFeedback { onTapped: studio.clearCanvas() }
            }
            Rectangle {
                implicitHeight: 40; implicitWidth: 96; radius: 20
                color: "#22C55E"; border.width: 1.5; border.color: "#86EFAC"
                Text { anchors.centerIn: parent; text: "💾 Save"; color: "#052E16"; font.pixelSize: 14; font.bold: true }
                KidsTapFeedback { onTapped: studio.saveDrawing() }
            }
        }

        // ==================== MAIN STUDIO WORKSPACE (FIXED LEFT RAIL + BIG CANVAS) ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // Left Scrollable Supercharged Tool Rail (Strictly clamped width!)
            Flickable {
                Layout.fillHeight: true
                Layout.fillWidth: false
                Layout.preferredWidth: 264
                Layout.minimumWidth: 264
                Layout.maximumWidth: 264
                contentWidth: 264
                contentHeight: toolCol.implicitHeight + 12
                clip: true

                Column {
                    id: toolCol
                    width: 260
                    spacing: 7

                    Text { text: "MAGIC BRUSHES & FX"; color: "#FDE68A"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Grid {
                        columns: 2; spacing: 5; width: 260
                        Repeater {
                            model: [
                                { k: "paint", l: "🖌 Paint" }, { k: "glow", l: "✨ Glow" },
                                { k: "rainbow", l: "🌈 Rainbow" }, { k: "lightning", l: "⚡ Bolt" },
                                { k: "flame", l: "🔥 Fire" }, { k: "glitter", l: "💎 Glitter" },
                                { k: "firework", l: "🎆 Boom" }, { k: "fill", l: "🪣 Fill" },
                                { k: "sticker", l: "⭐ Stickers" }, { k: "eraser", l: "🧽 Erase" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.activeTool === modelData.k
                                width: 126; height: 31; radius: 11
                                color: sel ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 12; font.bold: true }
                                KidsTapFeedback { onTapped: studio.activeTool = modelData.k }
                            }
                        }
                    }

                    Text { visible: studio.activeTool === "sticker"; text: "STICKER PACK"; color: "#F9A8D4"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Grid {
                        visible: studio.activeTool === "sticker"
                        columns: 2; spacing: 5; width: 260
                        Repeater {
                            model: [
                                { k: "eyes", l: "👀 Googly Eyes" }, { k: "rocket", l: "🚀 Rocket" },
                                { k: "car", l: "🏎️ Supercar" }, { k: "dino", l: "🦖 Dino" },
                                { k: "robot", l: "🤖 Robot" }, { k: "crown", l: "👑 Crown" },
                                { k: "star", l: "★ Star" }, { k: "bolt", l: "⚡ Bolt" },
                                { k: "flame", l: "🔥 Flame" }, { k: "planet", l: "🪐 Planet" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.activeSticker === modelData.k
                                width: 126; height: 29; radius: 10
                                color: sel ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.09)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 11; font.bold: true }
                                KidsTapFeedback { onTapped: studio.activeSticker = modelData.k }
                            }
                        }
                    }

                    Text { text: "🪞 MIRROR SYMMETRY"; color: "#C4B5FD"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Row {
                        spacing: 5
                        Repeater {
                            model: [{ v: 1, l: "Off" }, { v: 2, l: "2×" }, { v: 4, l: "4×" }, { v: 8, l: "8×" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.symmetryMode === modelData.v
                                width: 61; height: 30; radius: 10
                                color: sel ? "#8B5CF6" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 12; font.bold: true }
                                KidsTapFeedback { onTapped: studio.symmetryMode = modelData.v }
                            }
                        }
                    }

                    Text { text: "BRUSH SIZE"; color: "#93C5FD"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Row {
                        spacing: 5
                        Repeater {
                            model: [{ v: 6, l: "S" }, { v: 14, l: "M" }, { v: 24, l: "L" }, { v: 38, l: "XL" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.brushSize === modelData.v
                                width: 61; height: 30; radius: 10
                                color: sel ? "#2563EB" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 12; font.bold: true }
                                KidsTapFeedback { onTapped: studio.brushSize = modelData.v }
                            }
                        }
                    }

                    Text { text: "SCENES & BACKDROPS"; color: "#93C5FD"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Grid {
                        columns: 3; spacing: 5; width: 260
                        Repeater {
                            model: [
                                { k: "night", l: "🌙 Night" }, { k: "white", l: "📄 White" }, { k: "space", l: "🌌 Space" },
                                { k: "garage", l: "🏎️ Garag" }, { k: "launchpad", l: "🚀 Pad" }, { k: "blueprint", l: "📐 Grid" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.paperMode === modelData.k
                                width: 83; height: 29; radius: 10
                                color: sel ? "#7C3AED" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 11; font.bold: true }
                                KidsTapFeedback { onTapped: studio.paperMode = modelData.k }
                            }
                        }
                    }

                    Text { text: "COLORING BOOK (10 PAGES)"; color: "#FDE68A"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.3 }
                    Grid {
                        columns: 3; spacing: 5; width: 260
                        Repeater {
                            model: [
                                { k: "none", l: "Blank" }, { k: "lambo", l: "🏎️ Lambo" }, { k: "monster", l: "🛻 Truck" },
                                { k: "rocket", l: "🚀 Rkt" }, { k: "dino", l: "🦖 Dino" }, { k: "robot", l: "🤖 Bot" },
                                { k: "shark", l: "🦈 Shark" }, { k: "dragon", l: "🐉 Drag" }, { k: "castle", l: "🏰 Castl" },
                                { k: "space", l: "🪐 Space" }, { k: "track", l: "🏁 Track" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.coloringPage === modelData.k
                                width: 83; height: 28; radius: 10
                                color: sel ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFFFFF"; font.pixelSize: 11; font.bold: true }
                                KidsTapFeedback { onTapped: studio.coloringPage = modelData.k }
                            }
                        }
                    }
                }
            }

            // Right Expansive Drawing Canvas + Always-Visible Paint Palette Dock!
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 8

                Rectangle {
                    id: canvasCaptureRoot
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 22
                    clip: true
                    color: studio.paperMode === "white" ? "#F8FAFC" : "#0F172A"
                    border.width: 2
                    border.color: "#FDE68A"

                // Scene backdrop image behind canvas when Space/Garage/Launchpad selected
                Image {
                    anchors.fill: parent
                    visible: studio.paperMode === "space" || studio.paperMode === "garage" || studio.paperMode === "launchpad"
                    source: studio.paperMode === "space" ? Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg")
                          : studio.paperMode === "garage" ? Qt.resolvedUrl("../assets/kids/kids_garage_bg.jpg")
                          : studio.paperMode === "launchpad" ? Qt.resolvedUrl("../assets/kids/kids_launchpad_bg.jpg")
                          : ""
                    fillMode: Image.PreserveAspectCrop
                }

                Canvas {
                    id: artCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        const darkPaper = studio.paperMode !== "white"
                        const hasImgBg = studio.paperMode === "space" || studio.paperMode === "garage" || studio.paperMode === "launchpad"

                        if (hasImgBg) {
                            ctx.clearRect(0, 0, w, h)
                        } else if (studio.paperMode === "white") {
                            ctx.fillStyle = "#F8FAFC"; ctx.fillRect(0, 0, w, h)
                        } else if (studio.paperMode === "blueprint") {
                            ctx.fillStyle = "#0B2545"; ctx.fillRect(0, 0, w, h)
                            ctx.strokeStyle = "rgba(56, 189, 248, 0.20)"; ctx.lineWidth = 1
                            for (let x = 0; x < w; x += 28) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke() }
                            for (let y = 0; y < h; y += 28) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke() }
                        } else {
                            ctx.fillStyle = "#0F172A"; ctx.fillRect(0, 0, w, h)
                        }

                        // Draw coloring outline first so Magic Paint Bucket fills cleanly inside lines!
                        studio.drawColoring(ctx, studio.coloringPage, w, h, darkPaper)

                        const pulse = 0.8 + 0.4 * Math.sin(studio.pulseTick * 0.45)
                        const limit = studio.replayLimit >= 0 ? Math.min(studio.replayLimit, studio.ops.length) : studio.ops.length

                        for (let i = 0; i < limit; i++) {
                            const op = studio.ops[i]
                            const sym = op.sym || 1
                            if (op.kind === "fill") {
                                studio.floodFill(ctx, w, h, op.x, op.y, op.col)
                            } else if (op.kind === "sticker") {
                                const mps = studio.mirroredPts({ x: op.x, y: op.y }, w, h, sym)
                                for (let p of mps) studio.drawSticker(ctx, op.sticker, p.x, p.y, op.sz * 2.1, op.col)
                            } else if (op.kind === "firework") {
                                const mps = studio.mirroredPts({ x: op.x, y: op.y }, w, h, sym)
                                for (let c of mps) {
                                    ctx.save()
                                    for (let ray of op.rays) {
                                        ctx.strokeStyle = ray.col; ctx.lineWidth = ray.w * (studio.discoPulse ? pulse : 1)
                                        ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + ray.dx, c.y + ray.dy); ctx.stroke()
                                        ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(c.x + ray.dx, c.y + ray.dy, ray.w * 0.9, 0, Math.PI * 2); ctx.fill()
                                    }
                                    ctx.restore()
                                }
                            } else if (op.kind === "glitter") {
                                ctx.save()
                                for (let g of op.gems) {
                                    const mps = studio.mirroredPts(g, w, h, sym)
                                    const rr = g.r * (studio.discoPulse ? (0.75 + 0.45 * Math.abs(Math.sin(studio.pulseTick * 0.5 + g.ph))) : 1)
                                    ctx.fillStyle = g.col
                                    for (let p of mps) {
                                        ctx.beginPath()
                                        ctx.moveTo(p.x, p.y - rr); ctx.lineTo(p.x + rr * 0.35, p.y - rr * 0.35)
                                        ctx.lineTo(p.x + rr, p.y); ctx.lineTo(p.x + rr * 0.35, p.y + rr * 0.35)
                                        ctx.lineTo(p.x, p.y + rr); ctx.lineTo(p.x - rr * 0.35, p.y + rr * 0.35)
                                        ctx.lineTo(p.x - rr, p.y); ctx.lineTo(p.x - rr * 0.35, p.y - rr * 0.35)
                                        ctx.closePath(); ctx.fill()
                                    }
                                }
                                ctx.restore()
                            } else if (op.pts && op.pts.length > 0) {
                                const branches = []
                                for (let b = 0; b < sym; b++) branches.push([])
                                for (let p of op.pts) {
                                    const mps = studio.mirroredPts(p, w, h, sym)
                                    for (let b = 0; b < mps.length; b++) branches[b].push(mps[b])
                                }
                                for (let pts of branches) {
                                    ctx.save()
                                    ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    if (op.kind === "lightning") {
                                        ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = op.sz * (studio.discoPulse ? 1.15 * pulse : 0.95)
                                        ctx.beginPath()
                                        for (let k = 0; k < pts.length; k++) {
                                            const j = (k % 2 === 0 ? 6 : -6)
                                            if (k === 0) ctx.moveTo(pts[k].x, pts[k].y)
                                            else ctx.lineTo(pts[k].x + j, pts[k].y - j)
                                        }
                                        ctx.stroke()
                                        ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = Math.max(2, op.sz * 0.32); ctx.stroke()
                                    } else if (op.kind === "flame") {
                                        ctx.strokeStyle = "#EF4444"; ctx.lineWidth = op.sz * 1.45
                                        ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
                                        ctx.strokeStyle = "#F97316"; ctx.lineWidth = op.sz * 0.95; ctx.stroke()
                                        ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = op.sz * 0.45; ctx.stroke()
                                    } else {
                                        if (op.kind === "glow" || op.kind === "rainbow") {
                                            ctx.globalAlpha = 0.28
                                            ctx.strokeStyle = op.col; ctx.lineWidth = op.sz * (studio.discoPulse ? 2.4 * pulse : 2.1)
                                            ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
                                            ctx.globalAlpha = 1.0
                                        }
                                        ctx.strokeStyle = op.kind === "eraser" ? (studio.paperMode === "white" ? "#F8FAFC" : "#0F172A") : op.col
                                        ctx.lineWidth = op.kind === "eraser" ? op.sz * 1.9 : op.sz
                                        ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
                                    }
                                    ctx.restore()
                                }
                            }
                        }

                        // Re-stroke crisp coloring outline on top
                        studio.drawColoring(ctx, studio.coloringPage, w, h, darkPaper)

                        // Subtle symmetry mirror guides
                        if (studio.symmetryMode > 1 && !studio.replaying) {
                            ctx.save(); ctx.strokeStyle = "rgba(56, 189, 248, 0.25)"; ctx.lineWidth = 1.5
                            ctx.beginPath(); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h); ctx.stroke()
                            if (studio.symmetryMode >= 4) { ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke() }
                            ctx.restore()
                        }
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    onPressed: mouse => {
                        if (studio.replaying) return
                        studio.redoStack = []
                        const p = { x: mouse.x, y: mouse.y }
                        const next = studio.ops.slice()
                        if (studio.activeTool === "fill") {
                            next.push({ kind: "fill", x: p.x, y: p.y, col: studio.activeColor })
                            studio.ops = next; artCanvas.requestPaint(); return
                        }
                        if (studio.activeTool === "sticker") {
                            next.push({ kind: "sticker", sticker: studio.activeSticker, x: p.x, y: p.y, col: studio.activeColor, sz: studio.brushSize, sym: studio.symmetryMode })
                            studio.ops = next; artCanvas.requestPaint(); return
                        }
                        if (studio.activeTool === "firework") {
                            const rays = []
                            const fcols = [studio.activeColor, "#FEF08A", "#38BDF8", "#EC4899", "#4ADE80"]
                            for (let i = 0; i < 16; i++) {
                                const a = (i / 16) * Math.PI * 2 + Math.random() * 0.2
                                const len = studio.brushSize * (1.8 + Math.random() * 2.4)
                                rays.push({ dx: Math.cos(a) * len, dy: Math.sin(a) * len, w: 2 + Math.random() * 3, col: fcols[i % fcols.length] })
                            }
                            next.push({ kind: "firework", x: p.x, y: p.y, col: studio.activeColor, rays: rays, sym: studio.symmetryMode })
                            studio.ops = next; artCanvas.requestPaint(); return
                        }
                        if (studio.activeTool === "glitter") {
                            const op = { kind: "glitter", gems: [], sym: studio.symmetryMode }
                            next.push(op); studio.curOp = op; studio.ops = next
                        } else {
                            const col = studio.activeTool === "rainbow"
                                ? studio.rainbowCycle[(studio.rainbowIdx++) % studio.rainbowCycle.length]
                                : studio.activeColor
                            const op = { kind: studio.activeTool, col: col, sz: studio.brushSize, pts: [p], sym: studio.symmetryMode }
                            next.push(op); studio.curOp = op; studio.ops = next
                        }
                        artCanvas.requestPaint()
                    }
                    onPositionChanged: mouse => {
                        if (!pressed || !studio.curOp || studio.replaying) return
                        const p = { x: mouse.x, y: mouse.y }
                        if (studio.curOp.kind === "glitter") {
                            const cols = [studio.activeColor, "#FEF08A", "#FFFFFF", "#38BDF8", "#F472B6"]
                            for (let i = 0; i < 4; i++) {
                                studio.curOp.gems.push({
                                    x: p.x + (Math.random() - 0.5) * studio.brushSize * 2.8,
                                    y: p.y + (Math.random() - 0.5) * studio.brushSize * 2.8,
                                    r: 4 + Math.random() * 7,
                                    col: cols[Math.floor(Math.random() * cols.length)],
                                    ph: Math.random() * 6
                                })
                            }
                        } else if (studio.curOp.kind === "rainbow") {
                            studio.curOp.pts.push(p)
                            if (studio.curOp.pts.length >= 6) {
                                const col = studio.rainbowCycle[(studio.rainbowIdx++) % studio.rainbowCycle.length]
                                const next = studio.ops.slice()
                                const op = { kind: "rainbow", col: col, sz: studio.brushSize, pts: [p], sym: studio.symmetryMode }
                                next.push(op); studio.curOp = op; studio.ops = next
                            }
                        } else {
                            studio.curOp.pts.push(p)
                        }
                        artCanvas.requestPaint()
                    }
                    onReleased: studio.curOp = null
                }
            }

                // Always-visible bottom Paint Color Swatches Row (zero scrolling!)
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42
                    spacing: 9
                    Item { Layout.fillWidth: true }
                    Repeater {
                        model: studio.paletteColors
                        delegate: Rectangle {
                            required property string modelData
                            readonly property bool sel: studio.activeColor === modelData && studio.activeTool !== "eraser"
                            width: sel ? 42 : 34; height: width; radius: width / 2; color: modelData
                            border.width: sel ? 3.5 : 1.8; border.color: "#FFFFFF"
                            KidsTapFeedback {
                                activeRadius: parent.radius
                                onTapped: {
                                    studio.activeColor = modelData
                                    if (studio.activeTool === "eraser") studio.activeTool = "paint"
                                }
                            }
                        }
                    }
                    Item { Layout.fillWidth: true }
                }
            }
        }
    }

    // Hidden image loader for drawing snapshot inside Magic Poster Canvas
    Image {
        id: magicSnapImg
        visible: false
        source: studio.magicSnapUrl
        onStatusChanged: if (status === Image.Ready) magicPosterCanvas.requestPaint()
    }
    Image {
        id: magicSpaceImg
        visible: false
        source: Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg")
        onStatusChanged: if (status === Image.Ready && studio.magicModalOpen) magicPosterCanvas.requestPaint()
    }

    // ==================== 100% FREE LOCAL ANIMATED MAGIC POSTER OVERLAY ====================
    Rectangle {
        visible: studio.magicModalOpen
        anchors.fill: parent
        radius: 24
        color: Qt.rgba(0.02, 0.04, 0.12, 0.94)
        z: 35

        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width - 44, 860)
            height: Math.min(parent.height - 34, 540)
            radius: 26
            color: "#0F172A"
            border.width: 2.5
            border.color: "#FDE047"

            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 10

                // Header
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text {
                        text: "🪄 IT CAME TO LIFE! ✨"
                        color: "#FDE047"; font.family: Theme.display; font.pixelSize: 23; font.bold: true
                    }
                    Item { Layout.fillWidth: true }
                    Rectangle {
                        implicitWidth: 38; implicitHeight: 38; radius: 19; color: Qt.rgba(1, 1, 1, 0.12)
                        Text { anchors.centerIn: parent; text: "✕"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 16 }
                        KidsTapFeedback { activeRadius: 19; onTapped: studio.magicModalOpen = false }
                    }
                }

                // 4 Live Animated Magic World Switcher Pills
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Repeater {
                        model: [
                            { k: "space",     l: "🚀 Space Adventure" },
                            { k: "comic",     l: "💥 Comic Cover" },
                            { k: "fireworks", l: "🎆 Firework Show" },
                            { k: "storybook", l: "📖 Storybook Poster" }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool sel: studio.magicStyle === modelData.k
                            Layout.fillWidth: true; implicitHeight: 38; radius: 19
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: sel ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10) }
                                GradientStop { position: 1.0; color: sel ? "#7C3AED" : Qt.rgba(1, 1, 1, 0.05) }
                            }
                            border.width: sel ? 2 : 1; border.color: sel ? "#FDE047" : Qt.rgba(1, 1, 1, 0.22)
                            Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                            KidsTapFeedback { onTapped: { studio.magicStyle = modelData.k; magicPosterCanvas.requestPaint() } }
                        }
                    }
                }

                // Live 60fps Animated Magic Poster Stage!
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                    color: "#060A1D"; border.width: 2; border.color: "#FDE047"

                    Canvas {
                        id: magicPosterCanvas
                        anchors.fill: parent
                        onPaint: {
                            const ctx = getContext("2d")
                            const w = width, h = height, t = studio.magicTime
                            const mode = studio.magicStyle
                            const child = studio.childUpper
                            ctx.clearRect(0, 0, w, h)

                            if (mode === "space") {
                                if (magicSpaceImg.status === Image.Ready) {
                                    ctx.drawImage(magicSpaceImg, 0, 0, w, h)
                                } else {
                                    ctx.fillStyle = "#060B24"; ctx.fillRect(0, 0, w, h)
                                }
                                // Flying warp stars
                                ctx.fillStyle = "#FFFFFF"
                                for (let i = 0; i < 36; i++) {
                                    const sx = (((i * 97) - t * 68 * (1 + (i % 3) * 0.4)) % w + w) % w
                                    const sy = (i * 53) % Math.max(10, Math.floor(h))
                                    ctx.globalAlpha = 0.5 + 0.5 * Math.sin(t * 4 + i)
                                    ctx.beginPath(); ctx.arc(sx, sy, (i % 2) + 1.5, 0, Math.PI * 2); ctx.fill()
                                }
                                ctx.globalAlpha = 1.0
                                // Floating drawing with twin plasma rocket flames beneath!
                                const bobX = Math.sin(t * 1.1) * 18, bobY = Math.cos(t * 1.8) * 10
                                const dw = w * 0.62, dh = h * 0.62
                                const dx = (w - dw) / 2 + bobX, dy = (h - dh) / 2 - 8 + bobY
                                const fl = 38 + Math.sin(t * 16) * 12
                                const fg = ctx.createLinearGradient(w / 2 + bobX, dy + dh, w / 2 + bobX, dy + dh + fl)
                                fg.addColorStop(0, "#FFFFFF"); fg.addColorStop(0.35, "#38BDF8"); fg.addColorStop(0.8, "#EC4899"); fg.addColorStop(1, "rgba(236,72,153,0)")
                                ctx.fillStyle = fg
                                ctx.beginPath(); ctx.moveTo(w / 2 + bobX - 30, dy + dh - 4); ctx.lineTo(w / 2 + bobX, dy + dh + fl); ctx.lineTo(w / 2 + bobX + 30, dy + dh - 4); ctx.closePath(); ctx.fill()
                                if (magicSnapImg.status === Image.Ready) ctx.drawImage(magicSnapImg, dx, dy, dw, dh)
                                ctx.strokeStyle = "#7DD3FC"; ctx.lineWidth = 4; ctx.strokeRect(dx, dy, dw, dh)
                            } else if (mode === "comic") {
                                // Spinning superhero sunburst
                                ctx.fillStyle = "#FACC15"; ctx.fillRect(0, 0, w, h)
                                ctx.save(); ctx.translate(w / 2, h / 2); ctx.rotate(t * 0.25)
                                for (let i = 0; i < 16; i++) {
                                    ctx.fillStyle = i % 2 === 0 ? "#EF4444" : "#F59E0B"
                                    ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, w, i * Math.PI / 8, (i + 0.5) * Math.PI / 8); ctx.closePath(); ctx.fill()
                                }
                                ctx.restore()
                                const dw = w * 0.68, dh = h * 0.64, dx = (w - dw) / 2, dy = h * 0.23
                                ctx.fillStyle = "#0F172A"; ctx.fillRect(dx - 8, dy - 8, dw + 16, dh + 16)
                                if (magicSnapImg.status === Image.Ready) ctx.drawImage(magicSnapImg, dx, dy, dw, dh)
                                ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 5; ctx.strokeRect(dx - 4, dy - 4, dw + 8, dh + 8)
                                // Comic masthead
                                ctx.fillStyle = "#1D4ED8"; ctx.fillRect(w * 0.14, 12, w * 0.72, 44)
                                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3; ctx.strokeRect(w * 0.14, 12, w * 0.72, 44)
                                ctx.fillStyle = "#FEF08A"; ctx.font = "bold 22px sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"
                                ctx.fillText("SUPER " + child + " COMICS #1", w / 2, 34)
                                // Bouncing POW! starburst badge
                                const ps = 1.0 + Math.sin(t * 5) * 0.08
                                ctx.save(); ctx.translate(w - 78, h - 56); ctx.scale(ps, ps); ctx.rotate(-0.14)
                                ctx.fillStyle = "#EC4899"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 3
                                ctx.beginPath()
                                for (let i = 0; i < 16; i++) {
                                    const a = i * Math.PI / 8, r = i % 2 === 0 ? 48 : 28
                                    if (i === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r)
                                    else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r)
                                }
                                ctx.closePath(); ctx.fill(); ctx.stroke()
                                ctx.fillStyle = "#FEF08A"; ctx.font = "bold 18px sans-serif"; ctx.fillText("POW!", 0, 2)
                                ctx.restore()
                            } else if (mode === "fireworks") {
                                const g = ctx.createLinearGradient(0, 0, 0, h)
                                g.addColorStop(0, "#050716"); g.addColorStop(1, "#1E1B4B")
                                ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                                // Sweeping spotlights
                                const beamCols = ["rgba(56,189,248,0.28)", "rgba(236,72,153,0.28)", "rgba(250,204,21,0.24)"]
                                for (let i = 0; i < 3; i++) {
                                    ctx.save(); ctx.translate(w * (0.2 + i * 0.3), h); ctx.rotate(Math.sin(t * 1.2 + i * 2) * 0.45)
                                    const sg = ctx.createLinearGradient(0, 0, 0, -h * 1.2)
                                    sg.addColorStop(0, beamCols[i]); sg.addColorStop(1, "rgba(0,0,0,0)")
                                    ctx.fillStyle = sg; ctx.beginPath(); ctx.moveTo(-20, 0); ctx.lineTo(-110, -h * 1.2); ctx.lineTo(110, -h * 1.2); ctx.lineTo(20, 0); ctx.closePath(); ctx.fill()
                                    ctx.restore()
                                }
                                const dw = w * 0.64, dh = h * 0.68, dx = (w - dw) / 2, dy = (h - dh) / 2
                                if (magicSnapImg.status === Image.Ready) ctx.drawImage(magicSnapImg, dx, dy, dw, dh)
                                ctx.strokeStyle = studio.rainbowCycle[Math.floor(t * 4) % studio.rainbowCycle.length]
                                ctx.lineWidth = 5; ctx.strokeRect(dx, dy, dw, dh)
                                // Bursting fireworks!
                                const fcols = ["#38BDF8", "#EC4899", "#FACC15", "#4ADE80", "#A855F7", "#F97316"]
                                for (let b = 0; b < 6; b++) {
                                    const prog = (t * 0.7 + b * 1.1) % 1.4
                                    if (prog < 1.0) {
                                        const bx = (0.14 + (b % 3) * 0.36) * w
                                        const by = (0.20 + Math.floor(b / 3) * 0.56) * h
                                        const rad = prog * 54
                                        ctx.save(); ctx.globalAlpha = 1.0 - prog; ctx.strokeStyle = fcols[b]; ctx.lineWidth = 3
                                        for (let r = 0; r < 12; r++) {
                                            const a = (r / 12) * Math.PI * 2
                                            ctx.beginPath(); ctx.moveTo(bx + Math.cos(a) * rad * 0.35, by + Math.sin(a) * rad * 0.35)
                                            ctx.lineTo(bx + Math.cos(a) * rad, by + Math.sin(a) * rad); ctx.stroke()
                                        }
                                        ctx.restore()
                                    }
                                }
                            } else {
                                // Golden Storybook Poster
                                const g = ctx.createRadialGradient(w / 2, h / 2, 20, w / 2, h / 2, w * 0.7)
                                g.addColorStop(0, "#312E81"); g.addColorStop(0.6, "#1E1B4B"); g.addColorStop(1, "#0B1026")
                                ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                                ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 5; ctx.strokeRect(12, 12, w - 24, h - 24)
                                ctx.strokeStyle = "rgba(254,240,138,0.5)"; ctx.lineWidth = 2; ctx.strokeRect(22, 22, w - 44, h - 44)
                                const dw = w * 0.68, dh = h * 0.64, dx = (w - dw) / 2, dy = 34
                                if (magicSnapImg.status === Image.Ready) ctx.drawImage(magicSnapImg, dx, dy, dw, dh)
                                ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 3; ctx.strokeRect(dx, dy, dw, dh)
                                // Drifting golden firefly dust motes
                                for (let i = 0; i < 20; i++) {
                                    const fx = (w * 0.1 + (i * 89) % Math.max(10, Math.floor(w * 0.8))) + Math.sin(t * 2 + i) * 14
                                    const fy = (h * 0.1 + (i * 47) % Math.max(10, Math.floor(h * 0.8))) + Math.cos(t * 1.7 + i) * 10
                                    ctx.fillStyle = "rgba(254, 240, 138, " + (0.4 + 0.6 * Math.abs(Math.sin(t * 3 + i))).toFixed(2) + ")"
                                    ctx.beginPath(); ctx.arc(fx, fy, 3.2, 0, Math.PI * 2); ctx.fill()
                                }
                                ctx.fillStyle = "#B45309"; ctx.fillRect(w * 0.20, h - 52, w * 0.60, 34)
                                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2; ctx.strokeRect(w * 0.20, h - 52, w * 0.60, 34)
                                ctx.fillStyle = "#FEF9C3"; ctx.font = "bold 17px serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"
                                ctx.fillText(child + "'S MASTERPIECE", w / 2, h - 35)
                            }
                        }
                    }
                }

                // Bottom Save / Close Row
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Item { Layout.fillWidth: true }
                    Rectangle {
                        implicitHeight: 44; implicitWidth: 156; radius: 22
                        color: Qt.rgba(1, 1, 1, 0.12); border.width: 1.5; border.color: "#93C5FD"
                        Text { anchors.centerIn: parent; text: "Keep Drawing"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                        KidsTapFeedback { onTapped: studio.magicModalOpen = false }
                    }
                    Rectangle {
                        implicitHeight: 44; implicitWidth: 226; radius: 22
                        color: "#22C55E"; border.width: 2; border.color: "#86EFAC"
                        Text { anchors.centerIn: parent; text: "💾 Save Magic Poster!"; color: "#052E16"; font.bold: true; font.pixelSize: 16 }
                        KidsTapFeedback { onTapped: studio.saveMagicPoster() }
                    }
                }
            }
        }
    }
}
