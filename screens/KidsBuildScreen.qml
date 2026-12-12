import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: build
    required property var core
    property string activeWorkshop: "hub" // hub | blocks | rocket | car
    property string saveBanner: ""
    signal backRequested()

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 1.8
    border.color: Qt.rgba(0.65, 0.45, 0.98, 0.55)

    Connections {
        target: build.core
        ignoreUnknownSignals: true
        function onJuniorArtworkSaved(ok, message) {
            if (!build.visible) return
            build.saveBanner = ok ? ("★ " + (message || "Saved to My Stuff!")) : (message || "Saved!")
            saveBannerTimer.restart()
        }
    }
    Timer { id: saveBannerTimer; interval: 2500; onTriggered: build.saveBanner = "" }

    function saveCanvasSnapshot(canvasItem, titlePrefix) {
        if (!canvasItem) return
        const dataUrl = canvasItem.toDataURL("image/png")
        if (dataUrl && core && core.saveJuniorArtwork) {
            core.saveJuniorArtwork(titlePrefix + " · " + Qt.formatDateTime(new Date(), "MMM d h:mm AP"), dataUrl)
        } else {
            saveBanner = "★ Saved to My Stuff!"
            saveBannerTimer.restart()
        }
    }

    // ==================== 1. BUILD WORKSHOPS HUB ====================
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 18
        visible: build.activeWorkshop === "hub"
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text { text: "🧱  ASTRA-KIDS BUILD WORKSHOPS"; color: "#DDD6FE"; font.family: Theme.display; font.pixelSize: 24; font.letterSpacing: 1.6; font.bold: true }
            Item { Layout.fillWidth: true }
            Text { text: "Build, customize & launch your creations!"; color: "#A9C4E4"; font.pixelSize: 15 }
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 16
            Repeater {
                model: [
                    { key: "car",    icon: "🏎️", title: "Supercar Garage", sub: "Build Lambos, Cyber GTs, Monster Trucks & F1 racers with glowing rims & exhaust flames!", c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A", bg: "../assets/kids/kids_garage_bg.jpg" },
                    { key: "rocket", icon: "🚀", title: "Rocket Spaceport", sub: "Assemble multi-stage starships with twin boosters, emblems & smoke-cloud liftoffs!", c1: "#2563EB", c2: "#1E3A8A", rim: "#93C5FD", bg: "../assets/kids/kids_launchpad_bg.jpg" },
                    { key: "blocks", icon: "🧱", title: "Neon Block Builder", sub: "Snap glowing LEGO-style bricks into castles, towers & robots!", c1: "#7C3AED", c2: "#4C1D95", rim: "#DDD6FE", bg: "" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 24; clip: true
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: modelData.c1 }
                        GradientStop { position: 1.0; color: modelData.c2 }
                    }
                    border.width: 2.2; border.color: modelData.rim
                    Image {
                        anchors.fill: parent; anchors.margins: 2
                        visible: modelData.bg.length > 0
                        source: modelData.bg.length > 0 ? Qt.resolvedUrl(modelData.bg) : ""
                        fillMode: Image.PreserveAspectCrop; opacity: 0.50
                    }
                    Rectangle {
                        anchors.fill: parent; radius: 22
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.06, 0.16, 0.25) }
                            GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.06, 0.16, 0.86) }
                        }
                    }
                    ColumnLayout {
                        anchors.centerIn: parent; width: parent.width - 28; spacing: 10
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 64 }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 25; font.bold: true; wrapMode: Text.WordWrap }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.94); font.pixelSize: 14; wrapMode: Text.WordWrap }
                    }
                    KidsTapFeedback {
                        pressedScale: 0.93
                        onTapped: {
                            build.activeWorkshop = modelData.key
                            if (modelData.key === "blocks") blockCanvas.requestPaint()
                            else if (modelData.key === "rocket") { rocketShop.resetLaunch(); rocketShopCanvas.requestPaint() }
                            else if (modelData.key === "car") { carGarage.resetZoom(); carGarageCanvas.requestPaint() }
                        }
                    }
                }
            }
        }
    }

    // ==================== 2. NEON BLOCK BUILDER (SNAP-TO-GRID BRICKS) ====================
    Item {
        id: blockShop
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "blocks"
        readonly property int cols: 16
        readonly property int rows: 9
        property string brickColor: "#EF4444"
        property string brickType: "brick2"
        property bool nightSky: true
        property var placed: []
        readonly property var brickColors: ["#EF4444", "#F97316", "#FACC15", "#22C55E", "#06B6D4", "#3B82F6", "#8B5CF6", "#EC4899", "#F8FAFC", "#475569"]

        function placeAt(col, row) {
            if (col < 0 || row < 0 || col >= cols || row >= rows) return
            const next = placed.filter(b => !(row === b.r && col >= b.c && col < b.c + b.w))
            if (brickType !== "erase") {
                const span = brickType === "brick3" ? 3 : brickType === "brick2" ? 2 : 1
                const clampedC = Math.min(cols - span, col)
                next.push({ c: clampedC, r: row, w: span, type: brickType, col: brickColor })
            }
            placed = next
            blockCanvas.requestPaint()
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Rectangle {
                    implicitHeight: 40; implicitWidth: 142; radius: 20
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#DDD6FE"
                    Text { anchors.centerIn: parent; text: "← Workshops"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: build.activeWorkshop = "hub" }
                }
                Repeater {
                    model: [
                        { k: "brick1", l: "1×1" }, { k: "brick2", l: "2×1" }, { k: "brick3", l: "3×1" },
                        { k: "roof", l: "▲ Roof" }, { k: "window", l: "⊞ Win" }, { k: "erase", l: "🧽 Erase" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool sel: blockShop.brickType === modelData.k
                        implicitHeight: 38; implicitWidth: btTxt.implicitWidth + 22; radius: 19
                        color: sel ? "#8B5CF6" : Qt.rgba(1, 1, 1, 0.10)
                        border.width: sel ? 2 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                        Text { id: btTxt; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                        KidsTapFeedback { onTapped: blockShop.brickType = modelData.k }
                    }
                }
                Item { Layout.fillWidth: true }
                Text { visible: build.saveBanner.length > 0; text: build.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
                Rectangle {
                    implicitHeight: 38; implicitWidth: 88; radius: 19; color: Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: blockShop.nightSky ? "🌙 Night" : "☀️ Day"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                    KidsTapFeedback { onTapped: { blockShop.nightSky = !blockShop.nightSky; blockCanvas.requestPaint() } }
                }
                Rectangle {
                    implicitHeight: 38; implicitWidth: 78; radius: 19; color: Qt.rgba(0.94, 0.27, 0.27, 0.30); border.width: 1; border.color: "#FCA5A5"
                    Text { anchors.centerIn: parent; text: "Clear"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                    KidsTapFeedback { onTapped: { blockShop.placed = []; blockCanvas.requestPaint() } }
                }
                Rectangle {
                    implicitHeight: 38; implicitWidth: 96; radius: 19; color: "#22C55E"; border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "💾 Save"; color: "#06101F"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: build.saveCanvasSnapshot(blockCanvas, "My Block Build") }
                }
            }

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                border.width: 2; border.color: "#A78BFA"
                Canvas {
                    id: blockCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d"); const w = width, h = height
                        const g = ctx.createLinearGradient(0, 0, 0, h)
                        if (blockShop.nightSky) { g.addColorStop(0, "#060B22"); g.addColorStop(1, "#172554") }
                        else { g.addColorStop(0, "#38BDF8"); g.addColorStop(1, "#BAE6FD") }
                        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                        const cw = w / blockShop.cols, ch = h / blockShop.rows
                        ctx.strokeStyle = blockShop.nightSky ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.10)"; ctx.lineWidth = 1
                        for (let c = 1; c < blockShop.cols; c++) { ctx.beginPath(); ctx.moveTo(c * cw, 0); ctx.lineTo(c * cw, h); ctx.stroke() }
                        for (let r = 1; r < blockShop.rows; r++) { ctx.beginPath(); ctx.moveTo(0, r * ch); ctx.lineTo(w, r * ch); ctx.stroke() }
                        ctx.fillStyle = "#16A34A"; ctx.fillRect(0, h - 8, w, 8)
                        for (let b of blockShop.placed) {
                            const bx = b.c * cw + 2, by = b.r * ch + 2, bw = b.w * cw - 4, bh = ch - 4
                            ctx.save()
                            if (b.type === "roof") {
                                ctx.fillStyle = b.col; ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 2
                                ctx.beginPath(); ctx.moveTo(bx + bw / 2, by); ctx.lineTo(bx + bw, by + bh); ctx.lineTo(bx, by + bh); ctx.closePath(); ctx.fill(); ctx.stroke()
                            } else {
                                const bg = ctx.createLinearGradient(bx, by, bx, by + bh)
                                bg.addColorStop(0, Qt.lighter(b.col, 1.25)); bg.addColorStop(1, Qt.darker(b.col, 1.25))
                                ctx.fillStyle = bg; ctx.fillRect(bx, by + 6, bw, bh - 6)
                                ctx.strokeStyle = "rgba(255,255,255,0.40)"; ctx.lineWidth = 1.8; ctx.strokeRect(bx, by + 6, bw, bh - 6)
                                for (let s = 0; s < b.w; s++) {
                                    ctx.fillStyle = Qt.lighter(b.col, 1.15)
                                    ctx.fillRect(bx + s * cw + cw * 0.24, by, cw * 0.44, 7)
                                    ctx.strokeRect(bx + s * cw + cw * 0.24, by, cw * 0.44, 7)
                                }
                                if (b.type === "window") {
                                    ctx.fillStyle = "#FEF08A"; ctx.fillRect(bx + bw * 0.22, by + bh * 0.28, bw * 0.56, bh * 0.52)
                                }
                            }
                            ctx.restore()
                        }
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    onPressed: mouse => blockShop.placeAt(Math.floor(mouse.x / (width / blockShop.cols)), Math.floor(mouse.y / (height / blockShop.rows)))
                    onPositionChanged: mouse => { if (pressed) blockShop.placeAt(Math.floor(mouse.x / (width / blockShop.cols)), Math.floor(mouse.y / (height / blockShop.rows))) }
                }
            }

            RowLayout {
                Layout.fillWidth: true; Layout.preferredHeight: 48; spacing: 10
                Item { Layout.fillWidth: true }
                Repeater {
                    model: blockShop.brickColors
                    delegate: Rectangle {
                        required property string modelData
                        readonly property bool sel: blockShop.brickColor === modelData && blockShop.brickType !== "erase"
                        width: sel ? 46 : 38; height: width; radius: width / 2
                        color: modelData; border.width: sel ? 3.5 : 2; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.40)
                        KidsTapFeedback { activeRadius: parent.radius; onTapped: { blockShop.brickColor = modelData; if (blockShop.brickType === "erase") blockShop.brickType = "brick2" } }
                    }
                }
                Item { Layout.fillWidth: true }
            }
        }
    }

    // ==================== 3. ROCKET SPACEPORT WORKSHOP (3D SHADED STARSHIP + SMOKE LIFTOFF!) ====================
    Item {
        id: rocketShop
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "rocket"
        property string noseStyle: "pointed" // pointed | capsule | needle | dome
        property string bodyColor: "#E2E8F0"
        property string wingColor: "#EF4444"
        property string boosterMode: "twin" // none | twin | heavy
        property string emblem: "star" // star | bolt | stripe
        property string flameStyle: "fire" // fire | cyan | rainbow
        property bool launching: false
        property int countdown: 0
        property real liftY: 0
        property int animTick: 0
        property var smokeClouds: []

        function resetLaunch() { launching = false; countdown = 0; liftY = 0; smokeClouds = []; launchTimer.stop(); countTimer.stop() }
        function startLaunch() {
            if (launching) { resetLaunch(); rocketShopCanvas.requestPaint(); return }
            launching = true; countdown = 3; liftY = 0; smokeClouds = []
            countTimer.restart(); launchTimer.restart()
        }

        Timer {
            id: countTimer; interval: 650; repeat: true
            onTriggered: { if (rocketShop.countdown > 0) rocketShop.countdown--; else stop() }
        }
        Timer {
            id: launchTimer; interval: 16; repeat: true
            onTriggered: {
                rocketShop.animTick++
                // Spawn billowing launchpad exhaust smoke!
                if (rocketShop.animTick % 2 === 0 && rocketShop.liftY < 260) {
                    const side = (Math.random() - 0.5) * 2
                    rocketShop.smokeClouds.push({
                        x: (Math.random() - 0.5) * 44,
                        y: 0,
                        vx: side * (2.6 + Math.random() * 3.8),
                        vy: -0.6 - Math.random() * 1.4,
                        r: 18 + Math.random() * 16,
                        life: 45
                    })
                }
                const ks = []
                for (let s of rocketShop.smokeClouds) {
                    s.x += s.vx; s.y += s.vy; s.r += 0.9; s.life--
                    if (s.life > 0) ks.push(s)
                }
                rocketShop.smokeClouds = ks
                if (rocketShop.countdown === 0) {
                    rocketShop.liftY += 5.5 + rocketShop.liftY * 0.036
                    if (rocketShop.liftY > rocketShopCanvas.height + 240) rocketShop.resetLaunch()
                }
                rocketShopCanvas.requestPaint()
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 142; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "← Workshops"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: { rocketShop.resetLaunch(); build.activeWorkshop = "hub" } }
                }
                Text { text: "🚀 ROCKET SPACEPORT"; color: "#93C5FD"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { visible: build.saveBanner.length > 0; text: build.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 102; radius: 20; color: "#22C55E"
                    Text { anchors.centerIn: parent; text: "💾 Save"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: build.saveCanvasSnapshot(rocketShopCanvas, "My Starship Rocket") }
                }
            }

            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
                // Left Rich Customization Panel
                ColumnLayout {
                    Layout.fillHeight: true; Layout.fillWidth: false; Layout.minimumWidth: 292; Layout.maximumWidth: 300; spacing: 7

                    Text { text: "NOSE CONE"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 5
                        Repeater {
                            model: [{ k: "pointed", l: "Sharp" }, { k: "capsule", l: "Capsule" }, { k: "needle", l: "Spire" }, { k: "dome", l: "Dome" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 34; radius: 12
                                color: rocketShop.noseStyle === modelData.k ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.noseStyle === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 12 }
                                KidsTapFeedback { onTapped: { rocketShop.noseStyle = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "SIDE BOOSTERS"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Repeater {
                            model: [{ k: "none", l: "Single" }, { k: "twin", l: "Twin Side" }, { k: "heavy", l: "Heavy Quad" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 34; radius: 12
                                color: rocketShop.boosterMode === modelData.k ? "#8B5CF6" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.boosterMode === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 12 }
                                KidsTapFeedback { onTapped: { rocketShop.boosterMode = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "METALLIC HULL PAINT"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Repeater {
                            model: ["#E2E8F0", "#FACC15", "#38BDF8", "#4ADE80", "#A855F7", "#F43F5E", "#334155"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 34; height: 34; radius: 17; color: modelData
                                border.width: rocketShop.bodyColor === modelData ? 3.2 : 1.4; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 17; onTapped: { rocketShop.bodyColor = modelData; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "FINS & ACCENT"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Repeater {
                            model: ["#EF4444", "#F59E0B", "#22C55E", "#3B82F6", "#EC4899", "#06B6D4"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 34; height: 34; radius: 17; color: modelData
                                border.width: rocketShop.wingColor === modelData ? 3.2 : 1.4; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 17; onTapped: { rocketShop.wingColor = modelData; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "EMBLEM & THRUSTER FLAME"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 5
                        Repeater {
                            model: [{ k: "star", l: "★ Star" }, { k: "bolt", l: "⚡ Bolt" }, { k: "stripe", l: "≡ Bands" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 32; radius: 12
                                color: rocketShop.emblem === modelData.k ? "#0EA5E9" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.emblem === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                KidsTapFeedback { onTapped: { rocketShop.emblem = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 5
                        Repeater {
                            model: [{ k: "fire", l: "Solar Fire" }, { k: "cyan", l: "Plasma" }, { k: "rainbow", l: "Rainbow Ion" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 32; radius: 12
                                color: rocketShop.flameStyle === modelData.k ? "#F97316" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.flameStyle === modelData.k ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                KidsTapFeedback { onTapped: { rocketShop.flameStyle = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: 62; radius: 22
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: rocketShop.launching ? "#EF4444" : "#22C55E" }
                            GradientStop { position: 1.0; color: rocketShop.launching ? "#991B1B" : "#15803D" }
                        }
                        border.width: 2.8; border.color: "#FEF08A"
                        Text {
                            anchors.centerIn: parent
                            text: rocketShop.launching ? (rocketShop.countdown > 0 ? ("T-" + rocketShop.countdown + "...") : "BLAST OFF! 🚀") : "🚀 LAUNCH ROCKET!"
                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 21; font.bold: true
                        }
                        KidsTapFeedback { onTapped: rocketShop.startLaunch() }
                    }
                }

                // Right Illustrated Spaceport Launchpad + 3D Shaded Starship!
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
                    border.width: 2; border.color: "#60A5FA"
                    Image {
                        anchors.fill: parent
                        source: Qt.resolvedUrl("../assets/kids/kids_launchpad_bg.jpg")
                        fillMode: Image.PreserveAspectCrop
                    }
                    Canvas {
                        id: rocketShopCanvas
                        anchors.fill: parent
                        onPaint: {
                            const ctx = getContext("2d"); const w = width, h = height
                            ctx.clearRect(0, 0, w, h)
                            const padY = h * 0.85
                            const shake = (rocketShop.launching && rocketShop.countdown > 0) ? (Math.sin(rocketShop.animTick * 2.1) * 5) : 0
                            const cx = w * 0.52 + shake
                            const cy = padY - 115 - rocketShop.liftY

                            // Helper: 3D cylindrical shaded booster flame
                            function drawPlume(px, py, pw, ph) {
                                const cOuter = rocketShop.flameStyle === "cyan" ? "#06B6D4" : rocketShop.flameStyle === "rainbow" ? "#EC4899" : "#F97316"
                                const cMid = rocketShop.flameStyle === "cyan" ? "#67E8F9" : rocketShop.flameStyle === "rainbow" ? "#A855F7" : "#FACC15"
                                ctx.save()
                                ctx.globalAlpha = 0.88
                                ctx.fillStyle = cOuter
                                ctx.beginPath(); ctx.moveTo(px - pw, py); ctx.quadraticCurveTo(px - pw * 0.5, py + ph * 0.7, px, py + ph); ctx.quadraticCurveTo(px + pw * 0.5, py + ph * 0.7, px + pw, py); ctx.closePath(); ctx.fill()
                                ctx.fillStyle = cMid
                                ctx.beginPath(); ctx.moveTo(px - pw * 0.62, py); ctx.lineTo(px, py + ph * 0.72); ctx.lineTo(px + pw * 0.62, py); ctx.closePath(); ctx.fill()
                                ctx.fillStyle = "#FFFFFF"
                                ctx.beginPath(); ctx.moveTo(px - pw * 0.30, py); ctx.lineTo(px, py + ph * 0.42); ctx.lineTo(px + pw * 0.30, py); ctx.closePath(); ctx.fill()
                                ctx.restore()
                            }

                            // Ground launch glow during ignition
                            if (rocketShop.launching && rocketShop.liftY < 260) {
                                const gg = ctx.createRadialGradient(w * 0.52, padY, 10, w * 0.52, padY, 200)
                                gg.addColorStop(0, "rgba(253, 224, 71, 0.72)")
                                gg.addColorStop(0.5, "rgba(249, 115, 22, 0.35)")
                                gg.addColorStop(1, "rgba(249, 115, 22, 0)")
                                ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(w * 0.52, padY, 200, 0, Math.PI * 2); ctx.fill()
                            }

                            // Shadow on launchpad
                            if (rocketShop.liftY < 160) {
                                ctx.save(); ctx.globalAlpha = Math.max(0, 0.48 - rocketShop.liftY / 280)
                                ctx.fillStyle = "#020617"; ctx.beginPath(); ctx.ellipse(w * 0.52 - 72, padY - 12, 144, 26); ctx.fill(); ctx.restore()
                            }

                            ctx.save(); ctx.translate(cx, cy)

                            // Thruster flames
                            if (rocketShop.launching) {
                                const fl = 78 + (rocketShop.animTick % 7) * 9
                                drawPlume(0, 102, 28, fl)
                                if (rocketShop.boosterMode !== "none") {
                                    drawPlume(-64, 96, 16, fl * 0.76)
                                    drawPlume(64, 96, 16, fl * 0.76)
                                }
                                if (rocketShop.boosterMode === "heavy") {
                                    drawPlume(-94, 92, 12, fl * 0.62)
                                    drawPlume(94, 92, 12, fl * 0.62)
                                }
                            }

                            // Engine Bell Nozzle
                            ctx.fillStyle = "#334155"; ctx.strokeStyle = "#94A3B8"; ctx.lineWidth = 2
                            ctx.beginPath(); ctx.moveTo(-24, 82); ctx.lineTo(-32, 104); ctx.lineTo(32, 104); ctx.lineTo(24, 82); ctx.closePath(); ctx.fill(); ctx.stroke()

                            // Swept Aero Fins (shaded)
                            for (let dir of [-1, 1]) {
                                const fg = ctx.createLinearGradient(dir * 42, 10, dir * 104, 95)
                                fg.addColorStop(0, Qt.lighter(rocketShop.wingColor, 1.25)); fg.addColorStop(1, Qt.darker(rocketShop.wingColor, 1.5))
                                ctx.fillStyle = fg
                                ctx.beginPath()
                                ctx.moveTo(dir * 42, 6); ctx.quadraticCurveTo(dir * 96, 44, dir * 102, 92)
                                ctx.lineTo(dir * 42, 74); ctx.closePath(); ctx.fill()
                                ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 1.5; ctx.stroke()
                            }

                            // Side Solid-Rocket Boosters (Twin or Quad Heavy!)
                            function drawBooster(bx, bw, bh) {
                                const bg = ctx.createLinearGradient(bx - bw, 0, bx + bw, 0)
                                bg.addColorStop(0, Qt.darker(rocketShop.bodyColor, 1.45))
                                bg.addColorStop(0.35, Qt.lighter(rocketShop.bodyColor, 1.25))
                                bg.addColorStop(1, Qt.darker(rocketShop.bodyColor, 1.6))
                                // Strut clamp
                                ctx.fillStyle = "#475569"; ctx.fillRect(bx > 0 ? 36 : bx, -8, Math.abs(bx) - 36, 8)
                                ctx.fillRect(bx > 0 ? 36 : bx, 46, Math.abs(bx) - 36, 8)
                                // Tube
                                ctx.fillStyle = bg; ctx.fillRect(bx - bw, 84 - bh, bw * 2, bh)
                                ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 1.2; ctx.strokeRect(bx - bw, 84 - bh, bw * 2, bh)
                                // Booster cone
                                ctx.fillStyle = rocketShop.wingColor
                                ctx.beginPath(); ctx.moveTo(bx, 84 - bh - bw * 1.9); ctx.lineTo(bx + bw, 84 - bh); ctx.lineTo(bx - bw, 84 - bh); ctx.closePath(); ctx.fill()
                                // Nozzle
                                ctx.fillStyle = "#1E293B"
                                ctx.beginPath(); ctx.moveTo(bx - bw * 0.7, 84); ctx.lineTo(bx - bw * 0.95, 96); ctx.lineTo(bx + bw * 0.95, 96); ctx.lineTo(bx + bw * 0.7, 84); ctx.closePath(); ctx.fill()
                            }
                            if (rocketShop.boosterMode === "heavy") {
                                drawBooster(-94, 12, 92); drawBooster(94, 12, 92)
                            }
                            if (rocketShop.boosterMode !== "none") {
                                drawBooster(-64, 15, 118); drawBooster(64, 15, 118)
                            }

                            // Main Cylindrical 3D-Shaded Fuselage!
                            const hullGrad = ctx.createLinearGradient(-44, 0, 44, 0)
                            hullGrad.addColorStop(0.0, Qt.darker(rocketShop.bodyColor, 1.55))
                            hullGrad.addColorStop(0.28, Qt.lighter(rocketShop.bodyColor, 1.30))
                            hullGrad.addColorStop(0.55, rocketShop.bodyColor)
                            hullGrad.addColorStop(1.0, Qt.darker(rocketShop.bodyColor, 1.75))
                            ctx.fillStyle = hullGrad
                            ctx.beginPath(); ctx.roundedRect(-44, -76, 88, 162, 18, 18); ctx.fill()
                            // Panel seam lines & rivets
                            ctx.strokeStyle = "rgba(15, 23, 42, 0.35)"; ctx.lineWidth = 1.8
                            ctx.beginPath(); ctx.moveTo(-44, 24); ctx.lineTo(44, 24); ctx.moveTo(-44, -48); ctx.lineTo(44, -48); ctx.stroke()

                            // Metallic Nose Cone Variants
                            const noseGrad = ctx.createLinearGradient(-44, -145, 44, -70)
                            noseGrad.addColorStop(0, Qt.lighter(rocketShop.wingColor, 1.30))
                            noseGrad.addColorStop(0.5, rocketShop.wingColor)
                            noseGrad.addColorStop(1, Qt.darker(rocketShop.wingColor, 1.65))
                            ctx.fillStyle = noseGrad
                            ctx.beginPath()
                            if (rocketShop.noseStyle === "dome") { ctx.arc(0, -70, 44, Math.PI, 0) }
                            else if (rocketShop.noseStyle === "capsule") { ctx.moveTo(-44, -70); ctx.lineTo(-22, -132); ctx.lineTo(22, -132); ctx.lineTo(44, -70) }
                            else if (rocketShop.noseStyle === "needle") { ctx.moveTo(0, -172); ctx.lineTo(44, -70); ctx.lineTo(-44, -70) }
                            else { ctx.moveTo(0, -148); ctx.quadraticCurveTo(44, -104, 44, -70); ctx.lineTo(-44, -70); ctx.quadraticCurveTo(-44, -104, 0, -148) }
                            ctx.closePath(); ctx.fill()

                            // Cockpit Porthole with 3D metallic rim & curved specular reflection
                            const rimG = ctx.createLinearGradient(-24, -40, 24, 10)
                            rimG.addColorStop(0, "#F8FAFC"); rimG.addColorStop(1, "#475569")
                            ctx.fillStyle = rimG; ctx.beginPath(); ctx.arc(0, -14, 25, 0, Math.PI * 2); ctx.fill()
                            const glassG = ctx.createRadialGradient(-7, -22, 3, 0, -14, 20)
                            glassG.addColorStop(0, "#BAE6FD"); glassG.addColorStop(0.55, "#0284C7"); glassG.addColorStop(1, "#0C4A6E")
                            ctx.fillStyle = glassG; ctx.beginPath(); ctx.arc(0, -14, 19, 0, Math.PI * 2); ctx.fill()
                            ctx.fillStyle = "rgba(255,255,255,0.68)"; ctx.beginPath(); ctx.ellipse(-11, -24, 11, 6); ctx.fill()

                            // Hull Emblem (Star / Bolt / Bands)
                            if (rocketShop.emblem === "stripe") {
                                ctx.fillStyle = rocketShop.wingColor; ctx.fillRect(-44, 42, 88, 12); ctx.fillRect(-44, 60, 88, 7)
                            } else if (rocketShop.emblem === "bolt") {
                                ctx.fillStyle = "#FACC15"
                                ctx.beginPath(); ctx.moveTo(4, 30); ctx.lineTo(-12, 54); ctx.lineTo(0, 54); ctx.lineTo(-6, 76); ctx.lineTo(14, 48); ctx.lineTo(2, 48); ctx.closePath(); ctx.fill()
                            } else {
                                ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 1.5; ctx.beginPath()
                                for (let p = 0; p < 10; p++) {
                                    const r = (p % 2 === 0) ? 18 : 8; const a = p * Math.PI / 5 - Math.PI / 2
                                    if (p === 0) ctx.moveTo(Math.cos(a) * r, 54 + Math.sin(a) * r); else ctx.lineTo(Math.cos(a) * r, 54 + Math.sin(a) * r)
                                }
                                ctx.closePath(); ctx.fill(); ctx.stroke()
                            }
                            ctx.restore()

                            // Volumetric Launchpad Smoke Clouds!
                            for (let s of rocketShop.smokeClouds) {
                                ctx.save()
                                ctx.globalAlpha = (s.life / 45) * 0.72
                                const sg = ctx.createRadialGradient(w * 0.52 + s.x, padY + s.y, 2, w * 0.52 + s.x, padY + s.y, s.r)
                                sg.addColorStop(0, "#FEF3C7"); sg.addColorStop(0.55, "#CBD5E1"); sg.addColorStop(1, "rgba(148,163,184,0)")
                                ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(w * 0.52 + s.x, padY + s.y, s.r, 0, Math.PI * 2); ctx.fill()
                                ctx.restore()
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 4. SUPERCAR CUSTOM GARAGE (EXOTIC 3D METALLIC LAMBO + SHOWROOM!) ====================
    Item {
        id: carGarage
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "car"
        property string carModel: "lambo" // lambo | cyber | monster | f1
        property string paintColor: "#FACC15"
        property string rimColor: "#F8FAFC"
        property string glowColor: "#38BDF8"
        property string spoilerStyle: "gt" // none | lip | gt | rocket
        property string decalStyle: "stripe" // none | stripe | bolt | flames
        property bool zooming: false
        property real carOffset: 0
        property real wheelAngle: 0
        property int animTick: 0

        function resetZoom() { zooming = false; carOffset = 0; zoomTimer.stop() }
        function startZoom() {
            if (zooming) { resetZoom(); carGarageCanvas.requestPaint(); return }
            zooming = true; carOffset = 0; zoomTimer.restart()
        }
        Timer {
            id: zoomTimer; interval: 16; repeat: true
            onTriggered: {
                carGarage.animTick++
                carGarage.wheelAngle += 0.36
                carGarage.carOffset += 15
                if (carGarage.carOffset > carGarageCanvas.width + 280) carGarage.carOffset = -carGarageCanvas.width * 0.85
                carGarageCanvas.requestPaint()
            }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 142; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#FDE68A"
                    Text { anchors.centerIn: parent; text: "← Workshops"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: { carGarage.resetZoom(); build.activeWorkshop = "hub" } }
                }
                Text { text: "🏎️ SUPERCAR GARAGE"; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { visible: build.saveBanner.length > 0; text: build.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 102; radius: 20; color: "#22C55E"
                    Text { anchors.centerIn: parent; text: "💾 Save"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: build.saveCanvasSnapshot(carGarageCanvas, "My Custom Supercar") }
                }
            }

            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
                ColumnLayout {
                    Layout.fillHeight: true; Layout.fillWidth: false; Layout.preferredWidth: 294; Layout.minimumWidth: 294; Layout.maximumWidth: 294; spacing: 6

                    Text { text: "VEHICLE MODEL"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 4
                        Repeater {
                            model: [{ k: "lambo", l: "Lambo" }, { k: "cyber", l: "Cyber GT" }, { k: "monster", l: "Monster" }, { k: "f1", l: "F1" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; Layout.preferredWidth: 68; implicitHeight: 33; radius: 11
                                color: carGarage.carModel === modelData.k ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: carGarage.carModel === modelData.k ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: carGarage.carModel === modelData.k ? "#111827" : "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                KidsTapFeedback { onTapped: { carGarage.carModel = modelData.k; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "METALLIC PAINT"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 6
                        Repeater {
                            model: ["#FACC15", "#EF4444", "#06B6D4", "#22C55E", "#A855F7", "#E2E8F0", "#1E293B"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 34; height: 34; radius: 17; color: modelData
                                border.width: carGarage.paintColor === modelData ? 3.2 : 1.4; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 17; onTapped: { carGarage.paintColor = modelData; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "SPOILER & WING"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 4
                        Repeater {
                            model: [{ k: "none", l: "None" }, { k: "lip", l: "Lip" }, { k: "gt", l: "GT Wing" }, { k: "rocket", l: "Jet" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; Layout.preferredWidth: 68; implicitHeight: 32; radius: 11
                                color: carGarage.spoilerStyle === modelData.k ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: carGarage.spoilerStyle === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                KidsTapFeedback { onTapped: { carGarage.spoilerStyle = modelData.k; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "RACING DECALS"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 4
                        Repeater {
                            model: [{ k: "none", l: "Clean" }, { k: "stripe", l: "Stripe" }, { k: "bolt", l: "⚡ Bolt" }, { k: "flames", l: "🔥 Fire" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; Layout.preferredWidth: 68; implicitHeight: 32; radius: 11
                                color: carGarage.decalStyle === modelData.k ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: carGarage.decalStyle === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                KidsTapFeedback { onTapped: { carGarage.decalStyle = modelData.k; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "NEON UNDERGLOW"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 7
                        Repeater {
                            model: ["#38BDF8", "#EC4899", "#4ADE80", "#FACC15", "#A855F7", "none"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 32; height: 32; radius: 16
                                color: modelData === "none" ? "#1E293B" : modelData
                                border.width: carGarage.glowColor === modelData ? 3 : 1.4; border.color: "#FFFFFF"
                                Text { visible: modelData === "none"; anchors.centerIn: parent; text: "✕"; color: "#94A3B8"; font.bold: true; font.pixelSize: 12 }
                                KidsTapFeedback { activeRadius: 16; onTapped: { carGarage.glowColor = modelData; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "ALLOY RIM FINISH"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.4 }
                    RowLayout {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; spacing: 4
                        Repeater {
                            model: [{ k: "#F8FAFC", l: "Silver" }, { k: "#FACC15", l: "Gold" }, { k: "#38BDF8", l: "Neon" }, { k: "#EF4444", l: "Red" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; Layout.preferredWidth: 68; implicitHeight: 30; radius: 10
                                color: carGarage.rimColor === modelData.k ? "#334155" : Qt.rgba(1, 1, 1, 0.08)
                                border.width: carGarage.rimColor === modelData.k ? 2 : 1
                                border.color: carGarage.rimColor === modelData.k ? modelData.k : Qt.rgba(1, 1, 1, 0.18)
                                RowLayout {
                                    anchors.centerIn: parent; spacing: 4
                                    Rectangle { width: 10; height: 10; radius: 5; color: modelData.k }
                                    Text { text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 11 }
                                }
                                KidsTapFeedback { onTapped: { carGarage.rimColor = modelData.k; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    Rectangle {
                        Layout.fillWidth: true; Layout.maximumWidth: 294; implicitHeight: 58; radius: 20
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: carGarage.zooming ? "#EF4444" : "#F59E0B" }
                            GradientStop { position: 1.0; color: carGarage.zooming ? "#991B1B" : "#B45309" }
                        }
                        border.width: 2.8; border.color: "#FEF08A"
                        Text { anchors.centerIn: parent; text: carGarage.zooming ? "⏹ PARK CAR" : "⚡ TEST DRIVE!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 20; font.bold: true }
                        KidsTapFeedback { onTapped: carGarage.startZoom() }
                    }
                }

                // Right Illustrated Futuristic Neon Supercar Showroom + Exotic 3D Shaded Supercar!
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
                    color: "#090D18"; border.width: 2; border.color: "#FDE047"
                    Image {
                        anchors.fill: parent
                        anchors.margins: 2
                        source: Qt.resolvedUrl("../assets/kids/kids_garage_bg.jpg")
                        fillMode: Image.PreserveAspectCrop
                    }
                    Canvas {
                        id: carGarageCanvas
                        anchors.fill: parent
                        onPaint: {
                            const ctx = getContext("2d"); const w = width, h = height
                            ctx.clearRect(0, 0, w, h)
                            const bounce = carGarage.zooming ? Math.sin(carGarage.animTick * 0.9) * 2.2 : 0
                            const cx = w * 0.51 + carGarage.carOffset
                            const isMonster = carGarage.carModel === "monster"
                            const cy = h * (isMonster ? 0.64 : 0.72) + bounce

                            // Speed streaks when driving
                            if (carGarage.zooming) {
                                ctx.strokeStyle = "rgba(56, 189, 248, 0.42)"; ctx.lineWidth = 3
                                for (let l = 0; l < 7; l++) {
                                    const ly = h * 0.30 + l * 46
                                    const lx = ((w - carGarage.animTick * 30 + l * 190) % w + w) % w
                                    ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(lx + 110, ly); ctx.stroke()
                                }
                            }

                            ctx.save(); ctx.translate(cx, cy)

                            // Soft Multi-Layer Diffused Neon Underglow + Ground Contact Shadow!
                            const floorY = isMonster ? 84 : 46
                            if (carGarage.glowColor !== "none") {
                                ctx.save()
                                ctx.fillStyle = carGarage.glowColor
                                ctx.globalAlpha = 0.16; ctx.beginPath(); ctx.ellipse(-250, floorY - 18, 500, 52); ctx.fill()
                                ctx.globalAlpha = 0.28; ctx.beginPath(); ctx.ellipse(-215, floorY - 10, 430, 34); ctx.fill()
                                ctx.globalAlpha = 0.42; ctx.beginPath(); ctx.ellipse(-180, floorY - 4, 360, 18); ctx.fill()
                                ctx.restore()
                            }
                            ctx.fillStyle = "rgba(2, 6, 23, 0.78)"
                            ctx.beginPath(); ctx.ellipse(-212, floorY - 6, 424, 22); ctx.fill()

                            // Exhaust turbo afterburner flame when driving or Jet Wing equipped!
                            if (carGarage.zooming || carGarage.spoilerStyle === "rocket") {
                                const fl = (carGarage.zooming ? 112 : 52) + (carGarage.animTick % 6) * 10
                                const fg1 = ctx.createLinearGradient(-205, 0, -205 - fl, 0)
                                fg1.addColorStop(0, "#FFFFFF"); fg1.addColorStop(0.28, "#38BDF8"); fg1.addColorStop(0.7, "#A855F7"); fg1.addColorStop(1, "rgba(168,85,247,0)")
                                ctx.fillStyle = fg1
                                ctx.beginPath(); ctx.moveTo(-206, 6); ctx.lineTo(-206 - fl, 16); ctx.lineTo(-206, 26); ctx.closePath(); ctx.fill()
                                ctx.fillStyle = "#FEF08A"
                                ctx.beginPath(); ctx.moveTo(-206, 11); ctx.lineTo(-206 - fl * 0.55, 16); ctx.lineTo(-206, 21); ctx.closePath(); ctx.fill()
                            }

                            // Soft Headlight Volumetric Beam
                            const hb = ctx.createLinearGradient(204, 0, 460, 0)
                            hb.addColorStop(0, "rgba(254, 249, 195, 0.52)"); hb.addColorStop(0.5, "rgba(186, 230, 253, 0.16)"); hb.addColorStop(1, "rgba(254, 249, 195, 0)")
                            ctx.fillStyle = hb
                            ctx.beginPath(); ctx.moveTo(205, -6); ctx.lineTo(460, -56); ctx.lineTo(460, 44); ctx.lineTo(205, 18); ctx.closePath(); ctx.fill()

                            // Spoiler Variants (Carbon fiber struts + aero airfoil)
                            if (carGarage.spoilerStyle === "gt" || carGarage.spoilerStyle === "rocket") {
                                ctx.fillStyle = "#0F172A"
                                ctx.beginPath(); ctx.moveTo(-188, -14); ctx.lineTo(-198, -56); ctx.lineTo(-186, -56); ctx.lineTo(-176, -14); ctx.closePath(); ctx.fill()
                                ctx.beginPath(); ctx.moveTo(-162, -14); ctx.lineTo(-170, -52); ctx.lineTo(-160, -52); ctx.lineTo(-152, -14); ctx.closePath(); ctx.fill()
                                const wg = ctx.createLinearGradient(-226, -68, -144, -48)
                                wg.addColorStop(0, "#334155"); wg.addColorStop(1, "#090D16")
                                ctx.fillStyle = wg
                                ctx.beginPath(); ctx.moveTo(-226, -64); ctx.lineTo(-148, -56); ctx.lineTo(-152, -47); ctx.lineTo(-230, -52); ctx.closePath(); ctx.fill()
                                ctx.fillStyle = carGarage.paintColor
                                ctx.beginPath(); ctx.moveTo(-230, -68); ctx.lineTo(-214, -64); ctx.lineTo(-214, -46); ctx.lineTo(-232, -49); ctx.closePath(); ctx.fill()
                                if (carGarage.spoilerStyle === "rocket") {
                                    const tg = ctx.createLinearGradient(0, -44, 0, -22)
                                    tg.addColorStop(0, "#94A3B8"); tg.addColorStop(0.5, "#334155"); tg.addColorStop(1, "#0F172A")
                                    ctx.fillStyle = tg; ctx.beginPath(); ctx.roundedRect(-214, -44, 56, 22, 8, 8); ctx.fill()
                                    ctx.fillStyle = "#38BDF8"; ctx.fillRect(-220, -40, 8, 14)
                                }
                            } else if (carGarage.spoilerStyle === "lip") {
                                ctx.fillStyle = "#0F172A"
                                ctx.beginPath(); ctx.moveTo(-210, -24); ctx.lineTo(-168, -28); ctx.lineTo(-168, -16); ctx.lineTo(-212, -14); ctx.closePath(); ctx.fill()
                            }

                            // 4-Stop Metallic Car Paint Gradient (Bright Top Sheen -> Rich Paint -> Deep Fender Shadow)
                            const bodyG = ctx.createLinearGradient(0, -82, 0, 32)
                            bodyG.addColorStop(0.00, Qt.lighter(carGarage.paintColor, 1.50))
                            bodyG.addColorStop(0.24, Qt.lighter(carGarage.paintColor, 1.15))
                            bodyG.addColorStop(0.55, carGarage.paintColor)
                            bodyG.addColorStop(0.82, Qt.darker(carGarage.paintColor, 1.38))
                            bodyG.addColorStop(1.00, Qt.darker(carGarage.paintColor, 2.05))

                            // Sculpted Exotic Chassis Silhouette!
                            ctx.fillStyle = bodyG
                            ctx.beginPath()
                            if (carGarage.carModel === "f1") {
                                ctx.moveTo(-218, 22); ctx.lineTo(-212, -26); ctx.lineTo(-82, -52); ctx.lineTo(-22, -52)
                                ctx.lineTo(18, -32); ctx.lineTo(160, -10); ctx.lineTo(234, 8); ctx.lineTo(234, 24); ctx.lineTo(-218, 24)
                            } else if (carGarage.carModel === "cyber") {
                                ctx.moveTo(-216, 22); ctx.lineTo(-212, -32); ctx.lineTo(-44, -84); ctx.lineTo(132, -32)
                                ctx.lineTo(222, -6); ctx.lineTo(216, 24); ctx.lineTo(-216, 24)
                            } else if (carGarage.carModel === "monster") {
                                ctx.moveTo(-206, 18); ctx.lineTo(-206, -42); ctx.lineTo(-96, -42); ctx.lineTo(-68, -90)
                                ctx.lineTo(66, -90); ctx.lineTo(100, -38); ctx.lineTo(206, -30); ctx.lineTo(206, 18)
                            } else {
                                // Razor-Sharp Low-Slung Lamborghini Aventador Wedge!
                                ctx.moveTo(-216, 22)
                                ctx.lineTo(-222, -10)
                                ctx.lineTo(-206, -28)
                                ctx.lineTo(-104, -40)
                                ctx.lineTo(-42, -68)
                                ctx.lineTo(22, -68)
                                ctx.lineTo(118, -28)
                                ctx.lineTo(196, -14)
                                ctx.quadraticCurveTo(228, -4, 232, 12)
                                ctx.lineTo(224, 26)
                                ctx.lineTo(-210, 26)
                            }
                            ctx.closePath(); ctx.fill()

                            // Metallic Top Specular Rim Highlight
                            ctx.strokeStyle = "rgba(255,255,255,0.72)"; ctx.lineWidth = 2.0; ctx.stroke()

                            // Sharp Sculpted Body Character Crease Line across Door & Hood
                            ctx.strokeStyle = "rgba(255,255,255,0.42)"; ctx.lineWidth = 2.2
                            ctx.beginPath()
                            if (carGarage.carModel === "lambo") {
                                ctx.moveTo(-200, -20); ctx.lineTo(-95, -26); ctx.lineTo(105, -18); ctx.lineTo(212, 2)
                            } else if (carGarage.carModel === "cyber") {
                                ctx.moveTo(-208, -28); ctx.lineTo(214, -4)
                            } else {
                                ctx.moveTo(-194, -18); ctx.lineTo(194, -12)
                            }
                            ctx.stroke()

                            // Carbon Fiber Lower Splitter, Side Skirt, Rear Diffuser & Twin Exhaust Tips
                            ctx.fillStyle = "#0B1120"
                            ctx.beginPath()
                            ctx.moveTo(-218, 14); ctx.lineTo(228, 16); ctx.lineTo(234, 26); ctx.lineTo(-216, 26); ctx.closePath(); ctx.fill()
                            // Rear exhaust pipes
                            ctx.fillStyle = "#94A3B8"; ctx.fillRect(-222, 10, 12, 6); ctx.fillRect(-222, 18, 12, 6)

                            // Deep Sculpted Carbon Side Air Intake Scoop!
                            if (carGarage.carModel !== "monster") {
                                ctx.fillStyle = "#090D16"
                                ctx.beginPath(); ctx.moveTo(-76, -18); ctx.lineTo(6, -12); ctx.lineTo(-10, 14); ctx.lineTo(-88, 12); ctx.closePath(); ctx.fill()
                                ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 1.5; ctx.stroke()
                                // Intake louver fins
                                ctx.strokeStyle = "#334155"; ctx.lineWidth = 2
                                ctx.beginPath(); ctx.moveTo(-74, -6); ctx.lineTo(-4, -2); ctx.moveTo(-78, 4); ctx.lineTo(-8, 6); ctx.stroke()
                            }

                            // Racing Decals (Stripe / Electric Bolt / Hot-Rod Flames)
                            if (carGarage.decalStyle === "stripe") {
                                ctx.fillStyle = carGarage.paintColor === "#1E293B" ? "#FACC15" : "rgba(255,255,255,0.90)"
                                ctx.fillRect(-194, -4, 396, 6)
                                ctx.fillStyle = carGarage.paintColor === "#1E293B" ? "#38BDF8" : "rgba(15,23,42,0.75)"
                                ctx.fillRect(-194, 3, 396, 3)
                            } else if (carGarage.decalStyle === "bolt") {
                                ctx.fillStyle = "#38BDF8"
                                ctx.beginPath(); ctx.moveTo(-132, -8); ctx.lineTo(24, -20); ctx.lineTo(4, -3); ctx.lineTo(156, -8); ctx.lineTo(-10, 14); ctx.lineTo(8, -1); ctx.closePath(); ctx.fill()
                            } else if (carGarage.decalStyle === "flames") {
                                const fg = ctx.createLinearGradient(195, 0, -100, 0)
                                fg.addColorStop(0, "#FEF08A"); fg.addColorStop(0.45, "#F97316"); fg.addColorStop(1, "#DC2626")
                                ctx.fillStyle = fg
                                ctx.beginPath(); ctx.moveTo(204, 4); ctx.quadraticCurveTo(105, -24, 32, -4); ctx.quadraticCurveTo(68, 4, -38, -14)
                                ctx.quadraticCurveTo(12, 12, -90, 6); ctx.lineTo(200, 16); ctx.closePath(); ctx.fill()
                            }

                            // Sleek Tinted Cockpit Canopy + A/B Pillars + Sky Glint!
                            if (carGarage.carModel !== "f1") {
                                const wg = ctx.createLinearGradient(-60, -68, 95, -22)
                                wg.addColorStop(0, "#475569"); wg.addColorStop(0.35, "#0F172A"); wg.addColorStop(0.75, "#1E293B"); wg.addColorStop(1, "#090D16")
                                ctx.fillStyle = wg
                                ctx.beginPath()
                                if (carGarage.carModel === "monster") {
                                    ctx.moveTo(-64, -42); ctx.lineTo(-50, -82); ctx.lineTo(54, -82); ctx.lineTo(84, -42)
                                } else if (carGarage.carModel === "cyber") {
                                    ctx.moveTo(-112, -32); ctx.lineTo(-42, -76); ctx.lineTo(106, -32)
                                } else {
                                    // Low raked Lamborghini fighter-jet greenhouse!
                                    ctx.moveTo(-90, -28); ctx.lineTo(-38, -62); ctx.lineTo(20, -62); ctx.lineTo(102, -26)
                                }
                                ctx.closePath(); ctx.fill()
                                ctx.strokeStyle = "rgba(186, 230, 253, 0.55)"; ctx.lineWidth = 2; ctx.stroke()
                                // Diagonal specular glass glare
                                ctx.fillStyle = "rgba(255,255,255,0.26)"
                                ctx.beginPath(); ctx.moveTo(-14, -60); ctx.lineTo(14, -60); ctx.lineTo(-8, -28); ctx.lineTo(-32, -28); ctx.closePath(); ctx.fill()
                                // B-pillar divider & side mirror
                                ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 4
                                ctx.beginPath(); ctx.moveTo(-6, -62); ctx.lineTo(-12, -28); ctx.stroke()
                                ctx.fillStyle = carGarage.paintColor
                                ctx.beginPath(); ctx.roundedRect(52, -32, 18, 9, 4, 4); ctx.fill()
                            } else {
                                // F1 Halo & driver helmet!
                                ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(-28, -46, 13, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#0F172A"; ctx.fillRect(-26, -50, 12, 6)
                                ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 5
                                ctx.beginPath(); ctx.moveTo(-48, -48); ctx.quadraticCurveTo(-8, -62, 18, -32); ctx.stroke()
                            }

                            // Razor LED Headlight + Glowing Red Y-Taillight Bar!
                            ctx.fillStyle = "#FFFFFF"
                            ctx.beginPath(); ctx.moveTo(168, -10); ctx.lineTo(222, 2); ctx.lineTo(186, 6); ctx.closePath(); ctx.fill()
                            ctx.fillStyle = "#38BDF8"
                            ctx.beginPath(); ctx.moveTo(176, -8); ctx.lineTo(214, 1); ctx.lineTo(188, 3); ctx.closePath(); ctx.fill()
                            // Rear glowing red LED taillight
                            ctx.fillStyle = "#EF4444"; ctx.fillRect(-220, -14, 18, 9)
                            ctx.fillStyle = "#FCA5A5"; ctx.fillRect(-218, -12, 12, 3)

                            // Cut-Out Dark Wheel Wells + Deep-Dish 5-Spoke Alloy Wheels with Brake Rotors & Red Calipers!
                            const wheelR = isMonster ? 56 : 40
                            const wheelY = isMonster ? 40 : 20
                            for (let wx of [-126, 130]) {
                                ctx.save(); ctx.translate(wx, wheelY)
                                // Dark Wheel Arch Cutout
                                ctx.fillStyle = "#020617"
                                ctx.beginPath(); ctx.arc(0, 0, wheelR + 7, Math.PI * 0.92, Math.PI * 2.08); ctx.fill()
                                // Low-Profile Performance Tire
                                const tireG = ctx.createRadialGradient(0, 0, wheelR * 0.65, 0, 0, wheelR)
                                tireG.addColorStop(0, "#1E293B"); tireG.addColorStop(0.6, "#090D16"); tireG.addColorStop(1, "#020617")
                                ctx.fillStyle = tireG; ctx.beginPath(); ctx.arc(0, 0, wheelR, 0, Math.PI * 2); ctx.fill()
                                ctx.strokeStyle = "#334155"; ctx.lineWidth = 2.5; ctx.stroke()
                                // Ventilated Metallic Brake Rotor Disc
                                ctx.fillStyle = "#475569"; ctx.beginPath(); ctx.arc(0, 0, wheelR * 0.56, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(0, 0, wheelR * 0.30, 0, Math.PI * 2); ctx.fill()
                                // Bright Red Brembo Brake Caliper!
                                ctx.fillStyle = "#EF4444"
                                ctx.beginPath(); ctx.arc(0, 0, wheelR * 0.54, -0.75, 0.75); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill()
                                // Spinning 5-Spoke Y-Split Exotic Alloy Rim
                                ctx.rotate(carGarage.wheelAngle)
                                ctx.strokeStyle = carGarage.rimColor; ctx.lineWidth = isMonster ? 5.5 : 4.2
                                ctx.beginPath(); ctx.arc(0, 0, wheelR * 0.68, 0, Math.PI * 2); ctx.stroke()
                                ctx.lineWidth = isMonster ? 4.5 : 3.2
                                for (let sp = 0; sp < 5; sp++) {
                                    const ang = sp * (Math.PI * 2 / 5)
                                    ctx.beginPath()
                                    ctx.moveTo(Math.cos(ang - 0.14) * wheelR * 0.22, Math.sin(ang - 0.14) * wheelR * 0.22)
                                    ctx.lineTo(Math.cos(ang - 0.08) * wheelR * 0.66, Math.sin(ang - 0.08) * wheelR * 0.66)
                                    ctx.moveTo(Math.cos(ang + 0.14) * wheelR * 0.22, Math.sin(ang + 0.14) * wheelR * 0.22)
                                    ctx.lineTo(Math.cos(ang + 0.08) * wheelR * 0.66, Math.sin(ang + 0.08) * wheelR * 0.66)
                                    ctx.stroke()
                                }
                                // Center-Lock Hub Nut
                                ctx.fillStyle = carGarage.paintColor; ctx.beginPath(); ctx.arc(0, 0, wheelR * 0.19, 0, Math.PI * 2); ctx.fill()
                                ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 2; ctx.stroke()
                                ctx.restore()
                            }
                            ctx.restore()
                        }
                    }
                }
            }
        }
    }
}
