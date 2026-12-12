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
    property bool replaying: false
    property int replayLimit: -1

    property var ops: []
    property var redoStack: []
    property var curOp: null
    property var lastPt: null
    property int rainbowIdx: 0
    property string statusBanner: ""
    property bool fillBusy: false
    property bool saveBusy: false

    // Incremental Canvas paint state (O(1) live drawing -> zero Android ANR/freeze!)
    property bool needsFullRedraw: true
    property var pendingIncrements: []

    // 100% Free Local GPU-Animated Magic Poster ("Bring My Drawing to Life!") state
    property bool magicModalOpen: false
    property string magicStyle: "space" // space | comic | fireworks | storybook
    property string magicSnapUrl: ""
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

    function requestFullRedraw() {
        needsFullRedraw = true
        pendingIncrements = []
        artCanvas.requestPaint()
    }

    onPaperModeChanged: requestFullRedraw()
    onColoringPageChanged: requestFullRedraw()
    onSymmetryModeChanged: requestFullRedraw()

    Timer {
        id: replayTimer
        interval: 95
        repeat: true
        onTriggered: {
            if (!studio.replaying) { stop(); return }
            studio.replayLimit++
            studio.requestFullRedraw()
            if (studio.replayLimit >= studio.ops.length) {
                studio.replaying = false
                studio.replayLimit = -1
                stop()
                studio.requestFullRedraw()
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
            studio.saveBusy = false
            studio.statusBanner = ok ? ("✓ " + message) : ("⚠ " + message)
            bannerClear.restart()
        }
    }

    function openMagicWand() {
        if (magicModalOpen) return
        if (core && core.kidsTempArtPath) {
            canvasCaptureRoot.grabToImage(function(res) {
                const path = core.kidsTempArtPath("magic_snap")
                if (res && res.saveToFile(path)) {
                    studio.magicSnapUrl = "file://" + path
                } else {
                    studio.magicSnapUrl = artCanvas.toDataURL("image/png")
                }
                studio.magicModalOpen = true
                if (core && core.speakKids) core.speakKids("Whoa! Look at your drawing come to life!")
            })
        } else {
            magicSnapUrl = artCanvas.toDataURL("image/png")
            magicModalOpen = true
            if (core && core.speakKids) core.speakKids("Whoa! Look at your drawing come to life!")
        }
    }

    function saveMagicPoster() {
        if (saveBusy) return
        if (!core || (!core.saveJuniorArtworkFile && !core.saveJuniorArtwork)) {
            magicModalOpen = false
            return
        }
        saveBusy = true
        const titles = {
            space: "✨ Space Adventure Poster",
            comic: "✨ Super Comic Cover",
            fireworks: "✨ Neon Firework Show",
            storybook: "✨ Golden Storybook Poster"
        }
        const title = titles[magicStyle] || "✨ Magic Poster"
        if (core.kidsTempArtPath && core.saveJuniorArtworkFile) {
            magicStageRoot.grabToImage(function(res) {
                const path = core.kidsTempArtPath("poster")
                if (res && res.saveToFile(path)) {
                    core.saveJuniorArtworkFile(title, path)
                    if (core.speakKids) core.speakKids("Awesome! Saved your magic poster to My Stuff!")
                } else {
                    studio.saveBusy = false
                }
                studio.magicModalOpen = false
            })
        } else {
            saveBusy = false
            magicModalOpen = false
        }
    }

    function startReplay() {
        if (!ops.length || replaying) return
        replaying = true
        replayLimit = 0
        replayTimer.interval = Math.max(55, Math.min(200, Math.floor(2400 / ops.length)))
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
        requestFullRedraw()
    }

    function redoOp() {
        if (!redoStack.length) return
        const nextRedo = redoStack.slice()
        const restored = nextRedo.pop()
        const next = ops.slice()
        next.push(restored)
        ops = next
        redoStack = nextRedo
        requestFullRedraw()
    }

    function clearCanvas() {
        replaying = false; replayTimer.stop(); replayLimit = -1
        ops = []; redoStack = []; curOp = null; lastPt = null
        requestFullRedraw()
    }

    function saveDrawing() {
        if (saveBusy) return
        if (!core || (!core.saveJuniorArtworkFile && !core.saveJuniorArtwork)) {
            statusBanner = "Save ready on connected tablet"
            bannerClear.restart()
            return
        }
        saveBusy = true
        statusBanner = "Saving..."
        if (core.kidsTempArtPath && core.saveJuniorArtworkFile) {
            canvasCaptureRoot.grabToImage(function(res) {
                const path = core.kidsTempArtPath("drawing")
                if (res && res.saveToFile(path)) {
                    core.saveJuniorArtworkFile("Jensen's Masterpiece", path)
                } else {
                    studio.saveBusy = false
                    studio.statusBanner = "Could not export drawing"
                    bannerClear.restart()
                }
            })
        } else {
            const url = artCanvas.toDataURL("image/png")
            if (url && url.length > 32) {
                core.saveJuniorArtwork("Jensen's Masterpiece", url)
            } else {
                saveBusy = false
                statusBanner = "Could not export drawing"
                bannerClear.restart()
            }
        }
    }

    function triggerNativeFill(px, py) {
        if (fillBusy || artCanvas.width <= 4 || artCanvas.height <= 4) return
        if (!core || !core.kidsTempArtPath || !core.kidsFloodFillFile) {
            statusBanner = "Fill ready on tablet"
            bannerClear.restart()
            return
        }
        fillBusy = true
        const nx = Math.max(0.0, Math.min(0.999, px / artCanvas.width))
        const ny = Math.max(0.0, Math.min(0.999, py / artCanvas.height))
        const fillCol = activeColor
        artCanvas.grabToImage(function(res) {
            const inPath = core.kidsTempArtPath("fill_in")
            if (!res || !res.saveToFile(inPath)) {
                studio.fillBusy = false
                return
            }
            const outUrl = core.kidsFloodFillFile(inPath, nx, ny, fillCol)
            studio.fillBusy = false
            if (!outUrl || !outUrl.length) return
            const next = studio.ops.slice()
            next.push({ kind: "baked", url: outUrl })
            if (next.length > 180) next.shift()
            studio.ops = next
            artCanvas.loadImage(outUrl)
            studio.requestFullRedraw()
        })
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

    function drawStrokeBranch(ctx, kind, col, sz, pts) {
        if (!pts || !pts.length) return
        ctx.save()
        ctx.lineCap = "round"; ctx.lineJoin = "round"
        if (pts.length === 1) {
            ctx.fillStyle = kind === "eraser" ? (paperMode === "white" ? "#F8FAFC" : "#0F172A") : (kind === "lightning" ? "#38BDF8" : kind === "flame" ? "#F97316" : col)
            ctx.beginPath(); ctx.arc(pts[0].x, pts[0].y, Math.max(2, sz * 0.55), 0, Math.PI * 2); ctx.fill()
            ctx.restore(); return
        }
        if (kind === "lightning") {
            ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = sz * 0.95
            ctx.beginPath()
            for (let k = 0; k < pts.length; k++) {
                const j = (k % 2 === 0 ? 5 : -5)
                if (k === 0) ctx.moveTo(pts[k].x, pts[k].y)
                else ctx.lineTo(pts[k].x + j, pts[k].y - j)
            }
            ctx.stroke()
            ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = Math.max(2, sz * 0.32); ctx.stroke()
        } else if (kind === "flame") {
            ctx.strokeStyle = "#EF4444"; ctx.lineWidth = sz * 1.45
            ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
            ctx.strokeStyle = "#F97316"; ctx.lineWidth = sz * 0.95; ctx.stroke()
            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = sz * 0.45; ctx.stroke()
        } else {
            if (kind === "glow" || kind === "rainbow") {
                ctx.globalAlpha = 0.28
                ctx.strokeStyle = col; ctx.lineWidth = sz * 2.05
                ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
                ctx.globalAlpha = 1.0
            }
            ctx.strokeStyle = kind === "eraser" ? (paperMode === "white" ? "#F8FAFC" : "#0F172A") : col
            ctx.lineWidth = kind === "eraser" ? sz * 1.9 : sz
            ctx.beginPath(); for (let k = 0; k < pts.length; k++) { if (k === 0) ctx.moveTo(pts[k].x, pts[k].y); else ctx.lineTo(pts[k].x, pts[k].y) } ctx.stroke()
        }
        ctx.restore()
    }

    function drawGem(ctx, g, w, h, sym) {
        const mps = mirroredPts(g, w, h, sym)
        const rr = g.r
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

    function drawSingleOp(ctx, op, w, h) {
        const sym = op.sym || 1
        if (op.kind === "baked") {
            if (artCanvas.isImageLoaded(op.url)) {
                ctx.drawImage(op.url, 0, 0, w, h)
            }
        } else if (op.kind === "sticker") {
            const mps = mirroredPts({ x: op.x, y: op.y }, w, h, sym)
            for (let p of mps) drawSticker(ctx, op.sticker, p.x, p.y, op.sz * 2.1, op.col)
        } else if (op.kind === "firework") {
            const mps = mirroredPts({ x: op.x, y: op.y }, w, h, sym)
            for (let c of mps) {
                ctx.save()
                for (let ray of op.rays) {
                    ctx.strokeStyle = ray.col; ctx.lineWidth = ray.w
                    ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + ray.dx, c.y + ray.dy); ctx.stroke()
                    ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(c.x + ray.dx, c.y + ray.dy, ray.w * 0.9, 0, Math.PI * 2); ctx.fill()
                }
                ctx.restore()
            }
        } else if (op.kind === "glitter") {
            ctx.save()
            for (let g of op.gems) drawGem(ctx, g, w, h, sym)
            ctx.restore()
        } else if (op.pts && op.pts.length > 0) {
            const branches = []
            for (let b = 0; b < sym; b++) branches.push([])
            for (let p of op.pts) {
                const mps = mirroredPts(p, w, h, sym)
                for (let b = 0; b < mps.length; b++) branches[b].push(mps[b])
            }
            for (let pts of branches) drawStrokeBranch(ctx, op.kind, op.col, op.sz, pts)
        }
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
                KidsTapFeedback { onTapped: studio.openMagicWand() }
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

        // ==================== MAIN STUDIO WORKSPACE ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // Left Scrollable Supercharged Tool Rail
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

            // Right Expansive Drawing Canvas + Always-Visible Paint Palette Dock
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
                    border.width: studio.discoPulse ? 4 : 2
                    border.color: "#FDE68A"

                    // Zero-CPU GPU Disco Pulse border color animation!
                    SequentialAnimation on border.color {
                        running: studio.visible && studio.discoPulse
                        loops: Animation.Infinite
                        ColorAnimation { to: "#EC4899"; duration: 320 }
                        ColorAnimation { to: "#38BDF8"; duration: 320 }
                        ColorAnimation { to: "#FACC15"; duration: 320 }
                        ColorAnimation { to: "#4ADE80"; duration: 320 }
                        ColorAnimation { to: "#A855F7"; duration: 320 }
                    }

                    // Scene backdrop image behind canvas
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
                        onWidthChanged: studio.requestFullRedraw()
                        onHeightChanged: studio.requestFullRedraw()
                        onImageLoaded: studio.requestFullRedraw()
                        onPaint: {
                            const ctx = getContext("2d")
                            const w = width, h = height
                            if (w <= 0 || h <= 0) return
                            const darkPaper = studio.paperMode !== "white"

                            if (!studio.needsFullRedraw && studio.pendingIncrements.length > 0) {
                                // Fast O(1) incremental live stroke painting!
                                const items = studio.pendingIncrements
                                studio.pendingIncrements = []
                                for (let inc of items) {
                                    if (inc.kind === "seg") {
                                        const m1 = studio.mirroredPts(inc.p1, w, h, inc.sym)
                                        const m2 = studio.mirroredPts(inc.p2, w, h, inc.sym)
                                        for (let b = 0; b < m1.length; b++) {
                                            studio.drawStrokeBranch(ctx, inc.tool, inc.col, inc.sz, [m1[b], m2[b]])
                                        }
                                    } else if (inc.kind === "gems") {
                                        ctx.save()
                                        for (let g of inc.gems) studio.drawGem(ctx, g, w, h, inc.sym)
                                        ctx.restore()
                                    } else if (inc.kind === "op") {
                                        studio.drawSingleOp(ctx, inc.op, w, h)
                                    }
                                }
                                if (studio.coloringPage !== "none") {
                                    studio.drawColoring(ctx, studio.coloringPage, w, h, darkPaper)
                                }
                                return
                            }

                            studio.needsFullRedraw = false
                            studio.pendingIncrements = []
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

                            studio.drawColoring(ctx, studio.coloringPage, w, h, darkPaper)

                            const limit = studio.replayLimit >= 0 ? Math.min(studio.replayLimit, studio.ops.length) : studio.ops.length
                            // Start from the most recent baked flood-fill snapshot if present (O(1) fast!)
                            let startIdx = 0
                            for (let i = limit - 1; i >= 0; i--) {
                                if (studio.ops[i].kind === "baked" && artCanvas.isImageLoaded(studio.ops[i].url)) {
                                    startIdx = i
                                    break
                                }
                            }
                            for (let i = startIdx; i < limit; i++) {
                                studio.drawSingleOp(ctx, studio.ops[i], w, h)
                            }

                            studio.drawColoring(ctx, studio.coloringPage, w, h, darkPaper)

                            if (studio.symmetryMode > 1 && !studio.replaying) {
                                ctx.save(); ctx.strokeStyle = "rgba(56, 189, 248, 0.25)"; ctx.lineWidth = 1.5
                                ctx.beginPath(); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h); ctx.stroke()
                                if (studio.symmetryMode >= 4) { ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke() }
                                ctx.restore()
                            }
                        }
                    }

                    // GPU Disco Pulse shimmering tint overlay (zero canvas repaints!)
                    Rectangle {
                        anchors.fill: parent
                        visible: studio.discoPulse
                        radius: 20
                        color: "transparent"
                        border.width: 5
                        border.color: Qt.rgba(0.93, 0.28, 0.60, 0.45)
                        SequentialAnimation on opacity {
                            running: studio.visible && studio.discoPulse
                            loops: Animation.Infinite
                            NumberAnimation { from: 0.25; to: 0.95; duration: 420; easing.type: Easing.InOutSine }
                            NumberAnimation { from: 0.95; to: 0.25; duration: 420; easing.type: Easing.InOutSine }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        onPressed: mouse => {
                            if (studio.replaying || studio.fillBusy) return
                            studio.redoStack = []
                            const p = { x: mouse.x, y: mouse.y }
                            if (studio.activeTool === "fill") {
                                studio.triggerNativeFill(p.x, p.y)
                                return
                            }
                            const next = studio.ops.slice()
                            if (next.length >= 180) next.shift()

                            if (studio.activeTool === "sticker") {
                                const op = { kind: "sticker", sticker: studio.activeSticker, x: p.x, y: p.y, col: studio.activeColor, sz: studio.brushSize, sym: studio.symmetryMode }
                                next.push(op); studio.ops = next
                                studio.pendingIncrements.push({ kind: "op", op: op })
                                artCanvas.requestPaint(); return
                            }
                            if (studio.activeTool === "firework") {
                                const rays = []
                                const fcols = [studio.activeColor, "#FEF08A", "#38BDF8", "#EC4899", "#4ADE80"]
                                for (let i = 0; i < 16; i++) {
                                    const a = (i / 16) * Math.PI * 2 + Math.random() * 0.2
                                    const len = studio.brushSize * (1.8 + Math.random() * 2.4)
                                    rays.push({ dx: Math.cos(a) * len, dy: Math.sin(a) * len, w: 2 + Math.random() * 3, col: fcols[i % fcols.length] })
                                }
                                const op = { kind: "firework", x: p.x, y: p.y, col: studio.activeColor, rays: rays, sym: studio.symmetryMode }
                                next.push(op); studio.ops = next
                                studio.pendingIncrements.push({ kind: "op", op: op })
                                artCanvas.requestPaint(); return
                            }
                            if (studio.activeTool === "glitter") {
                                const op = { kind: "glitter", gems: [], sym: studio.symmetryMode }
                                next.push(op); studio.curOp = op; studio.lastPt = p; studio.ops = next
                                return
                            }
                            const col = studio.activeTool === "rainbow"
                                ? studio.rainbowCycle[(studio.rainbowIdx++) % studio.rainbowCycle.length]
                                : studio.activeColor
                            const op = { kind: studio.activeTool, col: col, sz: studio.brushSize, pts: [p], sym: studio.symmetryMode }
                            next.push(op); studio.curOp = op; studio.lastPt = p; studio.ops = next
                            studio.pendingIncrements.push({ kind: "seg", tool: op.kind, col: op.col, sz: op.sz, p1: p, p2: p, sym: op.sym })
                            artCanvas.requestPaint()
                        }
                        onPositionChanged: mouse => {
                            if (!pressed || !studio.curOp || !studio.lastPt || studio.replaying) return
                            const p = { x: mouse.x, y: mouse.y }
                            const dx = p.x - studio.lastPt.x, dy = p.y - studio.lastPt.y
                            const d2 = dx * dx + dy * dy
                            if (studio.curOp.kind === "glitter") {
                                if (d2 < 225 || studio.curOp.gems.length >= 160) return
                                studio.lastPt = p
                                const cols = [studio.activeColor, "#FEF08A", "#FFFFFF", "#38BDF8", "#F472B6"]
                                const added = []
                                for (let i = 0; i < 2; i++) {
                                    const g = {
                                        x: p.x + (Math.random() - 0.5) * studio.brushSize * 2.5,
                                        y: p.y + (Math.random() - 0.5) * studio.brushSize * 2.5,
                                        r: 4 + Math.random() * 6,
                                        col: cols[Math.floor(Math.random() * cols.length)]
                                    }
                                    studio.curOp.gems.push(g)
                                    added.push(g)
                                }
                                studio.pendingIncrements.push({ kind: "gems", gems: added, sym: studio.curOp.sym })
                                artCanvas.requestPaint()
                                return
                            }
                            if (d2 < 16) return // 4px min distance throttle for ultra-smooth strokes
                            const prev = studio.lastPt
                            studio.lastPt = p
                            if (studio.curOp.pts.length < 400) studio.curOp.pts.push(p)
                            studio.pendingIncrements.push({ kind: "seg", tool: studio.curOp.kind, col: studio.curOp.col, sz: studio.curOp.sz, p1: prev, p2: p, sym: studio.curOp.sym })
                            if (studio.curOp.kind === "rainbow" && studio.curOp.pts.length >= 8) {
                                const col = studio.rainbowCycle[(studio.rainbowIdx++) % studio.rainbowCycle.length]
                                const next = studio.ops.slice()
                                if (next.length >= 180) next.shift()
                                const op = { kind: "rainbow", col: col, sz: studio.brushSize, pts: [p], sym: studio.symmetryMode }
                                next.push(op); studio.curOp = op; studio.ops = next
                            }
                            artCanvas.requestPaint()
                        }
                        onReleased: { studio.curOp = null; studio.lastPt = null }
                    }
                }

                // Always-visible bottom Paint Color Swatches Row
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

    // ==================== 100% GPU-ACCELERATED ANIMATED MAGIC POSTER OVERLAY ====================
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
                            KidsTapFeedback { onTapped: studio.magicStyle = modelData.k }
                        }
                    }
                }

                // Live 60fps GPU SceneGraph Stage (zero Canvas repaint timers -> < 1% CPU!)
                Rectangle {
                    id: magicStageRoot
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                    color: "#060A1D"; border.width: 2; border.color: "#FDE047"

                    // 1. SPACE ADVENTURE BACKDROP
                    Item {
                        anchors.fill: parent
                        visible: studio.magicStyle === "space"
                        Image {
                            anchors.fill: parent
                            source: Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg")
                            fillMode: Image.PreserveAspectCrop
                        }
                        Repeater {
                            model: 20
                            delegate: Rectangle {
                                required property int index
                                x: ((index * 97) % Math.max(100, magicStageRoot.width))
                                y: ((index * 53) % Math.max(80, magicStageRoot.height))
                                width: (index % 2) === 0 ? 5 : 3; height: width; radius: width / 2; color: "#FFFFFF"
                                SequentialAnimation on opacity {
                                    running: studio.visible && studio.magicModalOpen && studio.magicStyle === "space"
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 0.25; to: 1.0; duration: 520 + (index % 5) * 140 }
                                    NumberAnimation { from: 1.0; to: 0.25; duration: 520 + (index % 5) * 140 }
                                }
                            }
                        }
                    }

                    // 2. COMIC COVER SPINNING SUNBURST (painted ONCE, GPU-rotated!)
                    Item {
                        anchors.fill: parent
                        visible: studio.magicStyle === "comic"
                        Rectangle { anchors.fill: parent; color: "#FACC15" }
                        Canvas {
                            id: comicSunburst
                            width: Math.max(magicStageRoot.width, magicStageRoot.height) * 1.5
                            height: width
                            anchors.centerIn: parent
                            onPaint: {
                                const ctx = getContext("2d")
                                const cx = width / 2, cy = height / 2, r = width / 2
                                ctx.clearRect(0, 0, width, height)
                                for (let i = 0; i < 16; i++) {
                                    ctx.fillStyle = i % 2 === 0 ? "#EF4444" : "#F59E0B"
                                    ctx.beginPath(); ctx.moveTo(cx, cy)
                                    ctx.arc(cx, cy, r, i * Math.PI / 8, (i + 0.5) * Math.PI / 8)
                                    ctx.closePath(); ctx.fill()
                                }
                            }
                            RotationAnimator on rotation {
                                running: studio.visible && studio.magicModalOpen && studio.magicStyle === "comic"
                                from: 0; to: 360; duration: 22000; loops: Animation.Infinite
                            }
                        }
                    }

                    // 3. FIREWORK SHOW SPOTLIGHTS & BURSTS (100% GPU!)
                    Item {
                        anchors.fill: parent
                        visible: studio.magicStyle === "fireworks"
                        Rectangle {
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "#050716" }
                                GradientStop { position: 1.0; color: "#1E1B4B" }
                            }
                        }
                        Repeater {
                            model: ["#4438BDF8", "#44EC4899", "#3CFACC15"]
                            delegate: Rectangle {
                                required property string modelData
                                required property int index
                                width: 140; height: magicStageRoot.height * 1.4
                                x: magicStageRoot.width * (0.18 + index * 0.30) - width / 2
                                y: magicStageRoot.height * 0.25
                                transformOrigin: Item.Bottom
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: "transparent" }
                                    GradientStop { position: 1.0; color: modelData }
                                }
                                SequentialAnimation on rotation {
                                    running: studio.visible && studio.magicModalOpen && studio.magicStyle === "fireworks"
                                    loops: Animation.Infinite
                                    NumberAnimation { from: -22; to: 22; duration: 1900 + index * 320; easing.type: Easing.InOutSine }
                                    NumberAnimation { from: 22; to: -22; duration: 1900 + index * 320; easing.type: Easing.InOutSine }
                                }
                            }
                        }
                        Repeater {
                            model: [
                                { rx: 0.12, ry: 0.20, c: "#38BDF8" }, { rx: 0.86, ry: 0.22, c: "#EC4899" },
                                { rx: 0.14, ry: 0.78, c: "#FACC15" }, { rx: 0.86, ry: 0.78, c: "#4ADE80" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                required property int index
                                width: 88; height: 88; radius: 44
                                x: magicStageRoot.width * modelData.rx - 44
                                y: magicStageRoot.height * modelData.ry - 44
                                color: "transparent"; border.width: 4; border.color: modelData.c
                                SequentialAnimation on scale {
                                    running: studio.visible && studio.magicModalOpen && studio.magicStyle === "fireworks"
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 0.15; to: 1.25; duration: 1100 + index * 180; easing.type: Easing.OutCubic }
                                }
                                SequentialAnimation on opacity {
                                    running: studio.visible && studio.magicModalOpen && studio.magicStyle === "fireworks"
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 1.0; to: 0.0; duration: 1100 + index * 180 }
                                }
                            }
                        }
                    }

                    // 4. GOLDEN STORYBOOK BACKDROP (100% GPU!)
                    Item {
                        anchors.fill: parent
                        visible: studio.magicStyle === "storybook"
                        Rectangle {
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "#312E81" }
                                GradientStop { position: 1.0; color: "#0B1026" }
                            }
                        }
                        Rectangle { anchors.fill: parent; anchors.margins: 12; radius: 14; color: "transparent"; border.width: 4; border.color: "#FACC15" }
                        Rectangle { anchors.fill: parent; anchors.margins: 21; radius: 10; color: "transparent"; border.width: 1.5; border.color: Qt.rgba(0.99, 0.94, 0.54, 0.55) }
                        Repeater {
                            model: 16
                            delegate: Rectangle {
                                required property int index
                                x: 36 + ((index * 79) % Math.max(80, magicStageRoot.width - 72))
                                y: 36 + ((index * 47) % Math.max(60, magicStageRoot.height - 92))
                                width: 7; height: 7; radius: 3.5; color: "#FEF08A"
                                SequentialAnimation on opacity {
                                    running: studio.visible && studio.magicModalOpen && studio.magicStyle === "storybook"
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 0.2; to: 1.0; duration: 800 + (index % 4) * 240 }
                                    NumberAnimation { from: 1.0; to: 0.2; duration: 800 + (index % 4) * 240 }
                                }
                            }
                        }
                    }

                    // COMIC MASTHEAD BANNER
                    Rectangle {
                        visible: studio.magicStyle === "comic"
                        anchors.top: parent.top; anchors.topMargin: 12; anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width * 0.72; height: 44; color: "#1D4ED8"
                        border.width: 3; border.color: "#FEF08A"
                        Text {
                            anchors.centerIn: parent
                            text: "SUPER " + studio.childUpper + " COMICS #1"
                            color: "#FEF08A"; font.family: Theme.display; font.pixelSize: 22; font.bold: true
                        }
                    }

                    // HERO FRAMED DRAWING (GPU-animated bobbing in Space mode!)
                    Item {
                        id: heroArtContainer
                        width: magicStageRoot.width * (studio.magicStyle === "space" ? 0.62 : 0.66)
                        height: magicStageRoot.height * (studio.magicStyle === "comic" ? 0.62 : 0.64)
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: studio.magicStyle === "comic" ? 18 : (studio.magicStyle === "storybook" ? -14 : -8)

                        // Plasma rocket flame underneath drawing in Space mode!
                        Rectangle {
                            visible: studio.magicStyle === "space"
                            anchors.top: parent.bottom; anchors.topMargin: -4; anchors.horizontalCenter: parent.horizontalCenter
                            width: 46; height: 42; radius: 23
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "#FFFFFF" }
                                GradientStop { position: 0.4; color: "#38BDF8" }
                                GradientStop { position: 1.0; color: "#EC4899" }
                            }
                            SequentialAnimation on scale {
                                running: studio.visible && studio.magicModalOpen && studio.magicStyle === "space"
                                loops: Animation.Infinite
                                NumberAnimation { from: 0.82; to: 1.22; duration: 240; easing.type: Easing.InOutQuad }
                                NumberAnimation { from: 1.22; to: 0.82; duration: 240; easing.type: Easing.InOutQuad }
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            color: "#0F172A"
                            clip: true
                            radius: studio.magicStyle === "comic" ? 4 : 14
                            border.width: studio.magicStyle === "comic" ? 5 : 4
                            border.color: studio.magicStyle === "space" ? "#7DD3FC"
                                        : studio.magicStyle === "comic" ? "#FFFFFF"
                                        : studio.magicStyle === "storybook" ? "#FDE047"
                                        : "#EC4899"

                            SequentialAnimation on border.color {
                                running: studio.visible && studio.magicModalOpen && studio.magicStyle === "fireworks"
                                loops: Animation.Infinite
                                ColorAnimation { to: "#38BDF8"; duration: 300 }
                                ColorAnimation { to: "#FACC15"; duration: 300 }
                                ColorAnimation { to: "#4ADE80"; duration: 300 }
                                ColorAnimation { to: "#EC4899"; duration: 300 }
                            }

                            Image {
                                id: magicSnapImg
                                anchors.fill: parent
                                anchors.margins: 4
                                source: studio.magicSnapUrl
                                fillMode: Image.PreserveAspectCrop
                                smooth: true
                            }
                        }

                        transform: Translate {
                            id: spaceBob
                            y: 0
                            SequentialAnimation on y {
                                running: studio.visible && studio.magicModalOpen && studio.magicStyle === "space"
                                loops: Animation.Infinite
                                NumberAnimation { from: -9; to: 9; duration: 1200; easing.type: Easing.InOutSine }
                                NumberAnimation { from: 9; to: -9; duration: 1200; easing.type: Easing.InOutSine }
                            }
                        }
                    }

                    // COMIC BOUNCING POW! BADGE (painted ONCE, GPU-scaled!)
                    Canvas {
                        visible: studio.magicStyle === "comic"
                        width: 112; height: 112
                        anchors.right: parent.right; anchors.rightMargin: 22
                        anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                        rotation: -8
                        onPaint: {
                            const ctx = getContext("2d")
                            const cx = width / 2, cy = height / 2
                            ctx.clearRect(0, 0, width, height)
                            ctx.fillStyle = "#EC4899"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 3
                            ctx.beginPath()
                            for (let i = 0; i < 16; i++) {
                                const a = i * Math.PI / 8, r = i % 2 === 0 ? 48 : 28
                                if (i === 0) ctx.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r)
                                else ctx.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r)
                            }
                            ctx.closePath(); ctx.fill(); ctx.stroke()
                        }
                        Text { anchors.centerIn: parent; text: "POW!"; color: "#FEF08A"; font.family: Theme.display; font.pixelSize: 20; font.bold: true }
                        SequentialAnimation on scale {
                            running: studio.visible && studio.magicModalOpen && studio.magicStyle === "comic"
                            loops: Animation.Infinite
                            NumberAnimation { from: 0.94; to: 1.12; duration: 480; easing.type: Easing.InOutSine }
                            NumberAnimation { from: 1.12; to: 0.94; duration: 480; easing.type: Easing.InOutSine }
                        }
                    }

                    // STORYBOOK ROYAL RIBBON
                    Rectangle {
                        visible: studio.magicStyle === "storybook"
                        anchors.bottom: parent.bottom; anchors.bottomMargin: 16; anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width * 0.60; height: 34; radius: 6
                        color: "#B45309"; border.width: 2; border.color: "#FEF08A"
                        Text {
                            anchors.centerIn: parent
                            text: studio.childUpper + "'S MASTERPIECE"
                            color: "#FEF9C3"; font.family: Theme.display; font.pixelSize: 17; font.bold: true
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
