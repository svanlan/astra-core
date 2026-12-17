import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
import QtMultimedia
import QtCore as Core
import "../astra_core/kids_web/retro.js" as Retro
import "../astra_core/kids_web/jw_view.js" as WorldView
import "../astra_core/kids_web/jw_font.js" as WorldFont
import "../astra_core/kids_web/jw_art.js" as WorldArt
import "../astra_core/kids_web/twin_arcade.js" as Twin

Rectangle {
    id: arcade
    property string activeGame: "hub" // hub | racer | rocket | memory | simon | bubbles
    signal backRequested()
    property var core
    property var forge: core && core.juniorState ? core.juniorState.forge || ({}) : ({})
    property bool retroPage: false
    property var session: null
    property int seconds: 0
    property int peak: 0
    property string playing: ""
    Core.Settings { id: ledger; category: "ForgeArcade" }
    Core.Settings { id: original; category: "JensensWorld" }
    function gameKey(key) { return key==="bubbles" ? "bubble" : key }
    function config(key) { return (forge.games || {})[gameKey(key)] || {} }
    function cards(existing) {
        const retro = Retro.retroList().map(r => ({key:r[0],title:r[1],sub:r[2],rim:r[3],c1:r[4],c2:"#100e28",retro:true}))
        return (retroPage?retro:existing).filter(c => config(c.key).enabled!==false).map(c => {
            const item=config(c.key)
            const image=((core && core.juniorState.artworks)||[]).find(a=>a.id===item.art)
            return Object.assign({},c,{title:item.title||c.title,sub:item.description||c.sub,
                score:item.score||0,badges:(item.badges||[]).length,image:image?core.juniorFullUrl(image.image_url):""})
        })
    }
    function flush() {
        if (!session) return
        session.save(peak,1,seconds)
        seconds=0
    }
    function launch(key) {
        if(config(key).enabled===false)return
        playing=key
        peak=seconds=0
        session=Retro.forgeSession(forge,gameKey(key),k=>ledger.value(k,""),
            (k,v)=>{ledger.setValue(k,v);ledger.sync()},body=>core.reportForge(body),
            ()=>original.value("data",""))
        activeGame=key
    }
    onActiveGameChanged: if(activeGame==="hub" && session) { flush(); playing=""; session=null }
    onForgeChanged: {
        if(!session)return
        const updated=config(playing)
        if(forge.child!==session.data.child || updated.enabled===false || updated.epoch!==session.data.epoch)
            activeGame="hub"
    }
    onVisibleChanged: {
        if(!visible && session)flush()
        if(visible && core)core.refreshJuniorState()
    }
    Timer {
        interval: 1000; repeat: true
        running: arcade.visible && !!arcade.session && Qt.application.state===Qt.ApplicationActive
        onTriggered: {
            const item=retroLoader.item || worldLoader.item
            if(item && item.game && (item.game.state||item.game).mode!=="play")return
            const twin=twinLoader.item ? twinLoader.item.game.state() : {}
            const scores={racer:racerGame.score,rocket:rocketGame.score,monster:monsterGame.score,
                memory:memoryGame.matchedPairs*10,simon:(simonGame.sequence.length-1)*10,bubbles:bubbleGame.popped,
                bugatti:twin.stars,crusher:twin.score}
            arcade.peak=Math.max(arcade.peak,Number(scores[arcade.playing])||0,retroLoader.item && retroLoader.item.game ? retroLoader.item.game.state.score : 0)
            if(++arcade.seconds>=15)arcade.flush()
        }
    }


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
        ctx.beginPath(); ctx.ellipse(-s * 0.72, s * 0.28, s * 1.44, s * 0.48); ctx.fill()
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
        // Animated layered plasma/fire thruster flame pointing left
        if (flameLen > 0) {
            const fg = ctx.createLinearGradient(-s * 0.62, 0, -s * 0.62 - flameLen * 1.4, 0)
            fg.addColorStop(0, "#FFFFFF"); fg.addColorStop(0.28, "#FDE047"); fg.addColorStop(0.65, "#F97316"); fg.addColorStop(1, "rgba(239,68,68,0)")
            ctx.fillStyle = fg
            ctx.beginPath(); ctx.moveTo(-s * 0.62, -s * 0.30); ctx.lineTo(-s * 0.62 - flameLen * 1.35, 0); ctx.lineTo(-s * 0.62, s * 0.30); ctx.closePath(); ctx.fill()
            ctx.fillStyle = "#38BDF8"
            ctx.beginPath(); ctx.moveTo(-s * 0.62, -s * 0.14); ctx.lineTo(-s * 0.62 - flameLen * 0.68, 0); ctx.lineTo(-s * 0.62, s * 0.14); ctx.closePath(); ctx.fill()
        }
        // Metallic engine bell nozzle
        ctx.fillStyle = "#334155"
        ctx.beginPath(); ctx.moveTo(-s * 0.56, -s * 0.24); ctx.lineTo(-s * 0.72, -s * 0.32); ctx.lineTo(-s * 0.72, s * 0.32); ctx.lineTo(-s * 0.56, s * 0.24); ctx.closePath(); ctx.fill()
        // Swept 3D shaded red fins
        const finG = ctx.createLinearGradient(0, -s * 0.75, 0, s * 0.75)
        finG.addColorStop(0, "#FCA5A5"); finG.addColorStop(0.5, "#EF4444"); finG.addColorStop(1, "#991B1B")
        ctx.fillStyle = finG
        ctx.beginPath(); ctx.moveTo(-s * 0.24, -s * 0.32); ctx.lineTo(-s * 0.74, -s * 0.76); ctx.lineTo(-s * 0.60, -s * 0.22); ctx.closePath(); ctx.fill()
        ctx.beginPath(); ctx.moveTo(-s * 0.24, s * 0.32); ctx.lineTo(-s * 0.74, s * 0.76); ctx.lineTo(-s * 0.60, s * 0.22); ctx.closePath(); ctx.fill()
        // Cylindrical 3D-shaded metallic fuselage pointing right
        const hullG = ctx.createLinearGradient(0, -s * 0.44, 0, s * 0.44)
        hullG.addColorStop(0, "#FFFFFF"); hullG.addColorStop(0.32, "#E2E8F0"); hullG.addColorStop(0.75, "#94A3B8"); hullG.addColorStop(1, "#475569")
        ctx.fillStyle = hullG
        ctx.beginPath()
        ctx.moveTo(s * 1.02, 0)
        ctx.quadraticCurveTo(s * 0.38, -s * 0.50, -s * 0.58, -s * 0.38)
        ctx.lineTo(-s * 0.58, s * 0.38)
        ctx.quadraticCurveTo(s * 0.38, s * 0.50, s * 1.02, 0)
        ctx.closePath(); ctx.fill()
        ctx.strokeStyle = "rgba(255,255,255,0.55)"; ctx.lineWidth = 1.6; ctx.stroke()
        // Red shaded nose cone
        ctx.fillStyle = finG
        ctx.beginPath()
        ctx.moveTo(s * 1.02, 0); ctx.lineTo(s * 0.40, -s * 0.31); ctx.lineTo(s * 0.40, s * 0.31); ctx.closePath(); ctx.fill()
        // Glowing 3D cyan porthole with specular glint
        const winG = ctx.createRadialGradient(s * 0.0, -s * 0.06, 2, s * 0.05, 0, s * 0.23)
        winG.addColorStop(0, "#BAE6FD"); winG.addColorStop(0.55, "#38BDF8"); winG.addColorStop(1, "#1D4ED8")
        ctx.fillStyle = winG; ctx.strokeStyle = "#CBD5E1"; ctx.lineWidth = 3
        ctx.beginPath(); ctx.arc(s * 0.05, 0, s * 0.22, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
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
        ctx.beginPath(); ctx.ellipse(-r * 1.05, -r * 0.32, r * 2.10, r * 0.64); ctx.stroke()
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
            Button {
                text: arcade.retroPage ? "All Games" : "Retro Arcade  ▶"
                onClicked: arcade.retroPage = !arcade.retroPage
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 3
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: arcade.cards([
                    { key: "jensen", title: "Jensen's World", sub: "Nine adventures with Digger!", c1: "#276fa1", c2: "#21184d", rim: "#ffe361" },
                    { key: "bugatti", title: "Bugatti Rainbow", sub: "Drift, jump and race for stars!", c1: "#146cbe", c2: "#151652", rim: "#63efff" },
                    { key: "crusher", title: "Cardboard Crusher", sub: "Smash towers with three tools!", c1: "#bf5724", c2: "#411835", rim: "#ffcf77" },
                    { key: "monster", icon: "🛻", title: "Monster Truck Volcano!", sub: "Mega jumps, backflips & crush junk cars!", c1: "#EF4444", c2: "#7C2D12", rim: "#FEF08A" },
                    { key: "racer",   icon: "🏎️", title: "Supercar Turbo Dash", sub: "Zoom your yellow Lambo & grab stars!", c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" },
                    { key: "rocket",  icon: "🚀", title: "Rocket Star Collector", sub: "Fly through space & catch rainbow stars!", c1: "#3B82F6", c2: "#1E3A8A", rim: "#93C5FD" },
                    { key: "memory",  icon: "🃏", title: "Cosmic Memory Match", sub: "Flip cards to find matching pairs!", c1: "#8B5CF6", c2: "#4C1D95", rim: "#DDD6FE" },
                    { key: "simon",   icon: "✨", title: "ASTRA Glow Simon", sub: "Repeat the glowing light pattern!", c1: "#EC4899", c2: "#9D174D", rim: "#F9A8D4" },
                    { key: "bubbles", icon: "🎈", title: "Neon Bubble Pop", sub: "Pop glowing planets & rainbow bubbles!", c1: "#10B981", c2: "#065F46", rim: "#86EFAC" }
                ])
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
                        Canvas {
                            visible: !modelData.icon && !modelData.image
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.max(32, Math.min(108, (arcade.height - 112) / 3 - 68))
                            onPaint: {
                                if (visible && (modelData.key === "jensen" || modelData.retro)) {
                                    const ctx = getContext("2d")
                                    const z = Math.min(width / 384, height / 216)
                                    ctx.save()
                                    ctx.translate((width - 384 * z) / 2, 0)
                                    ctx.scale(z, z)
                                    if(modelData.retro) Retro.retroGame(modelData.key,WorldArt.jensenArt(),WorldFont.jensenFont,{},1).paint(ctx,0,true)
                                    else WorldView.jensenView(ctx, WorldArt.jensenArt(), WorldFont.jensenFont)()
                                    ctx.restore()
                                } else if (visible) Twin.createArcade(modelData.key).frame(getContext("2d"), width, height, 0, true)
                            }
                        }
                        Image {
                            visible: !!modelData.image
                            source: modelData.image
                            Layout.fillWidth: true; Layout.preferredHeight: Math.max(32,Math.min(90,(arcade.height-112)/3-68))
                            fillMode: Image.PreserveAspectFit
                        }
                        Text { visible: !!modelData.icon && !modelData.image; Layout.alignment: Qt.AlignHCenter; text: modelData.icon || ""; font.pixelSize: 52 }
                        Text {
                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                            maximumLineCount: 1; elide: Text.ElideRight
                            text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 21; font.bold: true
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                            maximumLineCount: 2; elide: Text.ElideRight
                            text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.90); font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }
                    Rectangle {
                        visible: modelData.score>0
                        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 7
                        width: bestLabel.width+14; height: 22; radius: 10; color: "#16172e"
                        Text { id: bestLabel; anchors.centerIn: parent; text: "★ "+modelData.score+"   ◆ "+modelData.badges; color: "#ffde64"; font.bold: true; font.pixelSize: 12 }
                    }
                    KidsTapFeedback {
                        pressedScale: 0.93
                        onTapped: {
                            arcade.launch(modelData.key)
                            if (modelData.key === "monster") monsterGame.reset()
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
                        // Twilight coastal highway grass & depth gradient
                        const grassG = ctx.createLinearGradient(0, 0, 0, h)
                        grassG.addColorStop(0, "#052E16"); grassG.addColorStop(1, "#14532D")
                        ctx.fillStyle = grassG; ctx.fillRect(0, 0, w, h)
                        const roadL = w * 0.14, roadW = w * 0.72
                        // Scrolling lush multi-puff roadside trees & glowing trackside markers
                        for (let ty = (racerGame.roadOffset * 2) - 144; ty < h + 80; ty += 144) {
                            for (let tx of [roadL * 0.48, roadL + roadW + roadL * 0.52]) {
                                ctx.fillStyle = "rgba(0,0,0,0.40)"
                                ctx.beginPath(); ctx.arc(tx + 5, ty + 7, 25, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#15803D"
                                ctx.beginPath(); ctx.arc(tx - 10, ty + 4, 16, 0, Math.PI * 2); ctx.arc(tx + 10, ty + 5, 16, 0, Math.PI * 2); ctx.arc(tx, ty - 9, 17, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#22C55E"
                                ctx.beginPath(); ctx.arc(tx - 6, ty - 2, 13, 0, Math.PI * 2); ctx.arc(tx + 6, ty - 3, 12, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#86EFAC"
                                ctx.beginPath(); ctx.arc(tx - 5, ty - 7, 6, 0, Math.PI * 2); ctx.fill()
                            }
                        }
                        // Shaded asphalt highway
                        const asphG = ctx.createLinearGradient(roadL, 0, roadL + roadW, 0)
                        asphG.addColorStop(0, "#111827"); asphG.addColorStop(0.5, "#1F2937"); asphG.addColorStop(1, "#111827")
                        ctx.fillStyle = asphG; ctx.fillRect(roadL, 0, roadW, h)
                        // Red/White F1 racing rumble-strip curbs!
                        for (let cy = racerGame.roadOffset - 72; cy < h + 72; cy += 36) {
                            const isRed = (Math.floor((cy - racerGame.roadOffset + 720) / 36) % 2) === 0
                            ctx.fillStyle = isRed ? "#EF4444" : "#F8FAFC"
                            ctx.fillRect(roadL - 10, cy, 10, 36)
                            ctx.fillRect(roadL + roadW, cy, 10, 36)
                        }
                        // Dashed glowing lane dividers
                        ctx.strokeStyle = racerGame.turboTicks > 0 ? "rgba(56, 189, 248, 0.85)" : "rgba(255,255,255,0.55)"; ctx.lineWidth = 5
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
                                ctx.fillStyle = "rgba(250, 204, 21, 0.28)"
                                ctx.beginPath(); ctx.arc(ix, it.y, 32, 0, Math.PI * 2); ctx.fill()
                                arcade.drawStar(ctx, ix, it.y, 24, "#FACC15", "#FEF9C3")
                            } else if (it.kind === "turbo") {
                                arcade.drawTurboPad(ctx, ix, it.y, 32)
                            } else {
                                arcade.drawCone(ctx, ix, it.y, 36)
                            }
                        }
                        // Floating ASCII score popups
                        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.font = "bold 22px sans-serif"
                        for (let p of racerGame.popups) {
                            ctx.save(); ctx.globalAlpha = Math.min(1, p.life / 16)
                            ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y); ctx.restore()
                        }
                        // Detailed 3D-Shaded Top-Down Metallic Yellow Lamborghini!
                        const cx = roadL + racerGame.carX * roadW
                        const cy = h - 92 + (racerGame.bounceTicks > 0 ? Math.sin(racerGame.bounceTicks * 1.1) * 10 : 0)
                        ctx.save()
                        ctx.translate(cx, cy)
                        // Ground shadow + cyan turbo underglow
                        ctx.fillStyle = racerGame.turboTicks > 0 ? "rgba(56, 189, 248, 0.45)" : "rgba(0, 0, 0, 0.55)"
                        ctx.beginPath(); ctx.ellipse(-38, -54, 76, 114); ctx.fill()
                        // Twin Exhaust Flames when Turbo!
                        if (racerGame.turboTicks > 0) {
                            for (let ex of [-11, 11]) {
                                const fg = ctx.createLinearGradient(ex, 44, ex, 108)
                                fg.addColorStop(0, "#FFFFFF"); fg.addColorStop(0.35, "#38BDF8"); fg.addColorStop(1, "rgba(236,72,153,0)")
                                ctx.fillStyle = fg
                                ctx.beginPath(); ctx.moveTo(ex - 7, 44); ctx.lineTo(ex, 108); ctx.lineTo(ex + 7, 44); ctx.fill()
                            }
                        }
                        // Glowing Twin Headlight Cones
                        const hlg = ctx.createLinearGradient(0, -48, 0, -165)
                        hlg.addColorStop(0, "rgba(254, 249, 195, 0.42)"); hlg.addColorStop(1, "rgba(254, 249, 195, 0)")
                        ctx.fillStyle = hlg
                        ctx.beginPath(); ctx.moveTo(-22, -46); ctx.lineTo(-48, -165); ctx.lineTo(-4, -165); ctx.fill()
                        ctx.beginPath(); ctx.moveTo(22, -46); ctx.lineTo(4, -165); ctx.lineTo(48, -165); ctx.fill()
                        // Wide Tires poking slightly at arches
                        ctx.fillStyle = "#090D16"
                        ctx.fillRect(-33, -34, 8, 22); ctx.fillRect(25, -34, 8, 22)
                        ctx.fillRect(-34, 16, 9, 24); ctx.fillRect(25, 16, 9, 24)
                        // Sculpted Metallic Lambo Body
                        const carG = ctx.createLinearGradient(-30, 0, 30, 0)
                        carG.addColorStop(0, "#CA8A04"); carG.addColorStop(0.35, "#FEF08A"); carG.addColorStop(0.6, "#FACC15"); carG.addColorStop(1, "#A16207")
                        ctx.fillStyle = carG
                        ctx.beginPath()
                        ctx.moveTo(0, -56)
                        ctx.quadraticCurveTo(28, -46, 30, -16)
                        ctx.lineTo(32, 34); ctx.quadraticCurveTo(30, 48, 18, 50)
                        ctx.lineTo(-18, 50); ctx.quadraticCurveTo(-30, 48, -32, 34)
                        ctx.lineTo(-30, -16); ctx.quadraticCurveTo(-28, -46, 0, -56)
                        ctx.closePath(); ctx.fill()
                        ctx.strokeStyle = "#FEF9C3"; ctx.lineWidth = 1.8; ctx.stroke()
                        // Hood Twin Racing Stripes
                        ctx.fillStyle = "#111827"; ctx.fillRect(-5, -52, 3, 28); ctx.fillRect(2, -52, 3, 28)
                        // Glossy Tinted Windshield + Roof + Rear Engine Louvers
                        ctx.fillStyle = "#0F172A"
                        ctx.beginPath(); ctx.moveTo(-18, -22); ctx.lineTo(18, -22); ctx.lineTo(14, 4); ctx.lineTo(-14, 4); ctx.closePath(); ctx.fill()
                        ctx.fillStyle = "rgba(186, 230, 253, 0.35)"
                        ctx.beginPath(); ctx.moveTo(-13, -19); ctx.lineTo(-2, -19); ctx.lineTo(-8, 1); ctx.lineTo(-14, 1); ctx.closePath(); ctx.fill()
                        // Engine bay louvers
                        ctx.fillStyle = "#1E293B"; ctx.fillRect(-15, 12, 30, 24)
                        ctx.fillStyle = "#0F172A"; ctx.fillRect(-13, 15, 26, 4); ctx.fillRect(-13, 22, 26, 4); ctx.fillRect(-13, 29, 26, 4)
                        // Glowing Red Taillights + Carbon GT Wing
                        ctx.fillStyle = "#EF4444"; ctx.fillRect(-26, 45, 14, 4); ctx.fillRect(12, 45, 14, 4)
                        ctx.fillStyle = "#090D16"; ctx.fillRect(-30, 39, 60, 6)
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
                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg")
                    fillMode: Image.PreserveAspectCrop
                }
                Canvas {
                    id: rocketCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        ctx.clearRect(0, 0, w, h)
                        // Fast parallax warp stars over the nebula
                        ctx.fillStyle = "rgba(255,255,255,0.82)"
                        for (let s = 0; s < 30; s++) {
                            const sx = (((s * 137) - rocketGame.tick * (1.8 + (s % 3) * 1.1)) % w + w) % w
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
                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg")
                    fillMode: Image.PreserveAspectCrop
                    opacity: 0.85
                }
                Canvas {
                    id: bubbleCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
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

    Loader {
        anchors.fill: parent
        focus: active
        id: worldLoader
        active: arcade.activeGame === "jensen"
        sourceComponent: JensenWorld { session: arcade.session; onLeave: arcade.activeGame = "hub" }
    }

    Loader {
        anchors.fill: parent
        id: retroLoader
        focus: active
        active: arcade.activeGame!=="hub" && arcade.retroPage && !!arcade.session
        sourceComponent: RetroArcade {
            cabinet: arcade.playing
            session: arcade.session
            onLeave: arcade.activeGame="hub"
        }
    }

    Loader {
        id: twinLoader
        anchors.fill: parent
        active: arcade.activeGame === "bugatti" || arcade.activeGame === "crusher"
        sourceComponent: Canvas {
            id: surface
            property var game: Twin.createArcade(arcade.activeGame, playCue, leave)
            function leave() { arcade.activeGame = "hub" }
            function playCue(name) {
                for (let i = 0; i < cues.count; ++i) {
                    const cue = cues.objectAt(i)
                    if (cue && cue.cueName === name) cue.play()
                }
            }
            Instantiator {
                id: cues
                model: ["star", "jump", "boost", "thump", "rip", "pop", "win"]
                delegate: SoundEffect {
                    required property string modelData
                    property string cueName: modelData
                    source: "../astra_core/kids_web/arc_" + cueName + ".wav"
                }
            }
            FrameAnimation { running: surface.visible; onTriggered: surface.requestPaint() }
            onPaint: game.frame(getContext("2d"), width, height, Date.now(), false)
            MouseArea {
                anchors.fill: parent
                preventStealing: true
                onPressed: mouse => surface.game.down(mouse.x * 1000 / width, mouse.y * 560 / height)
                onPositionChanged: mouse => surface.game.move(mouse.x * 1000 / width, mouse.y * 560 / height)
                onReleased: surface.game.up()
                onCanceled: surface.game.up()
            }
        }
    }

    // ==================== 7. MONSTER TRUCK VOLCANO STUNT ARENA! ====================
    KidsMonsterStuntGame {
        id: monsterGame
        anchors.fill: parent
        anchors.margins: 14
        visible: arcade.activeGame === "monster"
        onBackRequested: arcade.activeGame = "hub"
    }
}
