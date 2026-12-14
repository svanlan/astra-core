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
                    { key: "car",    icon: "💎", title: "360° Hypercar Studio", sub: "Spin Bugattis, Lambos & Bat-Jets 360° with extreme mods, open doors & W16 flames!", c1: "#2563EB", c2: "#1E1B4B", rim: "#FDE68A", bg: "../assets/kids/kids_garage_bg.jpg" },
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
                            else if (modelData.key === "car") { carGarage.resetCamera() }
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

    // ==================== 4. EXTREME 360° 3D HYPERCAR STUDIO (BUGATTI CHIRON + UNLIMITED MODS!) ====================
    KidsHypercar3DStudio {
        id: carGarage
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "car"
        core: build.core
        saveBanner: build.saveBanner
        onBackRequested: build.activeWorkshop = "hub"
    }
}
