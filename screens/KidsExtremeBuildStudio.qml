import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Item {
    id: ext
    required property var core
    property string workshop: "blocks"   // blocks | mech | dino | track
    property string saveBanner: ""
    signal backRequested()

    // ---- Shared Canvas Helpers ----
    function rRect(ctx, x, y, w, h, r) {
        const rr = Math.min(r, w / 2, h / 2)
        ctx.beginPath()
        ctx.moveTo(x + rr, y)
        ctx.lineTo(x + w - rr, y)
        ctx.quadraticCurveTo(x + w, y, x + w, y + rr)
        ctx.lineTo(x + w, y + h - rr)
        ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h)
        ctx.lineTo(x + rr, y + h)
        ctx.quadraticCurveTo(x, y + h, x, y + h - rr)
        ctx.lineTo(x, y + rr)
        ctx.quadraticCurveTo(x, y, x + rr, y)
        ctx.closePath()
    }

    function saveCanvas(title) {
        if (!core) return
        if (core.kidsTempArtPath && core.saveJuniorArtworkFile) {
            stageFrame.grabToImage(function(res) {
                const p = core.kidsTempArtPath(workshop)
                if (res && res.saveToFile(p)) core.saveJuniorArtworkFile(title, p)
            })
        } else if (core.saveJuniorArtwork) {
            core.saveJuniorArtwork(title, mainCanvas.toDataURL("image/png"))
        }
    }

    // ---- 1. BLOCKS STATE ----
    readonly property int bCols: 18
    readonly property int bRows: 10
    property string bType: "brick2"      // brick1|brick2|brick4|roof|window|door|tree|lava|turret|rocket|tnt|erase
    property string bColor: "#EF4444"
    property string bWorld: "night"      // night|day|mars|lava
    property var bPlaced: []
    property var bBackup: null
    property var bDebris: []
    property var bSparks: []
    property var bLasers: []
    property real bShake: 0

    // ---- 2. MECH STATE ----
    property string mHead: "visor"       // visor|dino|samurai|astro|crown
    property string mCore: "arc"         // arc|lava|matrix|shield
    property string mWeapon: "plasma"    // plasma|sword|missile|hammer
    property string mLegs: "titan"       // titan|jets|claws|treads
    property string mPaint: "#3B82F6"
    property string mGlow: "#38BDF8"
    property int mLaserT: 0
    property bool mFly: false
    property bool mDance: false
    property real mFlyY: 0

    // ---- 3. DINO STATE ----
    property string dSpecies: "trex"     // trex|tri|stego|dragon
    property string dBack: "wings"       // spikes|wings|fire|plates
    property string dGear: "shades"      // shades|crown|helmet|horn|none
    property string dTail: "laser"       // club|laser|flame
    property string dPattern: "stripes"  // stripes|spots|chrome|clean
    property string dColor: "#22C55E"
    property string dAccent: "#FACC15"
    property int dFireT: 0
    property int dStompT: 0
    property real dJumpY: 0
    property real dJumpVy: 0

    // ---- 4. TRACK STATE ----
    property string tRide: "bugatti"     // bugatti|monster|coaster|rocket|dino
    property string tWorld: "tokyo"      // tokyo|volcano|space|rainbow
    property var tPoints: []
    property var tBoosts: []
    property bool tRiding: false
    property real tRideIdx: 0
    property real tRideSpd: 3.2
    property int tScore: 0
    property var tSparks: []

    property int animTick: 0

    function openWorkshop(kind) {
        workshop = kind
        if (kind === "blocks" && bPlaced.length === 0) loadBlueprint("castle")
        if (kind === "track" && tPoints.length === 0) makeTrackPreset("crazy")
        mainCanvas.requestPaint()
    }

    function loadBlueprint(kind) {
        bDebris = []; bBackup = null
        let arr = []
        function add(c, r, w, col, type) { arr.push({ c: c, r: r, w: w, col: col, type: type }) }
        if (kind === "castle") {
            for (let r = 5; r <= 9; r++) { add(3, r, 2, "#6366F1", "brick2"); add(13, r, 2, "#6366F1", "brick2") }
            for (let c = 5; c <= 11; c += 2) { add(c, 7, 2, "#8B5CF6", "brick2"); add(c, 8, 2, "#8B5CF6", "brick2"); add(c, 9, 2, "#8B5CF6", "brick2") }
            add(8, 8, 2, "#78350F", "door"); add(8, 9, 2, "#78350F", "door")
            add(3, 4, 2, "#EC4899", "roof"); add(13, 4, 2, "#EC4899", "roof")
            add(6, 7, 1, "#38BDF8", "window"); add(11, 7, 1, "#38BDF8", "window")
            add(8, 6, 2, "#FACC15", "turret"); add(1, 9, 1, "#22C55E", "tree"); add(16, 9, 1, "#22C55E", "tree")
            add(8, 5, 1, "#EF4444", "tnt")
        } else if (kind === "space") {
            for (let c = 3; c <= 13; c += 2) add(c, 9, 2, "#334155", "brick2")
            for (let r = 6; r <= 8; r++) { add(4, r, 2, "#0EA5E9", "brick2"); add(12, r, 2, "#0EA5E9", "brick2") }
            add(6, 8, 4, "#38BDF8", "brick4"); add(7, 7, 2, "#FACC15", "window")
            add(4, 5, 2, "#A855F7", "turret"); add(12, 5, 2, "#A855F7", "turret")
            add(8, 6, 2, "#EF4444", "rocket"); add(15, 9, 1, "#F97316", "lava"); add(2, 9, 1, "#F97316", "lava")
        } else if (kind === "volcano") {
            for (let c = 4; c <= 13; c++) add(c, 9, 1, "#451A03", "brick1")
            for (let c = 5; c <= 12; c++) add(c, 8, 1, "#78350F", "brick1")
            for (let c = 6; c <= 11; c++) add(c, 7, 1, "#9A3412", "brick1")
            for (let c = 7; c <= 10; c++) add(c, 6, 1, "#B91C1C", "brick1")
            add(8, 5, 2, "#F97316", "lava"); add(8, 6, 2, "#F97316", "lava"); add(9, 7, 1, "#EF4444", "tnt")
            add(2, 9, 1, "#22C55E", "tree"); add(15, 9, 1, "#22C55E", "tree")
        } else {
            for (let r = 6; r <= 9; r++) { add(2, r, 2, "#FACC15", "brick2"); add(14, r, 2, "#FACC15", "brick2") }
            add(4, 5, 4, "#EF4444", "brick4"); add(8, 5, 4, "#EF4444", "brick4"); add(12, 5, 4, "#EF4444", "brick4")
            add(6, 4, 2, "#38BDF8", "turret"); add(10, 4, 2, "#38BDF8", "turret"); add(8, 9, 2, "#38BDF8", "rocket")
        }
        bPlaced = arr
        mainCanvas.requestPaint()
    }

    function detonateBlocks() {
        if (!bPlaced.length) return
        bBackup = bPlaced.slice()
        const w = mainCanvas.width > 100 ? mainCanvas.width : 800
        const h = mainCanvas.height > 100 ? mainCanvas.height : 460
        const cw = w / bCols, ch = h / bRows
        let deb = []
        for (let b of bPlaced) {
            deb.push({
                x: b.c * cw + (b.w * cw) / 2, y: b.r * ch + ch / 2,
                w: b.w * cw - 4, h: ch - 4, col: b.col, type: b.type,
                vx: (Math.random() - 0.5) * 18, vy: -9 - Math.random() * 14,
                rot: 0, vr: (Math.random() - 0.5) * 0.35
            })
        }
        let sp = bSparks.slice()
        const cols = ["#EF4444", "#F97316", "#FACC15", "#FFFFFF"]
        for (let i = 0; i < 40; i++) {
            sp.push({ x: w * 0.5 + (Math.random() - 0.5) * 240, y: h * 0.62 + (Math.random() - 0.5) * 120, vx: (Math.random() - 0.5) * 16, vy: -5 - Math.random() * 12, r: 7 + Math.random() * 10, col: cols[i % 4], life: 32 })
        }
        bDebris = deb; bSparks = sp; bPlaced = []; bShake = 18
        if (core && core.speakKids) core.speakKids("Ka-boom! What an awesome blast!")
        mainCanvas.requestPaint()
    }

    function placeBlockAt(px, py) {
        const w = Math.max(1, mainCanvas.width), h = Math.max(1, mainCanvas.height)
        const c = Math.max(0, Math.min(bCols - 1, Math.floor((px / w) * bCols)))
        const row = Math.max(0, Math.min(bRows - 1, Math.floor((py / h) * bRows)))
        const bw = bType === "brick4" ? 4 : bType === "brick2" ? 2 : 1
        const cc = Math.min(bCols - bw, c)
        let arr = bPlaced.filter(b => !(b.r === row && b.c < cc + bw && b.c + b.w > cc))
        if (bType !== "erase") arr.push({ c: cc, r: row, w: bw, col: bColor, type: bType })
        bPlaced = arr
        mainCanvas.requestPaint()
    }

    function makeTrackPreset(kind) {
        const w = mainCanvas.width > 100 ? mainCanvas.width : 840
        const h = mainCanvas.height > 100 ? mainCanvas.height : 480
        const base = h * 0.72
        let pts = (kind === "crazy") ? [] : tPoints.slice()
        let bsts = (kind === "crazy") ? [] : tBoosts.slice()
        if (kind === "crazy") {
            tRiding = false; tRideIdx = 0; tScore = 0
            for (let i = 0; i <= 22; i++) pts.push({ x: 30 + i * 8, y: base - Math.sin((i / 22) * Math.PI) * 52 })
            const lx = 285, ly = base - 95, lr = 84
            for (let a = 0; a <= 40; a++) {
                const ang = Math.PI * 0.5 - (a / 40) * Math.PI * 2
                pts.push({ x: lx + Math.cos(ang) * lr + a * 0.8, y: ly + Math.sin(ang) * lr })
            }
            bsts.push(Math.max(0, pts.length - 42))
            const sx = pts[pts.length - 1].x
            for (let i = 1; i <= 44; i++) {
                const t = i / 44
                pts.push({ x: sx + t * Math.max(280, w - sx - 40), y: base - Math.abs(Math.sin(t * Math.PI * 2.5)) * 135 })
            }
            bsts.push(Math.floor(pts.length * 0.74))
        } else if (kind === "loop") {
            const last = pts.length ? pts[pts.length - 1] : { x: 40, y: base }
            const lx = Math.min(w - 110, last.x + 85), ly = Math.max(105, last.y - 82), lr = 78
            for (let a = 0; a <= 36; a++) {
                const ang = Math.PI * 0.5 - (a / 36) * Math.PI * 2
                pts.push({ x: lx + Math.cos(ang) * lr + a * 0.6, y: ly + Math.sin(ang) * lr })
            }
            bsts.push(Math.max(0, pts.length - 36))
        } else if (kind === "hill") {
            const last = pts.length ? pts[pts.length - 1] : { x: 40, y: base }
            for (let i = 1; i <= 22; i++) {
                const t = i / 22
                pts.push({ x: Math.min(w - 30, last.x + t * 180), y: last.y - Math.sin(t * Math.PI) * 140 })
            }
        } else if (kind === "boost") {
            const last = pts.length ? pts[pts.length - 1] : { x: 40, y: base }
            bsts.push(pts.length)
            for (let i = 1; i <= 16; i++) pts.push({ x: Math.min(w - 30, last.x + i * 10), y: last.y })
        }
        tPoints = pts; tBoosts = bsts
        mainCanvas.requestPaint()
    }

    Timer {
        interval: 33
        running: ext.visible
        repeat: true
        onTriggered: {
            ext.animTick++
            if (ext.workshop === "blocks") {
                if (ext.bShake > 0.5) ext.bShake *= 0.86
                const h = mainCanvas.height > 100 ? mainCanvas.height : 460
                if (ext.bDebris.length > 0) {
                    for (let d of ext.bDebris) {
                        d.x += d.vx; d.y += d.vy; d.vy += 0.62; d.rot += d.vr
                        if (d.y > h - 14) { d.y = h - 14; d.vy *= -0.45; d.vx *= 0.78 }
                    }
                }
                if (ext.bSparks.length > 0) {
                    let ks = []
                    for (let p of ext.bSparks) { p.x += p.vx; p.y += p.vy; p.vy += 0.3; p.life--; if (p.life > 0) ks.push(p) }
                    ext.bSparks = ks
                }
            } else if (ext.workshop === "mech") {
                if (ext.mLaserT > 0) ext.mLaserT--
                ext.mFlyY += ((ext.mFly ? 64 + Math.sin(ext.animTick * 0.16) * 14 : 0) - ext.mFlyY) * 0.16
            } else if (ext.workshop === "dino") {
                if (ext.dFireT > 0) ext.dFireT--
                if (ext.dStompT > 0) ext.dStompT--
                ext.dJumpY += ext.dJumpVy
                if (ext.dJumpY > 0 || ext.dJumpVy > 0) ext.dJumpVy -= 0.78
                if (ext.dJumpY < 0) { ext.dJumpY = 0; ext.dJumpVy = 0; ext.dStompT = 14 }
            } else if (ext.workshop === "track") {
                if (ext.tRiding && ext.tPoints.length > 2) {
                    const i0 = Math.floor(ext.tRideIdx)
                    const p0 = ext.tPoints[i0], p1 = ext.tPoints[Math.min(ext.tPoints.length - 1, i0 + 1)]
                    const ang = Math.atan2(p1.y - p0.y, p1.x - p0.x)
                    ext.tRideSpd = Math.max(1.3, Math.min(4.8, ext.tRideSpd + Math.sin(ang) * 0.14))
                    for (let bi of ext.tBoosts) if (Math.abs(bi - i0) < 3) ext.tRideSpd = 4.6
                    ext.tRideIdx += ext.tRideSpd * 0.45
                    ext.tScore += Math.round(ext.tRideSpd * 2)
                    if (ext.tRideIdx >= ext.tPoints.length - 1) { ext.tRideIdx = 0; ext.tRideSpd = 3.2 }
                    const cols = ["#38BDF8", "#FACC15", "#EC4899", "#4ADE80", "#F97316"]
                    let sp = ext.tSparks.slice()
                    sp.push({ x: p0.x, y: p0.y, vx: -Math.cos(ang) * 4, vy: -Math.sin(ang) * 4, r: 6, col: cols[ext.animTick % cols.length], life: 16 })
                    ext.tSparks = sp.filter(s => { s.x += s.vx; s.y += s.vy; s.life--; return s.life > 0 })
                }
            }
            mainCanvas.requestPaint()
        }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 10

        // Header
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Rectangle {
                implicitHeight: 42; implicitWidth: 142; radius: 21
                color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#DDD6FE"
                Text { anchors.centerIn: parent; text: "← Workshops"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                KidsTapFeedback { onTapped: ext.backRequested() }
            }
            Text {
                text: ext.workshop === "blocks" ? "🧱 EXTREME 3D NEON BLOCK CITY"
                    : ext.workshop === "mech"   ? "🤖 MEGA MECH ROBOT LAB"
                    : ext.workshop === "dino"   ? "🦖 CYBER DINO CREATOR"
                    : "🎢 EXTREME COASTER & TRACK BUILDER"
                color: ext.workshop === "blocks" ? "#DDD6FE" : ext.workshop === "mech" ? "#38BDF8" : ext.workshop === "dino" ? "#86EFAC" : "#F9A8D4"
                font.family: Theme.display; font.pixelSize: 22; font.bold: true
            }
            Item { Layout.fillWidth: true }
            Text { visible: ext.saveBanner.length > 0; text: ext.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
            Rectangle {
                implicitHeight: 40; implicitWidth: 132; radius: 20; color: "#22C55E"
                Text { anchors.centerIn: parent; text: "💾 Save Build"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                KidsTapFeedback { onTapped: ext.saveCanvas(ext.workshop === "blocks" ? "My Extreme Block City" : ext.workshop === "mech" ? "My Mega Mech Robot" : ext.workshop === "dino" ? "My Cyber Super-Dino" : "My Extreme Stunt Track") }
            }
        }

        // Main Split: Controls Left + Interactive Canvas Stage Right
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12

            Flickable {
                Layout.preferredWidth: 320; Layout.minimumWidth: 320; Layout.maximumWidth: 320; Layout.fillHeight: true
                contentWidth: 320; contentHeight: ctrlCol.implicitHeight + 24; clip: true

                Column {
                    id: ctrlCol; width: 312; spacing: 10

                    // --- BLOCKS CONTROLS ---
                    Column {
                        width: 312; spacing: 10; visible: ext.workshop === "blocks"
                        Text { text: "3D LEGO & SPECIAL BLOCKS"; color: "#DDD6FE"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [
                                    {k:"brick1",l:"1×1"},{k:"brick2",l:"2×1"},{k:"brick4",l:"4×1 Beam"},{k:"roof",l:"▲ Roof"},
                                    {k:"window",l:"⊞ Win"},{k:"door",l:"🚪 Door"},{k:"tree",l:"🌳 Tree"},{k:"lava",l:"🔥 Lava"},
                                    {k:"turret",l:"⚡ Laser"},{k:"rocket",l:"🚀 Pad"},{k:"tnt",l:"💣 TNT"},{k:"erase",l:"🧽 Erase"}
                                ]
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool sel: ext.bType === modelData.k
                                    height: 42; width: blLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#7C3AED" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: blLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.bType = modelData.k }
                                }
                            }
                        }
                        Text { text: "BRICK COLOR"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: ["#EF4444","#F97316","#FACC15","#22C55E","#06B6D4","#3B82F6","#8B5CF6","#EC4899","#F8FAFC","#475569"]
                                delegate: Rectangle {
                                    required property string modelData
                                    width: 38; height: 38; radius: 19; color: modelData
                                    border.width: ext.bColor === modelData ? 3 : 1.5; border.color: "#FFF"
                                    KidsTapFeedback { onTapped: { ext.bColor = modelData; if (ext.bType === "erase") ext.bType = "brick2" } }
                                }
                            }
                        }
                        Text { text: "INSTANT STARTER BASES"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"castle",l:"🏰 Castle"},{k:"space",l:"🚀 Space"},{k:"volcano",l:"🌋 Volcano"},{k:"garage",l:"🏎️ Garage"}]
                                delegate: Rectangle {
                                    required property var modelData
                                    height: 42; width: bpLbl.implicitWidth + 28; radius: 14; color: "#F59E0B"; border.width: 1; border.color: "#FEF08A"
                                    Text { id: bpLbl; anchors.centerIn: parent; text: modelData.l; color: "#0F172A"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.loadBlueprint(modelData.k) }
                                }
                            }
                        }
                        Text { text: "WORLD BACKDROP"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"night",l:"🌙 Night"},{k:"day",l:"☀️ City"},{k:"mars",l:"🌌 Mars"},{k:"lava",l:"🌋 Lava"}]
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool sel: ext.bWorld === modelData.k
                                    height: 42; width: bwLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#2563EB" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: bwLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.bWorld = modelData.k }
                                }
                            }
                        }
                        Rectangle {
                            width: 308; height: 54; radius: 16; color: "#DC2626"; border.width: 2; border.color: "#FEF08A"
                            Text { anchors.centerIn: parent; text: "💣 DETONATE BOOM!"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                            KidsTapFeedback { onTapped: ext.detonateBlocks() }
                        }
                        Row {
                            spacing: 6
                            Rectangle {
                                visible: ext.bBackup !== null; height: 44; width: 150; radius: 14; color: "#22C55E"
                                Text { anchors.centerIn: parent; text: "↩️ Rebuild"; color: "#052E16"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: { ext.bPlaced = ext.bBackup.slice(); ext.bDebris = []; ext.bBackup = null } }
                            }
                            Rectangle {
                                height: 44; width: 150; radius: 14; color: Qt.rgba(1,1,1,0.12); border.width: 1; border.color: Qt.rgba(1,1,1,0.25)
                                Text { anchors.centerIn: parent; text: "🗑️ Clear"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: { ext.bPlaced = []; ext.bDebris = []; ext.bBackup = null } }
                            }
                        }
                    }

                    // --- MECH CONTROLS ---
                    Column {
                        width: 312; spacing: 10; visible: ext.workshop === "mech"
                        Text { text: "ROBOT HEAD"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"visor",l:"🤖 Visor"},{k:"dino",l:"🦖 Dino"},{k:"samurai",l:"⚔️ Samurai"},{k:"astro",l:"👩‍🚀 Dome"},{k:"crown",l:"👑 King"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.mHead === modelData.k
                                    height: 42; width: mhLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#F59E0B" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FEF08A" : Qt.rgba(1,1,1,0.22)
                                    Text { id: mhLbl; anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.mHead = modelData.k }
                                }
                            }
                        }
                        Text { text: "POWER CORE & WEAPONS"; color: "#F9A8D4"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"arc",l:"⚡ Arc"},{k:"lava",l:"🔥 Lava"},{k:"matrix",l:"💎 Cyber"},{k:"shield",l:"🛡️ Crest"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.mCore === modelData.k
                                    height: 42; width: mcLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#EC4899" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: mcLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.mCore = modelData.k }
                                }
                            }
                        }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"plasma",l:"⚡ Plasma"},{k:"sword",l:"🗡️ Laser Blade"},{k:"missile",l:"🚀 Missiles"},{k:"hammer",l:"🔨 Hammer"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.mWeapon === modelData.k
                                    height: 42; width: mwLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#7C3AED" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: mwLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.mWeapon = modelData.k }
                                }
                            }
                        }
                        Text { text: "LEGS & ARMOR COLORS"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"titan",l:"🦵 Titan"},{k:"jets",l:"🚀 Hover"},{k:"claws",l:"🦖 Claws"},{k:"treads",l:"🚜 Treads"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.mLegs === modelData.k
                                    height: 42; width: mlLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#2563EB" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: mlLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.mLegs = modelData.k }
                                }
                            }
                        }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: ["#3B82F6","#EF4444","#FACC15","#22C55E","#A855F7","#EC4899","#F97316","#E2E8F0"]
                                delegate: Rectangle {
                                    required property string modelData
                                    width: 38; height: 38; radius: 19; color: modelData; border.width: ext.mPaint === modelData ? 3 : 1.5; border.color: "#FFF"
                                    KidsTapFeedback { onTapped: ext.mPaint = modelData }
                                }
                            }
                        }
                        Row {
                            spacing: 6
                            Rectangle {
                                height: 44; width: 150; radius: 14; color: ext.mFly ? "#2563EB" : Qt.rgba(1,1,1,0.12); border.width: 1; border.color: "#93C5FD"
                                Text { anchors.centerIn: parent; text: ext.mFly ? "⏹ Land" : "🚀 Jetpack Fly"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: ext.mFly = !ext.mFly }
                            }
                            Rectangle {
                                height: 44; width: 150; radius: 14; color: ext.mDance ? "#EC4899" : Qt.rgba(1,1,1,0.12); border.width: 1; border.color: "#F9A8D4"
                                Text { anchors.centerIn: parent; text: ext.mDance ? "⏹ Stop" : "💃 Dance!"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: ext.mDance = !ext.mDance }
                            }
                        }
                        Rectangle {
                            width: 308; height: 54; radius: 16; color: "#DC2626"; border.width: 2; border.color: "#FEF08A"
                            Text { anchors.centerIn: parent; text: "⚡ FIRE MEGA LASERS!"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                            KidsTapFeedback { onTapped: { ext.mLaserT = 40; if (ext.core && ext.core.speakKids) ext.core.speakKids("Firing mega plasma cannons!") } }
                        }
                    }

                    // --- DINO CONTROLS ---
                    Column {
                        width: 312; spacing: 10; visible: ext.workshop === "dino"
                        Text { text: "DINO SPECIES"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"trex",l:"🦖 T-Rex"},{k:"tri",l:"🛡️ Triceratops"},{k:"stego",l:"🌵 Stego"},{k:"dragon",l:"🐉 Dragon"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.dSpecies === modelData.k
                                    height: 42; width: dsLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#F59E0B" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FEF08A" : Qt.rgba(1,1,1,0.22)
                                    Text { id: dsLbl; anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.dSpecies = modelData.k }
                                }
                            }
                        }
                        Text { text: "SUPER BACK & HEAD GEAR"; color: "#F9A8D4"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"spikes",l:"💎 Crystals"},{k:"wings",l:"🚀 Jet Wings"},{k:"fire",l:"🔥 Fire Mane"},{k:"plates",l:"🛡️ Plates"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.dBack === modelData.k
                                    height: 42; width: dbLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#EC4899" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: dbLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.dBack = modelData.k }
                                }
                            }
                        }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"shades",l:"😎 Shades"},{k:"crown",l:"👑 Crown"},{k:"helmet",l:"🪖 Helmet"},{k:"horn",l:"🦄 Horn"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.dGear === modelData.k
                                    height: 42; width: dgLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#7C3AED" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: dgLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.dGear = modelData.k }
                                }
                            }
                        }
                        Text { text: "DINO COLORS"; color: "#86EFAC"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: ["#22C55E","#EF4444","#3B82F6","#A855F7","#F97316","#06B6D4","#EC4899","#FACC15"]
                                delegate: Rectangle {
                                    required property string modelData
                                    width: 38; height: 38; radius: 19; color: modelData; border.width: ext.dColor === modelData ? 3 : 1.5; border.color: "#FFF"
                                    KidsTapFeedback { onTapped: ext.dColor = modelData }
                                }
                            }
                        }
                        Row {
                            spacing: 6
                            Rectangle {
                                height: 44; width: 150; radius: 14; color: "#F59E0B"
                                Text { anchors.centerIn: parent; text: "💥 Mega Stomp!"; color: "#0F172A"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: ext.dStompT = 24 }
                            }
                            Rectangle {
                                height: 44; width: 150; radius: 14; color: "#2563EB"
                                Text { anchors.centerIn: parent; text: "🚀 Super Leap!"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback { onTapped: ext.dJumpVy = 16 }
                            }
                        }
                        Rectangle {
                            width: 308; height: 54; radius: 16; color: "#DC2626"; border.width: 2; border.color: "#FEF08A"
                            Text { anchors.centerIn: parent; text: "🔥 BREATHE FIRE & ROAR!"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                            KidsTapFeedback { onTapped: { ext.dFireT = 46; if (ext.core && ext.core.speakKids) ext.core.speakKids("Roooaaar! Super cyber dino fire blast!") } }
                        }
                    }

                    // --- TRACK CONTROLS ---
                    Column {
                        width: 312; spacing: 10; visible: ext.workshop === "track"
                        Text { text: "CHOOSE YOUR RIDE"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"bugatti",l:"💎 Bugatti"},{k:"monster",l:"🛻 Monster"},{k:"coaster",l:"🎢 Coaster"},{k:"rocket",l:"🚀 Sled"},{k:"dino",l:"🦖 Dino"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.tRide === modelData.k
                                    height: 42; width: trLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#F59E0B" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FEF08A" : Qt.rgba(1,1,1,0.22)
                                    Text { id: trLbl; anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.tRide = modelData.k }
                                }
                            }
                        }
                        Text { text: "ADD STUNT PIECES (OR DRAW!)"; color: "#F9A8D4"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"loop",l:"⭕ +360° Loop"},{k:"hill",l:"🏔️ +Mega Hill"},{k:"boost",l:"⚡ +Boost"},{k:"crazy",l:"🎲 Crazy Track!"}]
                                delegate: Rectangle {
                                    required property var modelData
                                    height: 42; width: tpLbl.implicitWidth + 28; radius: 14
                                    color: modelData.k === "crazy" ? "#2563EB" : "#EC4899"; border.width: 1; border.color: "#FFF"
                                    Text { id: tpLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.makeTrackPreset(modelData.k) }
                                }
                            }
                        }
                        Text { text: "TRACK WORLD"; color: "#C4B5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                        Flow {
                            width: 312; spacing: 8
                            Repeater {
                                model: [{k:"tokyo",l:"🌃 Neon"},{k:"volcano",l:"🌋 Volcano"},{k:"space",l:"🌌 Space"},{k:"rainbow",l:"🌈 Rainbow"}]
                                delegate: Rectangle {
                                    required property var modelData; readonly property bool sel: ext.tWorld === modelData.k
                                    height: 42; width: twLbl.implicitWidth + 28; radius: 14
                                    color: sel ? "#7C3AED" : Qt.rgba(1,1,1,0.10); border.width: 1; border.color: sel ? "#FFF" : Qt.rgba(1,1,1,0.22)
                                    Text { id: twLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFF"; font.pixelSize: 14; font.bold: true }
                                    KidsTapFeedback { onTapped: ext.tWorld = modelData.k }
                                }
                            }
                        }
                        Rectangle {
                            width: 308; height: 56; radius: 16; color: ext.tRiding ? "#DC2626" : "#22C55E"; border.width: 2; border.color: "#FEF08A"
                            Text { anchors.centerIn: parent; text: ext.tRiding ? "⏹ STOP RIDE" : "▶️ RIDE TRACK!"; color: ext.tRiding ? "#FFF" : "#052E16"; font.bold: true; font.pixelSize: 16 }
                            KidsTapFeedback {
                                onTapped: {
                                    if (ext.tPoints.length < 4) ext.makeTrackPreset("crazy")
                                    ext.tRiding = !ext.tRiding
                                    if (ext.tRiding) { ext.tRideIdx = 0; ext.tRideSpd = 3.2; ext.tScore = 0 }
                                }
                            }
                        }
                        Rectangle {
                            width: 308; height: 44; radius: 14; color: Qt.rgba(1,1,1,0.10); border.width: 1; border.color: Qt.rgba(1,1,1,0.22)
                            Text { anchors.centerIn: parent; text: "🗑️ Clear Track"; color: "#FFF"; font.bold: true; font.pixelSize: 14 }
                            KidsTapFeedback { onTapped: { ext.tPoints = []; ext.tBoosts = []; ext.tRiding = false } }
                        }
                    }
                }
            }

            // Interactive Canvas Stage
            Rectangle {
                id: stageFrame
                Layout.fillWidth: true; Layout.fillHeight: true
                radius: 20; clip: true; color: "#05091E"
                border.width: 2; border.color: Qt.rgba(0.58, 0.77, 1, 0.5)

                Canvas {
                    id: mainCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        if (w < 10 || h < 10) return
                        ctx.clearRect(0, 0, w, h)

                        if (ext.workshop === "blocks") {
                            const cw = w / ext.bCols, ch = h / ext.bRows
                            ctx.save()
                            if (ext.bShake > 0.5) ctx.translate((Math.random() - 0.5) * ext.bShake, (Math.random() - 0.5) * ext.bShake)
                            const g = ctx.createLinearGradient(0, 0, 0, h)
                            if (ext.bWorld === "night") { g.addColorStop(0, "#05091E"); g.addColorStop(0.65, "#1E1B4B"); g.addColorStop(1, "#0F172A") }
                            else if (ext.bWorld === "day") { g.addColorStop(0, "#0284C7"); g.addColorStop(1, "#BAE6FD") }
                            else if (ext.bWorld === "mars") { g.addColorStop(0, "#1C0A16"); g.addColorStop(1, "#C2410C") }
                            else { g.addColorStop(0, "#1A0505"); g.addColorStop(1, "#EA580C") }
                            ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                            ctx.strokeStyle = ext.bWorld === "day" ? "rgba(15,23,42,0.10)" : "rgba(148,163,184,0.12)"; ctx.lineWidth = 1
                            for (let c = 1; c < ext.bCols; c++) { ctx.beginPath(); ctx.moveTo(c * cw, 0); ctx.lineTo(c * cw, h); ctx.stroke() }
                            for (let r = 1; r < ext.bRows; r++) { ctx.beginPath(); ctx.moveTo(0, r * ch); ctx.lineTo(w, r * ch); ctx.stroke() }
                            ctx.fillStyle = ext.bWorld === "mars" ? "#9A3412" : ext.bWorld === "lava" ? "#F97316" : "#16A34A"
                            ctx.fillRect(0, h - 8, w, 8)

                            function drawBrick(x, y, bw, bh, col, type, span) {
                                if (type === "roof") {
                                    ctx.fillStyle = col; ctx.strokeStyle = "rgba(255,255,255,0.65)"; ctx.lineWidth = 2
                                    ctx.beginPath(); ctx.moveTo(x + bw / 2, y); ctx.lineTo(x + bw, y + bh); ctx.lineTo(x, y + bh); ctx.closePath(); ctx.fill(); ctx.stroke(); return
                                }
                                if (type === "tree") {
                                    ctx.fillStyle = "#78350F"; ctx.fillRect(x + bw * 0.36, y + bh * 0.52, bw * 0.28, bh * 0.48)
                                    ctx.fillStyle = "#22C55E"; ctx.strokeStyle = "#86EFAC"; ctx.lineWidth = 2
                                    ctx.beginPath(); ctx.moveTo(x + bw / 2, y - 4); ctx.lineTo(x + bw + 4, y + bh * 0.64); ctx.lineTo(x - 4, y + bh * 0.64); ctx.closePath(); ctx.fill(); ctx.stroke(); return
                                }
                                if (type === "rocket") {
                                    ctx.fillStyle = "#334155"; ctx.fillRect(x, y + bh * 0.72, bw, bh * 0.28)
                                    const cx = x + bw / 2
                                    ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(cx - 7, y + bh * 0.68); ctx.lineTo(cx, y + bh * 0.94); ctx.lineTo(cx + 7, y + bh * 0.68); ctx.closePath(); ctx.fill()
                                    ctx.fillStyle = "#F8FAFC"; ctx.beginPath(); ctx.moveTo(cx, y - 12); ctx.quadraticCurveTo(cx + 15, y + 12, cx + 10, y + bh * 0.72); ctx.lineTo(cx - 10, y + bh * 0.72); ctx.quadraticCurveTo(cx - 15, y + 12, cx, y - 12); ctx.closePath(); ctx.fill()
                                    ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(cx, y + bh * 0.28, 6, 0, Math.PI * 2); ctx.fill(); return
                                }
                                if (type === "turret") {
                                    ctx.fillStyle = "#1E293B"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2
                                    ext.rRect(ctx, x + 2, y + bh * 0.36, bw - 4, bh * 0.64, 6); ctx.fill(); ctx.stroke()
                                    ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(x + bw / 2, y + bh * 0.36, Math.min(bw, bh) * 0.34, Math.PI, 0); ctx.fill()
                                    ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 4
                                    ctx.beginPath(); ctx.moveTo(x + bw / 2, y + bh * 0.24); ctx.lineTo(x + bw / 2 + Math.sin(ext.animTick * 0.1) * 16, y - 8); ctx.stroke(); return
                                }
                                const studs = Math.max(1, span * 2), sw = bw / studs
                                const fillCol = type === "lava" ? "#F97316" : type === "tnt" ? "#DC2626" : col
                                ctx.fillStyle = fillCol
                                for (let s = 0; s < studs; s++) ctx.fillRect(x + s * sw + sw * 0.22, y + 1, sw * 0.56, 6)
                                ctx.fillRect(x, y + 6, bw, bh - 6)
                                ctx.fillStyle = "rgba(255,255,255,0.28)"; ctx.fillRect(x, y + 6, bw, 4)
                                ctx.fillStyle = "rgba(0,0,0,0.28)"; ctx.fillRect(x, y + bh - 5, bw, 5)
                                ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 1.4; ctx.strokeRect(x, y + 6, bw, bh - 6)
                                if (type === "window") { ctx.fillStyle = "#FEF08A"; ctx.fillRect(x + bw * 0.2, y + bh * 0.28, bw * 0.6, bh * 0.52) }
                                else if (type === "door") { ctx.fillStyle = "#451A03"; ctx.fillRect(x + bw * 0.22, y + bh * 0.18, bw * 0.56, bh * 0.82); ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.arc(x + bw * 0.66, y + bh * 0.6, 3.5, 0, Math.PI * 2); ctx.fill() }
                                else if (type === "tnt") { ctx.fillStyle = "#FFF"; ctx.fillRect(x + 2, y + bh * 0.36, bw - 4, bh * 0.34); ctx.fillStyle = "#0F172A"; ctx.font = "bold 11px sans-serif"; ctx.textAlign = "center"; ctx.fillText("TNT", x + bw / 2, y + bh * 0.6) }
                            }
                            for (let b of ext.bPlaced) drawBrick(b.c * cw + 2, b.r * ch + 2, b.w * cw - 4, ch - 4, b.col, b.type, b.w)
                            for (let d of ext.bDebris) { ctx.save(); ctx.translate(d.x, d.y); ctx.rotate(d.rot); drawBrick(-d.w / 2, -d.h / 2, d.w, d.h, d.col, d.type, 1); ctx.restore() }
                            for (let p of ext.bSparks) { ctx.fillStyle = p.col; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill() }
                            ctx.restore()
                        } else if (ext.workshop === "mech") {
                            const bg = ctx.createLinearGradient(0, 0, 0, h)
                            bg.addColorStop(0, "#050A1F"); bg.addColorStop(0.65, "#172554"); bg.addColorStop(1, "#0B1120")
                            ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h)
                            const cx = w * 0.5 + (ext.mLaserT > 24 ? (Math.random() - 0.5) * 6 : 0), baseY = h * 0.84
                            ctx.strokeStyle = ext.mGlow; ctx.lineWidth = 3; ctx.globalAlpha = 0.55
                            ctx.beginPath(); ctx.ellipse(cx - 150, baseY - 26, 300, 52); ctx.stroke()
                            ctx.globalAlpha = 1
                            const sc = Math.min(1.08, h / 410)
                            const bob = ext.mDance ? Math.abs(Math.sin(ext.animTick * 0.24)) * 16 : Math.sin(ext.animTick * 0.08) * 4
                            const armW = ext.mDance ? Math.sin(ext.animTick * 0.3) * 0.6 : (ext.mLaserT > 0 ? -0.35 : 0.08)
                            ctx.save(); ctx.translate(cx, baseY - 125 * sc - ext.mFlyY - bob); ctx.scale(sc, sc)
                            if (ext.mFly || ext.mLegs === "jets") {
                                for (let jx of [-56, 56]) {
                                    ctx.fillStyle = "#334155"; ctx.fillRect(jx - 14, -46, 28, 70)
                                    const fl = (ext.mFly ? 84 : 38) + Math.random() * 20
                                    ctx.fillStyle = ext.mGlow; ctx.beginPath(); ctx.moveTo(jx - 10, 24); ctx.lineTo(jx, 24 + fl); ctx.lineTo(jx + 10, 24); ctx.closePath(); ctx.fill()
                                }
                            }
                            if (ext.mLegs === "treads") {
                                ctx.fillStyle = "#1E293B"; ctx.strokeStyle = "#94A3B8"; ctx.lineWidth = 4
                                ext.rRect(ctx, -84, 58, 168, 54, 24); ctx.fill(); ctx.stroke()
                                for (let wx = -58; wx <= 58; wx += 29) { ctx.fillStyle = ext.mGlow; ctx.beginPath(); ctx.arc(wx, 85, 13, 0, Math.PI * 2); ctx.fill() }
                            } else {
                                for (let s of [-1, 1]) {
                                    const lx = s * 34
                                    ctx.fillStyle = "#1E293B"; ctx.fillRect(lx - 14, 46, 28, 34)
                                    ctx.fillStyle = ext.mPaint; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2
                                    ext.rRect(ctx, lx - 18, 66, 36, 46, 8); ctx.fill(); ctx.stroke()
                                    ctx.fillStyle = ext.mGlow; ctx.fillRect(lx - 10, 74, 20, 8)
                                }
                            }
                            ctx.fillStyle = ext.mPaint; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2.5
                            ctx.beginPath(); ctx.moveTo(-64, -52); ctx.lineTo(64, -52); ctx.lineTo(48, 52); ctx.lineTo(-48, 52); ctx.closePath(); ctx.fill(); ctx.stroke()
                            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(0, -4, 24, 0, Math.PI * 2); ctx.fill()
                            ctx.fillStyle = ext.mCore === "lava" ? "#F97316" : ext.mCore === "shield" ? "#FACC15" : ext.mGlow
                            ctx.beginPath(); ctx.arc(0, -4, 17, 0, Math.PI * 2); ctx.fill()
                            ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.arc(0, -4, 7, 0, Math.PI * 2); ctx.fill()
                            for (let s of [-1, 1]) {
                                ctx.save(); ctx.translate(s * 68, -36); ctx.rotate(s * (armW + 0.12))
                                ctx.fillStyle = ext.mPaint; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2
                                ext.rRect(ctx, -22, -20, 44, 34, 12); ctx.fill(); ctx.stroke()
                                ctx.fillStyle = "#1E293B"; ctx.fillRect(-13, 14, 26, 52)
                                ctx.fillStyle = ext.mPaint; ext.rRect(ctx, -16, 40, 32, 34, 8); ctx.fill(); ctx.stroke()
                                if (ext.mWeapon === "plasma") {
                                    ctx.fillStyle = "#334155"; ctx.fillRect(-14, 72, 28, 36)
                                    ctx.fillStyle = ext.mGlow; ctx.fillRect(-9, 102, 18, 12)
                                    if (ext.mLaserT > 0) { ctx.fillStyle = ext.mGlow; ctx.fillRect(-8, 110, 16, 260); ctx.fillStyle = "#FFF"; ctx.fillRect(-3, 110, 6, 260) }
                                } else if (ext.mWeapon === "sword") {
                                    ctx.fillStyle = ext.mGlow; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2
                                    ctx.beginPath(); ctx.moveTo(-7, 86); ctx.lineTo(7, 86); ctx.lineTo(0, 190); ctx.closePath(); ctx.fill(); ctx.stroke()
                                } else if (ext.mWeapon === "hammer") {
                                    ctx.fillStyle = "#94A3B8"; ctx.fillRect(-5, 72, 10, 58)
                                    ctx.fillStyle = "#FACC15"; ext.rRect(ctx, -28, 124, 56, 28, 8); ctx.fill(); ctx.stroke()
                                } else {
                                    ctx.fillStyle = "#334155"; ctx.strokeStyle = "#FACC15"; ctx.fillRect(-20, -44, 40, 26); ctx.strokeRect(-20, -44, 40, 26)
                                    for (let mx of [-10, 0, 10]) { ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(mx, -31, 4.5, 0, Math.PI * 2); ctx.fill() }
                                }
                                ctx.restore()
                            }
                            ctx.save(); ctx.translate(0, -82)
                            ctx.fillStyle = ext.mPaint; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2.5
                            ext.rRect(ctx, -32, -24, 64, 50, 14); ctx.fill(); ctx.stroke()
                            if (ext.mHead === "crown") { ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(-24,-24); ctx.lineTo(-24,-46); ctx.lineTo(-8,-32); ctx.lineTo(0,-52); ctx.lineTo(8,-32); ctx.lineTo(24,-46); ctx.lineTo(24,-24); ctx.closePath(); ctx.fill() }
                            else if (ext.mHead === "samurai") { ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(0,-24); ctx.lineTo(-34,-48); ctx.lineTo(-10,-24); ctx.lineTo(10,-24); ctx.lineTo(34,-48); ctx.closePath(); ctx.fill() }
                            ctx.fillStyle = ext.mGlow; ext.rRect(ctx, -22, -6, 44, 14, 6); ctx.fill()
                            ctx.fillStyle = "#FFF"; ctx.fillRect(-16, -3, 32, 4)
                            ctx.restore(); ctx.restore()
                        } else if (ext.workshop === "dino") {
                            ctx.save()
                            if (ext.dStompT > 0) ctx.translate((Math.random() - 0.5) * ext.dStompT * 0.5, (Math.random() - 0.5) * ext.dStompT * 0.5)
                            const bg = ctx.createLinearGradient(0, 0, 0, h)
                            bg.addColorStop(0, "#090821"); bg.addColorStop(0.58, "#1E1B4B"); bg.addColorStop(0.76, "#14532D"); bg.addColorStop(1, "#052E16")
                            ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h)
                            ctx.fillStyle = "#1E1B4B"; ctx.beginPath(); ctx.moveTo(w*0.55, h*0.76); ctx.lineTo(w*0.74, h*0.24); ctx.lineTo(w*0.80, h*0.24); ctx.lineTo(w*0.98, h*0.76); ctx.closePath(); ctx.fill()
                            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.arc(w*0.77, h*0.24, 18, 0, Math.PI * 2); ctx.fill()
                            const groundY = h * 0.82, cx = w * 0.46, sc = Math.min(1.06, h / 400)
                            ctx.save(); ctx.translate(cx, groundY - 82 * sc - ext.dJumpY); ctx.scale(sc, sc)
                            if (ext.dBack === "wings") {
                                const fl = Math.sin(ext.animTick * 0.2) * 14
                                ctx.fillStyle = ext.dAccent; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2.5
                                ctx.beginPath(); ctx.moveTo(-25, -26); ctx.lineTo(-105, -108 + fl); ctx.lineTo(-18, -76 + fl * 0.5); ctx.lineTo(15, -32); ctx.closePath(); ctx.fill(); ctx.stroke()
                                ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-88, -86 + fl); ctx.lineTo(-142, -76 + fl); ctx.lineTo(-76, -66 + fl); ctx.closePath(); ctx.fill()
                            } else {
                                for (let i = 0; i < 6; i++) {
                                    const sx = -95 + i * 26, sy = -18 - Math.sin((i / 5) * Math.PI) * 34
                                    ctx.fillStyle = ext.dBack === "fire" ? "#F97316" : ext.dAccent
                                    ctx.beginPath(); ctx.moveTo(sx - 10, sy + 12); ctx.lineTo(sx, sy - 24); ctx.lineTo(sx + 10, sy + 12); ctx.closePath(); ctx.fill()
                                }
                            }
                            ctx.fillStyle = ext.dColor; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2.5
                            ctx.beginPath(); ctx.moveTo(-45, 0); ctx.quadraticCurveTo(-125, -10, -172, -32); ctx.quadraticCurveTo(-120, 34, -36, 36); ctx.closePath(); ctx.fill(); ctx.stroke()
                            for (let lx of [-34, 24]) { ext.rRect(ctx, lx - 18, 22, 36, 62, 14); ctx.fill(); ctx.stroke() }
                            ctx.beginPath(); ctx.ellipse(-76, -42, 152, 96); ctx.fill(); ctx.stroke()
                            const hx = ext.dSpecies === "tri" ? 86 : 74, hy = ext.dSpecies === "tri" ? -26 : -62
                            ctx.beginPath(); ctx.moveTo(32, -16); ctx.lineTo(hx - 14, hy + 20); ctx.lineTo(hx + 16, hy + 26); ctx.lineTo(54, 26); ctx.closePath(); ctx.fill()
                            if (ext.dSpecies === "tri") { ctx.fillStyle = ext.dAccent; ctx.beginPath(); ctx.arc(hx - 18, hy - 6, 38, Math.PI * 0.65, Math.PI * 1.9); ctx.fill(); ctx.stroke() }
                            ctx.fillStyle = ext.dColor; ext.rRect(ctx, hx - 24, hy - 26, 78, 48, 18); ctx.fill(); ctx.stroke()
                            ctx.fillStyle = "#FFF"; for (let t = 0; t < 4; t++) { ctx.beginPath(); ctx.moveTo(hx+6+t*11, hy+18); ctx.lineTo(hx+11+t*11, hy+30); ctx.lineTo(hx+16+t*11, hy+18); ctx.closePath(); ctx.fill() }
                            ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.arc(hx + 12, hy - 8, 9, 0, Math.PI * 2); ctx.fill()
                            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(hx + 14, hy - 8, 4, 0, Math.PI * 2); ctx.fill()
                            if (ext.dGear === "shades") { ctx.fillStyle = "#0F172A"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2.5; ext.rRect(ctx, hx - 2, hy - 18, 34, 16, 4); ctx.fill(); ctx.stroke(); ctx.fillStyle = "#38BDF8"; ctx.fillRect(hx + 2, hy - 14, 26, 5) }
                            else if (ext.dGear === "crown") { ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(hx-16,hy-24); ctx.lineTo(hx-16,hy-48); ctx.lineTo(hx-4,hy-34); ctx.lineTo(hx+6,hy-54); ctx.lineTo(hx+16,hy-34); ctx.lineTo(hx+26,hy-46); ctx.lineTo(hx+26,hy-24); ctx.closePath(); ctx.fill() }
                            if (ext.dFireT > 0) {
                                const fl = 175 + Math.random() * 45
                                const fg = ctx.createLinearGradient(hx + 50, hy + 10, hx + 50 + fl, hy + 10)
                                fg.addColorStop(0, "#FFF"); fg.addColorStop(0.3, "#FACC15"); fg.addColorStop(0.7, "#F97316"); fg.addColorStop(1, "rgba(239,68,68,0)")
                                ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(hx+48, hy+2); ctx.lineTo(hx+48+fl, hy-36); ctx.lineTo(hx+48+fl, hy+52); ctx.lineTo(hx+48, hy+22); ctx.closePath(); ctx.fill()
                            }
                            ctx.restore(); ctx.restore()
                        } else {
                            // TRACK BUILDER
                            const bg = ctx.createLinearGradient(0, 0, 0, h)
                            if (ext.tWorld === "tokyo") { bg.addColorStop(0, "#09041A"); bg.addColorStop(0.62, "#2E1065"); bg.addColorStop(1, "#090D1F") }
                            else if (ext.tWorld === "volcano") { bg.addColorStop(0, "#1C0806"); bg.addColorStop(0.62, "#7C2D12"); bg.addColorStop(1, "#180A08") }
                            else if (ext.tWorld === "space") { bg.addColorStop(0, "#020617"); bg.addColorStop(1, "#0F172A") }
                            else { bg.addColorStop(0, "#0284C7"); bg.addColorStop(0.55, "#A855F7"); bg.addColorStop(1, "#EC4899") }
                            ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h)
                            if (ext.tPoints.length > 1) {
                                ctx.strokeStyle = "rgba(148,163,184,0.28)"; ctx.lineWidth = 4
                                for (let i = 0; i < ext.tPoints.length; i += 8) { ctx.beginPath(); ctx.moveTo(ext.tPoints[i].x, ext.tPoints[i].y); ctx.lineTo(ext.tPoints[i].x, h); ctx.stroke() }
                                ctx.lineCap = "round"; ctx.lineJoin = "round"
                                ctx.strokeStyle = "#F97316"; ctx.lineWidth = 14
                                ctx.beginPath()
                                for (let i = 0; i < ext.tPoints.length; i++) { if (i === 0) ctx.moveTo(ext.tPoints[i].x, ext.tPoints[i].y); else ctx.lineTo(ext.tPoints[i].x, ext.tPoints[i].y) }
                                ctx.stroke()
                                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.stroke()
                                for (let bi of ext.tBoosts) {
                                    const bp = ext.tPoints[bi]
                                    if (bp) { ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(bp.x, bp.y, 12, 0, Math.PI * 2); ctx.fill() }
                                }
                            }
                            if (ext.tRiding && ext.tPoints.length > 2) {
                                const i0 = Math.floor(ext.tRideIdx)
                                const p0 = ext.tPoints[i0], p1 = ext.tPoints[Math.min(ext.tPoints.length - 1, i0 + 1)]
                                const ang = Math.atan2(p1.y - p0.y, p1.x - p0.x)
                                for (let s of ext.tSparks) { ctx.fillStyle = s.col; ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill() }
                                ctx.save(); ctx.translate(p0.x, p0.y); ctx.rotate(ang); ctx.translate(0, -16)
                                ctx.fillStyle = ext.tRide === "monster" ? "#EF4444" : "#2563EB"; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2
                                ext.rRect(ctx, -24, -12, 48, 20, 8); ctx.fill(); ctx.stroke()
                                ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(-14, 9, 8, 0, Math.PI * 2); ctx.arc(14, 9, 8, 0, Math.PI * 2); ctx.fill()
                                ctx.restore()
                                ctx.fillStyle = "rgba(9,14,32,0.82)"; ext.rRect(ctx, 12, 12, 236, 34, 17); ctx.fill()
                                ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 1.5; ctx.stroke()
                                ctx.fillStyle = "#FEF08A"; ctx.font = "bold 13px sans-serif"; ctx.textAlign = "left"
                                ctx.fillText("⚡ " + Math.round(ext.tRideSpd * 64) + " MPH  ·  ★ " + ext.tScore + " STUNT PTS", 24, 33)
                            }
                        }
                    }
                }

                // Touch-drag for Block City painting and Track drawing!
                MouseArea {
                    anchors.fill: parent
                    enabled: ext.workshop === "blocks" || ext.workshop === "track"
                    onPressed: mouse => {
                        if (ext.workshop === "blocks") ext.placeBlockAt(mouse.x, mouse.y)
                        else if (ext.workshop === "track") {
                            ext.tRiding = false
                            let pts = ext.tPoints.slice()
                            pts.push({ x: mouse.x, y: mouse.y })
                            ext.tPoints = pts
                        }
                    }
                    onPositionChanged: mouse => {
                        if (!pressed) return
                        if (ext.workshop === "blocks") ext.placeBlockAt(mouse.x, mouse.y)
                        else if (ext.workshop === "track") {
                            const prev = ext.tPoints.length ? ext.tPoints[ext.tPoints.length - 1] : null
                            if (!prev || Math.hypot(mouse.x - prev.x, mouse.y - prev.y) >= 10) {
                                let pts = ext.tPoints.slice()
                                pts.push({ x: mouse.x, y: mouse.y })
                                ext.tPoints = pts
                            }
                        }
                    }
                }
            }
        }
    }
}
