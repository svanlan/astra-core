import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: studio
    required property var core
    property string activeTool: "marker" // marker | crayon | rainbow | glow | stamp | eraser
    property string activeColor: "#EF4444"
    property int brushSize: 16
    property string activeStamp: "🚀"
    property string paperMode: "white" // white | dark | space
    property string coloringPage: "none" // none | rocket | car | dino | castle
    onPaperModeChanged: paintCanvas.requestPaint()
    onColoringPageChanged: paintCanvas.requestPaint()
    onVisibleChanged: if (visible) paintCanvas.requestPaint()
    property var strokes: []
    property var currentStroke: null
    property real rainbowHue: 0
    property bool confirmClear: false
    property string saveBanner: ""
    property bool savingNow: false
    signal backRequested()

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 1.8
    border.color: Qt.rgba(0.98, 0.72, 0.28, 0.55)

    readonly property var paletteColors: [
        "#EF4444", "#F97316", "#FACC15", "#84CC16",
        "#22C55E", "#06B6D4", "#3B82F6", "#6366F1",
        "#A855F7", "#EC4899", "#FFFFFF", "#1E293B"
    ]
    readonly property var stampChoices: ["🚀", "⭐", "🏎️", "🦖", "🌈", "🪐", "❤️", "👑"]

    function paperBgColor() {
        if (paperMode === "dark") return "#0B1020"
        if (paperMode === "space") return "#070B1E"
        return "#FFFDF8"
    }

    function undoLast() {
        if (strokes.length === 0) return
        const next = strokes.slice(0, strokes.length - 1)
        strokes = next
        paintCanvas.requestPaint()
    }

    function clearAll() {
        if (!confirmClear) {
            confirmClear = true
            clearConfirmTimer.restart()
            return
        }
        confirmClear = false
        clearConfirmTimer.stop()
        strokes = []
        currentStroke = null
        paintCanvas.requestPaint()
    }

    function saveMasterpiece() {
        if (savingNow) return
        savingNow = true
        saveBanner = "Saving masterpiece..."
        // Ensure latest strokes + backdrop + coloring guide are painted into paintCanvas before PNG export
        paintCanvas.exportMode = true
        paintCanvas.requestPaint()
        exportTimer.restart()
    }

    Timer {
        id: exportTimer
        interval: 80
        repeat: false
        onTriggered: {
            const dataUrl = paintCanvas.toDataURL("image/png")
            paintCanvas.exportMode = false
            paintCanvas.requestPaint()
            if (dataUrl && studio.core && studio.core.saveJuniorArtwork) {
                const stampLabel = Qt.formatDateTime(new Date(), "MMM d h:mm AP")
                const title = studio.coloringPage !== "none"
                    ? ("My " + studio.coloringPage.charAt(0).toUpperCase() + studio.coloringPage.slice(1) + " · " + stampLabel)
                    : ("My Drawing · " + stampLabel)
                studio.core.saveJuniorArtwork(title, dataUrl)
            } else {
                studio.savingNow = false
                studio.saveBanner = "★ Saved preview!"
                bannerReset.restart()
            }
        }
    }

    Connections {
        target: studio.core
        ignoreUnknownSignals: true
        function onJuniorArtworkSaved(ok, message) {
            studio.savingNow = false
            studio.saveBanner = ok ? ("★ " + (message || "Saved to My Stuff!")) : (message || "Could not save")
            bannerReset.restart()
        }
    }

    Timer { id: clearConfirmTimer; interval: 3000; onTriggered: studio.confirmClear = false }
    Timer { id: bannerReset; interval: 2600; onTriggered: studio.saveBanner = "" }

    function drawColoringGuide(ctx, w, h, page) {
        if (!page || page === "none") return
        ctx.save()
        ctx.strokeStyle = (paperMode === "white") ? "rgba(30, 41, 59, 0.72)" : "rgba(226, 232, 240, 0.62)"
        ctx.lineWidth = Math.max(3, Math.min(w, h) * 0.008)
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        const cx = w * 0.5, cy = h * 0.5, s = Math.min(w, h) * 0.36

        if (page === "rocket") {
            // Rocket body
            ctx.beginPath()
            ctx.moveTo(cx, cy - s)
            ctx.quadraticCurveTo(cx + s * 0.55, cy - s * 0.35, cx + s * 0.42, cy + s * 0.62)
            ctx.lineTo(cx - s * 0.42, cy + s * 0.62)
            ctx.quadraticCurveTo(cx - s * 0.55, cy - s * 0.35, cx, cy - s)
            ctx.closePath(); ctx.stroke()
            // Fins
            ctx.beginPath()
            ctx.moveTo(cx - s * 0.42, cy + s * 0.20); ctx.lineTo(cx - s * 0.80, cy + s * 0.72); ctx.lineTo(cx - s * 0.34, cy + s * 0.62); ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(cx + s * 0.42, cy + s * 0.20); ctx.lineTo(cx + s * 0.80, cy + s * 0.72); ctx.lineTo(cx + s * 0.34, cy + s * 0.62); ctx.stroke()
            // Window
            ctx.beginPath(); ctx.arc(cx, cy - s * 0.14, s * 0.22, 0, Math.PI * 2); ctx.stroke()
            // Flame
            ctx.beginPath()
            ctx.moveTo(cx - s * 0.22, cy + s * 0.62); ctx.lineTo(cx, cy + s * 1.05); ctx.lineTo(cx + s * 0.22, cy + s * 0.62); ctx.stroke()
            // Stars
            ctx.beginPath(); ctx.arc(cx - s * 1.15, cy - s * 0.55, s * 0.10, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(cx + s * 1.10, cy - s * 0.40, s * 0.14, 0, Math.PI * 2); ctx.stroke()
        } else if (page === "car") {
            // Sleek supercar profile
            ctx.beginPath()
            ctx.moveTo(cx - s * 1.35, cy + s * 0.35)
            ctx.lineTo(cx - s * 1.25, cy + s * 0.02)
            ctx.lineTo(cx - s * 0.45, cy - s * 0.42)
            ctx.lineTo(cx + s * 0.40, cy - s * 0.40)
            ctx.lineTo(cx + s * 1.05, cy - s * 0.06)
            ctx.lineTo(cx + s * 1.35, cy + s * 0.08)
            ctx.lineTo(cx + s * 1.32, cy + s * 0.35)
            ctx.closePath(); ctx.stroke()
            // Rear spoiler
            ctx.beginPath()
            ctx.moveTo(cx - s * 1.22, cy + s * 0.02); ctx.lineTo(cx - s * 1.38, cy - s * 0.28); ctx.lineTo(cx - s * 1.05, cy - s * 0.28); ctx.stroke()
            // Cabin window
            ctx.beginPath()
            ctx.moveTo(cx - s * 0.38, cy - s * 0.30); ctx.lineTo(cx + s * 0.30, cy - s * 0.28)
            ctx.lineTo(cx + s * 0.65, cy - s * 0.04); ctx.lineTo(cx - s * 0.52, cy - s * 0.04); ctx.closePath(); ctx.stroke()
            // Wheels
            ctx.beginPath(); ctx.arc(cx - s * 0.72, cy + s * 0.38, s * 0.28, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(cx - s * 0.72, cy + s * 0.38, s * 0.12, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(cx + s * 0.74, cy + s * 0.38, s * 0.28, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(cx + s * 0.74, cy + s * 0.38, s * 0.12, 0, Math.PI * 2); ctx.stroke()
        } else if (page === "dino") {
            // Friendly brontosaurus outline
            ctx.beginPath()
            ctx.arc(cx + s * 0.62, cy - s * 0.62, s * 0.22, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(cx + s * 0.45, cy - s * 0.50); ctx.quadraticCurveTo(cx + s * 0.25, cy - s * 0.05, cx + s * 0.12, cy + s * 0.05)
            ctx.quadraticCurveTo(cx - s * 0.45, cy - s * 0.15, cx - s * 0.95, cy + s * 0.35)
            ctx.quadraticCurveTo(cx - s * 0.60, cy + s * 0.48, cx - s * 0.42, cy + s * 0.45)
            ctx.lineTo(cx - s * 0.42, cy + s * 0.85); ctx.lineTo(cx - s * 0.18, cy + s * 0.85); ctx.lineTo(cx - s * 0.18, cy + s * 0.48)
            ctx.lineTo(cx + s * 0.18, cy + s * 0.48); ctx.lineTo(cx + s * 0.18, cy + s * 0.85); ctx.lineTo(cx + s * 0.42, cy + s * 0.85)
            ctx.lineTo(cx + s * 0.42, cy + s * 0.25); ctx.quadraticCurveTo(cx + s * 0.52, cy - s * 0.15, cx + s * 0.62, cy - s * 0.42); ctx.stroke()
            // Smile & eye
            ctx.beginPath(); ctx.arc(cx + s * 0.68, cy - s * 0.66, s * 0.035, 0, Math.PI * 2); ctx.fill()
        } else if (page === "castle") {
            // Storybook castle
            ctx.strokeRect(cx - s * 0.72, cy - s * 0.12, s * 1.44, s * 0.95)
            ctx.strokeRect(cx - s * 1.05, cy - s * 0.42, s * 0.34, s * 1.25)
            ctx.strokeRect(cx + s * 0.71, cy - s * 0.42, s * 0.34, s * 1.25)
            ctx.strokeRect(cx - s * 0.22, cy - s * 0.65, s * 0.44, s * 0.53)
            // Roofs
            ctx.beginPath(); ctx.moveTo(cx - s * 1.12, cy - s * 0.42); ctx.lineTo(cx - s * 0.88, cy - s * 0.85); ctx.lineTo(cx - s * 0.64, cy - s * 0.42); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(cx + s * 0.64, cy - s * 0.42); ctx.lineTo(cx + s * 0.88, cy - s * 0.85); ctx.lineTo(cx + s * 1.12, cy - s * 0.42); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(cx - s * 0.30, cy - s * 0.65); ctx.lineTo(cx, cy - s * 1.08); ctx.lineTo(cx + s * 0.30, cy - s * 0.65); ctx.closePath(); ctx.stroke()
            // Arch gate
            ctx.beginPath(); ctx.arc(cx, cy + s * 0.52, s * 0.24, Math.PI, 0); ctx.lineTo(cx + s * 0.24, cy + s * 0.83); ctx.lineTo(cx - s * 0.24, cy + s * 0.83); ctx.closePath(); ctx.stroke()
        }
        ctx.restore()
    }

    function drawOneStroke(ctx, st) {
        if (!st) return
        if (st.tool === "stamp") {
            // Pure-vector stamps (guaranteed crisp on Android & Fire OS Canvas!)
            const r = Math.max(22, st.size * 1.45)
            ctx.save()
            ctx.translate(st.x, st.y)
            const s = st.stamp || "⭐"
            if (s === "⭐") {
                ctx.beginPath()
                for (let i = 0; i < 10; i++) {
                    const rad = (i % 2 === 0) ? r : r * 0.46
                    const a = (i * Math.PI / 5) - Math.PI / 2
                    if (i === 0) ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad)
                    else ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad)
                }
                ctx.closePath(); ctx.fillStyle = "#FACC15"; ctx.fill(); ctx.strokeStyle = "#F59E0B"; ctx.lineWidth = 2.5; ctx.stroke()
            } else if (s === "❤️") {
                ctx.fillStyle = "#F43F5E"
                ctx.beginPath()
                ctx.moveTo(0, r * 0.72)
                ctx.bezierCurveTo(-r * 1.1, r * 0.10, -r * 0.95, -r * 0.85, 0, -r * 0.25)
                ctx.bezierCurveTo(r * 0.95, -r * 0.85, r * 1.1, r * 0.10, 0, r * 0.72)
                ctx.fill()
            } else if (s === "🌈") {
                const cols = ["#EF4444", "#F97316", "#FACC15", "#22C55E", "#3B82F6", "#A855F7"]
                ctx.lineWidth = Math.max(4, r * 0.16)
                for (let c = 0; c < cols.length; c++) {
                    ctx.strokeStyle = cols[c]
                    ctx.beginPath(); ctx.arc(0, r * 0.35, Math.max(4, r - c * r * 0.14), Math.PI, 0); ctx.stroke()
                }
            } else if (s === "🪐") {
                ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(0, 0, r * 0.56, 0, Math.PI * 2); ctx.fill()
                ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 3.5; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.05, r * 0.30, -0.35, 0, Math.PI * 2); ctx.stroke()
            } else if (s === "👑") {
                ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#B45309"; ctx.lineWidth = 2.5
                ctx.beginPath(); ctx.moveTo(-r * 0.8, r * 0.45); ctx.lineTo(-r * 0.9, -r * 0.45); ctx.lineTo(-r * 0.35, 0)
                ctx.lineTo(0, -r * 0.65); ctx.lineTo(r * 0.35, 0); ctx.lineTo(r * 0.9, -r * 0.45); ctx.lineTo(r * 0.8, r * 0.45); ctx.closePath()
                ctx.fill(); ctx.stroke()
            } else if (s === "🏎️") {
                ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#CA8A04"; ctx.lineWidth = 2
                ctx.beginPath(); ctx.moveTo(-r * 0.95, r * 0.25); ctx.lineTo(-r * 0.85, -r * 0.10); ctx.lineTo(-r * 0.25, -r * 0.40)
                ctx.lineTo(r * 0.35, -r * 0.36); ctx.lineTo(r * 0.95, 0); ctx.lineTo(r * 0.92, r * 0.25); ctx.closePath(); ctx.fill(); ctx.stroke()
                ctx.fillStyle = "#111827"
                ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.24, 0, Math.PI * 2); ctx.fill()
                ctx.beginPath(); ctx.arc(r * 0.54, r * 0.28, r * 0.24, 0, Math.PI * 2); ctx.fill()
            } else if (s === "🦖") {
                ctx.fillStyle = "#22C55E"; ctx.strokeStyle = "#15803D"; ctx.lineWidth = 2
                ctx.beginPath(); ctx.arc(r * 0.36, -r * 0.46, r * 0.26, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                ctx.beginPath(); ctx.ellipse(-r * 0.12, r * 0.12, r * 0.58, r * 0.34, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                ctx.fillRect(r * 0.18, -r * 0.32, r * 0.24, r * 0.45)
                ctx.fillRect(-r * 0.40, r * 0.28, r * 0.20, r * 0.42); ctx.fillRect(r * 0.08, r * 0.28, r * 0.20, r * 0.42)
            } else {
                // Rocket default
                ctx.fillStyle = "#EF4444"
                ctx.beginPath(); ctx.moveTo(0, -r); ctx.lineTo(r * 0.42, -r * 0.25); ctx.lineTo(-r * 0.42, -r * 0.25); ctx.closePath(); ctx.fill()
                ctx.fillStyle = "#E2E8F0"; ctx.fillRect(-r * 0.34, -r * 0.28, r * 0.68, r * 0.84)
                ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(0, r * 0.05, r * 0.18, 0, Math.PI * 2); ctx.fill()
                ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(-r * 0.22, r * 0.56); ctx.lineTo(0, r * 0.98); ctx.lineTo(r * 0.22, r * 0.56); ctx.closePath(); ctx.fill()
            }
            ctx.restore()
            return
        }
        const pts = st.points || []
        if (pts.length === 0) return
        ctx.save()
        ctx.lineCap = "round"
        ctx.lineJoin = "round"

        if (st.tool === "rainbow") {
            for (let i = 1; i < pts.length; i++) {
                ctx.beginPath()
                ctx.moveTo(pts[i - 1].x, pts[i - 1].y)
                ctx.lineTo(pts[i].x, pts[i].y)
                ctx.lineWidth = st.size
                ctx.strokeStyle = "hsl(" + Math.round(pts[i].hue % 360) + ", 95%, 56%)"
                ctx.stroke()
            }
            if (pts.length === 1) {
                ctx.fillStyle = "hsl(" + Math.round(pts[0].hue % 360) + ", 95%, 56%)"
                ctx.beginPath(); ctx.arc(pts[0].x, pts[0].y, st.size / 2, 0, Math.PI * 2); ctx.fill()
            }
        } else if (st.tool === "glow") {
            // Outer luminous halo pass + crisp bright core pass
            ctx.beginPath()
            ctx.moveTo(pts[0].x, pts[0].y)
            for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y)
            ctx.globalAlpha = 0.30
            ctx.lineWidth = st.size * 2.1
            ctx.strokeStyle = st.color
            ctx.stroke()
            ctx.globalAlpha = 0.95
            ctx.lineWidth = Math.max(4, st.size * 0.65)
            ctx.strokeStyle = "#FFFFFF"
            ctx.stroke()
        } else if (st.tool === "crayon") {
            ctx.fillStyle = st.color
            ctx.globalAlpha = 0.72
            for (let i = 0; i < pts.length; i++) {
                const p = pts[i]
                const rad = st.size * 0.55
                for (let g = 0; g < 6; g++) {
                    const ang = ((i * 73 + g * 57) % 360) * Math.PI / 180
                    const dist = (((i * 19 + g * 31) % 100) / 100) * rad
                    ctx.beginPath()
                    ctx.arc(p.x + Math.cos(ang) * dist, p.y + Math.sin(ang) * dist, Math.max(1.8, st.size * 0.16), 0, Math.PI * 2)
                    ctx.fill()
                }
            }
        } else {
            // Marker or Eraser
            ctx.strokeStyle = st.tool === "eraser" ? studio.paperBgColor() : st.color
            ctx.lineWidth = st.tool === "eraser" ? st.size * 1.6 : st.size
            if (pts.length === 1) {
                ctx.fillStyle = ctx.strokeStyle
                ctx.beginPath(); ctx.arc(pts[0].x, pts[0].y, ctx.lineWidth / 2, 0, Math.PI * 2); ctx.fill()
            } else {
                ctx.beginPath()
                ctx.moveTo(pts[0].x, pts[0].y)
                for (let i = 1; i < pts.length; i++) {
                    const midX = (pts[i - 1].x + pts[i].x) / 2
                    const midY = (pts[i - 1].y + pts[i].y) / 2
                    ctx.quadraticCurveTo(pts[i - 1].x, pts[i - 1].y, midX, midY)
                }
                ctx.lineTo(pts[pts.length - 1].x, pts[pts.length - 1].y)
                ctx.stroke()
            }
        }
        ctx.restore()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        // ==================== TOP STUDIO BAR ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            // Paper Switcher
            Repeater {
                model: [
                    { key: "white", label: "⬜ Paper" },
                    { key: "dark",  label: "⬛ Glow" },
                    { key: "space", label: "🌌 Space" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool sel: studio.paperMode === modelData.key
                    implicitHeight: 38; implicitWidth: pLbl.implicitWidth + 22; radius: 19
                    color: sel ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.09)
                    border.width: sel ? 2 : 1; border.color: sel ? "#93C5FD" : Qt.rgba(1, 1, 1, 0.20)
                    Text { id: pLbl; anchors.centerIn: parent; text: modelData.label; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                    KidsTapFeedback { onTapped: { studio.paperMode = modelData.key; paintCanvas.requestPaint() } }
                }
            }

            Rectangle { width: 1; height: 24; color: Qt.rgba(1, 1, 1, 0.18) }

            // Coloring Book Outlines
            Repeater {
                model: [
                    { key: "none",   label: "Free" },
                    { key: "rocket", label: "🚀" },
                    { key: "car",    label: "🏎️" },
                    { key: "dino",   label: "🦖" },
                    { key: "castle", label: "🏰" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool sel: studio.coloringPage === modelData.key
                    implicitHeight: 38; implicitWidth: Math.max(44, cLbl.implicitWidth + 20); radius: 19
                    color: sel ? "#A855F7" : Qt.rgba(1, 1, 1, 0.09)
                    border.width: sel ? 2 : 1; border.color: sel ? "#E9D5FF" : Qt.rgba(1, 1, 1, 0.20)
                    Text { id: cLbl; anchors.centerIn: parent; text: modelData.label; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: { studio.coloringPage = modelData.key; paintCanvas.requestPaint() } }
                }
            }

            Item { Layout.fillWidth: true }

            // Status toast pill
            Rectangle {
                visible: studio.saveBanner.length > 0
                implicitHeight: 36; implicitWidth: sbTxt.implicitWidth + 22; radius: 18
                color: "#16A34A"; border.width: 1.5; border.color: "#86EFAC"
                Text { id: sbTxt; anchors.centerIn: parent; text: studio.saveBanner; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
            }

            // Undo
            Rectangle {
                implicitHeight: 38; implicitWidth: 86; radius: 19
                opacity: studio.strokes.length > 0 ? 1.0 : 0.42
                color: Qt.rgba(1, 1, 1, 0.12); border.width: 1.2; border.color: Qt.rgba(0.8, 0.9, 1.0, 0.30)
                Text { anchors.centerIn: parent; text: "↩ Undo"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                KidsTapFeedback { tapEnabled: studio.strokes.length > 0; onTapped: studio.undoLast() }
            }

            // 2-Tap Safe Clear
            Rectangle {
                implicitHeight: 38; implicitWidth: studio.confirmClear ? 116 : 84; radius: 19
                color: studio.confirmClear ? "#DC2626" : Qt.rgba(0.94, 0.27, 0.27, 0.26)
                border.width: 1.4; border.color: studio.confirmClear ? "#FECACA" : "#FCA5A5"
                Text { anchors.centerIn: parent; text: studio.confirmClear ? "Tap Again!" : "🗑 Clear"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                KidsTapFeedback { onTapped: studio.clearAll() }
            }

            // Save to My Stuff
            Rectangle {
                implicitHeight: 38; implicitWidth: 112; radius: 19
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#22C55E" }
                    GradientStop { position: 1.0; color: "#15803D" }
                }
                border.width: 1.6; border.color: "#86EFAC"
                Text { anchors.centerIn: parent; text: studio.savingNow ? "Saving…" : "💾 Save"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                KidsTapFeedback { tapEnabled: !studio.savingNow; onTapped: studio.saveMasterpiece() }
            }
        }

        // ==================== MIDDLE: TOOL DOCK + FINGER CANVAS ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10

            // Left Tools & Brush Sizes
            ColumnLayout {
                Layout.fillHeight: true
                Layout.fillWidth: false
                Layout.minimumWidth: 112
                Layout.preferredWidth: 112
                Layout.maximumWidth: 112
                spacing: 6

                Repeater {
                    model: [
                        { key: "marker",  icon: "🖊", label: "Marker",  c: "#3B82F6" },
                        { key: "crayon",  icon: "🖍", label: "Crayon",  c: "#F59E0B" },
                        { key: "rainbow", icon: "🌈", label: "Rainbow", c: "#EC4899" },
                        { key: "glow",    icon: "✨", label: "Glow",    c: "#8B5CF6" },
                        { key: "stamp",   icon: "🚀", label: "Stamps",  c: "#10B981" },
                        { key: "eraser",  icon: "🧽", label: "Eraser",  c: "#64748B" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool sel: studio.activeTool === modelData.key
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 44
                        radius: 16
                        color: sel ? modelData.c : Qt.rgba(1, 1, 1, 0.08)
                        border.width: sel ? 2.2 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.18)
                        RowLayout {
                            anchors.centerIn: parent; spacing: 5
                            Text { text: modelData.icon; font.pixelSize: 18 }
                            Text { text: modelData.label; color: "#FFFFFF"; font.pixelSize: 12; font.bold: true }
                        }
                        KidsTapFeedback { onTapped: studio.activeTool = modelData.key }
                    }
                }

                // 4 Brush Sizes
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: 46; radius: 15
                    color: Qt.rgba(1, 1, 1, 0.07); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 4; spacing: 2
                        Repeater {
                            model: [8, 16, 28, 42]
                            delegate: Rectangle {
                                required property int modelData
                                readonly property bool sel: studio.brushSize === modelData
                                Layout.fillWidth: true; Layout.fillHeight: true; radius: 10
                                color: sel ? Qt.rgba(0.22, 0.74, 0.97, 0.36) : "transparent"
                                border.width: sel ? 1.5 : 0; border.color: "#7DD3FC"
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: Math.max(7, Math.min(22, modelData * 0.52))
                                    height: width; radius: width / 2
                                    color: "#FFFFFF"
                                }
                                KidsTapFeedback { onTapped: studio.brushSize = modelData }
                            }
                        }
                    }
                }
            }

            // Main Finger-Drawing Canvas Stage
            Rectangle {
                id: canvasFrame
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 20
                clip: true
                color: studio.paperBgColor()
                border.width: 2.5
                border.color: studio.paperMode === "white" ? "#CBD5E1" : "#60A5FA"

                Canvas {
                    id: paintCanvas
                    anchors.fill: parent
                    property bool exportMode: false
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        // Backdrop
                        if (studio.paperMode === "space") {
                            const g = ctx.createLinearGradient(0, 0, 0, height)
                            g.addColorStop(0, "#050819"); g.addColorStop(1, "#111B3F")
                            ctx.fillStyle = g; ctx.fillRect(0, 0, width, height)
                            ctx.fillStyle = "rgba(255,255,255,0.65)"
                            for (let s = 0; s < 42; s++) {
                                const sx = ((s * 97 + 23) % 100) / 100 * width
                                const sy = ((s * 53 + 11) % 100) / 100 * height
                                const sr = (s % 3) + 1.0
                                ctx.beginPath(); ctx.arc(sx, sy, sr, 0, Math.PI * 2); ctx.fill()
                            }
                        } else {
                            ctx.fillStyle = studio.paperBgColor()
                            ctx.fillRect(0, 0, width, height)
                        }
                        // All saved strokes
                        for (let i = 0; i < studio.strokes.length; i++) {
                            studio.drawOneStroke(ctx, studio.strokes[i])
                        }
                        if (studio.currentStroke) {
                            studio.drawOneStroke(ctx, studio.currentStroke)
                        }
                        // Crisp coloring book guide on top so kid can color freely without erasing lines
                        studio.drawColoringGuide(ctx, width, height, studio.coloringPage)
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    preventStealing: true
                    onPressed: mouse => {
                        studio.confirmClear = false
                        if (studio.activeTool === "stamp") {
                            const next = studio.strokes.slice(-60)
                            next.push({ tool: "stamp", stamp: studio.activeStamp, size: studio.brushSize, x: mouse.x, y: mouse.y })
                            studio.strokes = next
                            paintCanvas.requestPaint()
                            return
                        }
                        studio.currentStroke = {
                            tool: studio.activeTool,
                            color: studio.activeColor,
                            size: studio.brushSize,
                            points: [{ x: mouse.x, y: mouse.y, hue: studio.rainbowHue }]
                        }
                        paintCanvas.requestPaint()
                    }
                    onPositionChanged: mouse => {
                        if (!studio.currentStroke) return
                        studio.rainbowHue = (studio.rainbowHue + 4) % 360
                        studio.currentStroke.points.push({ x: mouse.x, y: mouse.y, hue: studio.rainbowHue })
                        paintCanvas.requestPaint()
                    }
                    onReleased: {
                        if (!studio.currentStroke) return
                        const next = studio.strokes.slice(-60)
                        next.push(studio.currentStroke)
                        studio.strokes = next
                        studio.currentStroke = null
                        paintCanvas.requestPaint()
                    }
                }

                // Stamp Picker Floating Strip (appears only when Stamps tool is selected!)
                Rectangle {
                    visible: studio.activeTool === "stamp"
                    anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter; anchors.topMargin: 10
                    implicitHeight: 54; implicitWidth: stampRow.implicitWidth + 20; radius: 27
                    color: Qt.rgba(0.06, 0.10, 0.24, 0.92); border.width: 2; border.color: "#86EFAC"
                    RowLayout {
                        id: stampRow
                        anchors.centerIn: parent; spacing: 6
                        Repeater {
                            model: studio.stampChoices
                            delegate: Rectangle {
                                required property string modelData
                                readonly property bool sel: studio.activeStamp === modelData
                                width: 42; height: 42; radius: 21
                                color: sel ? "#10B981" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 2 : 0; border.color: "#FFFFFF"
                                Text { anchors.centerIn: parent; text: modelData; font.pixelSize: 24 }
                                KidsTapFeedback { onTapped: studio.activeStamp = modelData }
                            }
                        }
                    }
                }
            }
        }

        // ==================== BOTTOM 12-COLOR GLOSSY PAINT PALETTE ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 52
            spacing: 10

            Item { Layout.fillWidth: true }
            Repeater {
                model: studio.paletteColors
                delegate: Rectangle {
                    required property string modelData
                    readonly property bool sel: studio.activeColor === modelData && studio.activeTool !== "eraser" && studio.activeTool !== "rainbow"
                    width: sel ? 48 : 40
                    height: width
                    radius: width / 2
                    color: modelData
                    border.width: sel ? 3.5 : 2
                    border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.45)
                    Behavior on width { NumberAnimation { duration: 100 } }
                    KidsTapFeedback {
                        activeRadius: parent.radius
                        onTapped: {
                            studio.activeColor = modelData
                            if (studio.activeTool === "eraser" || studio.activeTool === "stamp") studio.activeTool = "marker"
                        }
                    }
                }
            }
            Item { Layout.fillWidth: true }
        }
    }
}
