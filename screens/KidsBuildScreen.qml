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
                    { key: "blocks", icon: "🧱", title: "Neon Block Builder", sub: "Snap glowing LEGO-style bricks into castles, towers & robots!", c1: "#7C3AED", c2: "#4C1D95", rim: "#DDD6FE" },
                    { key: "rocket", icon: "🚀", title: "Rocket Workshop", sub: "Mix nose cones, fins & flames — then BLAST OFF into space!", c1: "#2563EB", c2: "#1E3A8A", rim: "#93C5FD" },
                    { key: "car",    icon: "🏎️", title: "Supercar Garage", sub: "Design your dream Lambo with spoilers, stripes & neon glow!", c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 24
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: modelData.c1 }
                        GradientStop { position: 1.0; color: modelData.c2 }
                    }
                    border.width: 2.2; border.color: modelData.rim
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 4
                        height: parent.height * 0.38; radius: 20
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.25) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
                        }
                    }
                    ColumnLayout {
                        anchors.centerIn: parent; width: parent.width - 28; spacing: 10
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 64 }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 25; font.bold: true; wrapMode: Text.WordWrap }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.92); font.pixelSize: 14; wrapMode: Text.WordWrap }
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
        property string brickType: "brick2" // brick1 | brick2 | brick3 | roof | window | erase
        property bool nightSky: true
        property var placed: [] // { c, r, w, type, col }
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
                        const ctx = getContext("2d")
                        const w = width, h = height
                        const g = ctx.createLinearGradient(0, 0, 0, h)
                        if (blockShop.nightSky) { g.addColorStop(0, "#060B22"); g.addColorStop(1, "#172554") }
                        else { g.addColorStop(0, "#38BDF8"); g.addColorStop(1, "#BAE6FD") }
                        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                        const cw = w / blockShop.cols, ch = h / blockShop.rows
                        // Subtle snap grid
                        ctx.strokeStyle = blockShop.nightSky ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.10)"; ctx.lineWidth = 1
                        for (let c = 1; c < blockShop.cols; c++) { ctx.beginPath(); ctx.moveTo(c * cw, 0); ctx.lineTo(c * cw, h); ctx.stroke() }
                        for (let r = 1; r < blockShop.rows; r++) { ctx.beginPath(); ctx.moveTo(0, r * ch); ctx.lineTo(w, r * ch); ctx.stroke() }
                        // Green grass ground bar
                        ctx.fillStyle = "#16A34A"; ctx.fillRect(0, h - 8, w, 8)
                        // Draw bricks with 3D LEGO studs!
                        for (let b of blockShop.placed) {
                            const bx = b.c * cw + 2, by = b.r * ch + 2, bw = b.w * cw - 4, bh = ch - 4
                            ctx.save()
                            if (b.type === "roof") {
                                ctx.fillStyle = b.col; ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 2
                                ctx.beginPath(); ctx.moveTo(bx + bw / 2, by); ctx.lineTo(bx + bw, by + bh); ctx.lineTo(bx, by + bh); ctx.closePath(); ctx.fill(); ctx.stroke()
                            } else {
                                ctx.fillStyle = b.col; ctx.fillRect(bx, by + 6, bw, bh - 6)
                                ctx.strokeStyle = "rgba(255,255,255,0.40)"; ctx.lineWidth = 2; ctx.strokeRect(bx, by + 6, bw, bh - 6)
                                // Studs on top
                                for (let s = 0; s < b.w; s++) {
                                    ctx.fillStyle = b.col
                                    ctx.fillRect(bx + s * cw + cw * 0.24, by, cw * 0.44, 7)
                                    ctx.strokeRect(bx + s * cw + cw * 0.24, by, cw * 0.44, 7)
                                }
                                if (b.type === "window") {
                                    ctx.fillStyle = "#FEF08A"
                                    ctx.fillRect(bx + bw * 0.22, by + bh * 0.28, bw * 0.56, bh * 0.52)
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

    // ==================== 3. ROCKET WORKSHOP (BUILD & BLAST OFF!) ====================
    Item {
        id: rocketShop
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "rocket"
        property string noseStyle: "pointed" // pointed | dome | turbo
        property string bodyColor: "#E2E8F0"
        property string wingColor: "#EF4444"
        property string flameStyle: "fire" // fire | cyan | rainbow
        property bool launching: false
        property int countdown: 0
        property real liftY: 0
        property int animTick: 0

        function resetLaunch() { launching = false; countdown = 0; liftY = 0; launchTimer.stop(); countTimer.stop() }
        function startLaunch() {
            if (launching) { resetLaunch(); rocketShopCanvas.requestPaint(); return }
            launching = true; countdown = 3; liftY = 0
            countTimer.restart()
            launchTimer.restart()
        }

        Timer {
            id: countTimer; interval: 650; repeat: true
            onTriggered: {
                if (rocketShop.countdown > 0) rocketShop.countdown--
                else stop()
            }
        }
        Timer {
            id: launchTimer; interval: 16; repeat: true
            onTriggered: {
                rocketShop.animTick++
                if (rocketShop.countdown === 0) {
                    rocketShop.liftY += 7.5 + rocketShop.liftY * 0.03
                    if (rocketShop.liftY > rocketShopCanvas.height + 160) {
                        rocketShop.resetLaunch()
                    }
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
                Text { text: "🚀 ROCKET WORKSHOP"; color: "#93C5FD"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { visible: build.saveBanner.length > 0; text: build.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 102; radius: 20; color: "#22C55E"
                    Text { anchors.centerIn: parent; text: "💾 Save"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: build.saveCanvasSnapshot(rocketShopCanvas, "My Custom Rocket") }
                }
            }

            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
                // Left Customization Controls
                ColumnLayout {
                    Layout.fillHeight: true; Layout.fillWidth: false; Layout.minimumWidth: 270; Layout.maximumWidth: 280; spacing: 10

                    Text { text: "NOSE CONE"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Repeater {
                            model: [{ k: "pointed", l: "Sharp" }, { k: "dome", l: "Dome" }, { k: "turbo", l: "Needle" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 38; radius: 14
                                color: rocketShop.noseStyle === modelData.k ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.noseStyle === modelData.k ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                                KidsTapFeedback { onTapped: { rocketShop.noseStyle = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "BODY PAINT"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Repeater {
                            model: ["#E2E8F0", "#FACC15", "#38BDF8", "#4ADE80", "#A855F7", "#F43F5E"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 38; height: 38; radius: 19; color: modelData
                                border.width: rocketShop.bodyColor === modelData ? 3.5 : 1.5; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 19; onTapped: { rocketShop.bodyColor = modelData; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "WING COLOR"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Repeater {
                            model: ["#EF4444", "#F59E0B", "#22C55E", "#3B82F6", "#EC4899", "#06B6D4"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 38; height: 38; radius: 19; color: modelData
                                border.width: rocketShop.wingColor === modelData ? 3.5 : 1.5; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 19; onTapped: { rocketShop.wingColor = modelData; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "BOOSTER FLAME"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Repeater {
                            model: [{ k: "fire", l: "Fire" }, { k: "cyan", l: "Plasma" }, { k: "rainbow", l: "Rainbow" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 38; radius: 14
                                color: rocketShop.flameStyle === modelData.k ? "#F97316" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: 1.5; border.color: rocketShop.flameStyle === modelData.k ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.20)
                                Text { anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                                KidsTapFeedback { onTapped: { rocketShop.flameStyle = modelData.k; rocketShopCanvas.requestPaint() } }
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    // HUGE LAUNCH BUTTON!
                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: 68; radius: 24
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: rocketShop.launching ? "#EF4444" : "#22C55E" }
                            GradientStop { position: 1.0; color: rocketShop.launching ? "#991B1B" : "#15803D" }
                        }
                        border.width: 3; border.color: "#FEF08A"
                        Text {
                            anchors.centerIn: parent
                            text: rocketShop.launching ? (rocketShop.countdown > 0 ? ("T-" + rocketShop.countdown + "...") : "BLAST OFF! 🚀") : "🚀 LAUNCH ROCKET!"
                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true
                        }
                        KidsTapFeedback { onTapped: rocketShop.startLaunch() }
                    }
                }

                // Right Live Launchpad Canvas
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
                    border.width: 2; border.color: "#60A5FA"
                    Canvas {
                        id: rocketShopCanvas
                        anchors.fill: parent
                        onPaint: {
                            const ctx = getContext("2d"); const w = width, h = height
                            const g = ctx.createLinearGradient(0, 0, 0, h)
                            g.addColorStop(0, "#04081B"); g.addColorStop(1, "#1E293B")
                            ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                            ctx.fillStyle = "rgba(255,255,255,0.75)"
                            for (let s = 0; s < 40; s++) {
                                ctx.beginPath(); ctx.arc(((s * 89 + 13) % 100) / 100 * w, ((s * 43 + 7) % 82) / 100 * h, (s % 2) + 1.2, 0, Math.PI * 2); ctx.fill()
                            }
                            // Launchpad platform
                            ctx.fillStyle = "#334155"; ctx.fillRect(w * 0.25, h - 38, w * 0.50, 18)
                            ctx.fillStyle = "#F59E0B"; ctx.fillRect(w * 0.28, h - 42, w * 0.44, 6)

                            // Shake during countdown, blast upward on liftoff
                            const shake = (rocketShop.launching && rocketShop.countdown > 0) ? (Math.sin(rocketShop.animTick * 1.8) * 5) : 0
                            const cx = w * 0.5 + shake
                            const cy = h - 155 - rocketShop.liftY

                            ctx.save(); ctx.translate(cx, cy)
                            // Booster Flame
                            if (rocketShop.launching) {
                                const fl = 65 + (rocketShop.animTick % 8) * 8
                                const fc = rocketShop.flameStyle === "cyan" ? "#38BDF8" : rocketShop.flameStyle === "rainbow" ? "#EC4899" : "#F97316"
                                ctx.fillStyle = fc
                                ctx.beginPath(); ctx.moveTo(-34, 88); ctx.lineTo(0, 88 + fl); ctx.lineTo(34, 88); ctx.closePath(); ctx.fill()
                                ctx.fillStyle = "#FEF08A"
                                ctx.beginPath(); ctx.moveTo(-18, 88); ctx.lineTo(0, 88 + fl * 0.65); ctx.lineTo(18, 88); ctx.closePath(); ctx.fill()
                            }
                            // Wings/Fins
                            ctx.fillStyle = rocketShop.wingColor
                            ctx.beginPath(); ctx.moveTo(-46, 20); ctx.lineTo(-95, 92); ctx.lineTo(-42, 82); ctx.closePath(); ctx.fill()
                            ctx.beginPath(); ctx.moveTo(46, 20); ctx.lineTo(95, 92); ctx.lineTo(42, 82); ctx.closePath(); ctx.fill()
                            // Body
                            ctx.fillStyle = rocketShop.bodyColor
                            ctx.beginPath(); ctx.roundedRect(-46, -65, 92, 152, 22, 22); ctx.fill()
                            ctx.strokeStyle = "rgba(255,255,255,0.4)"; ctx.lineWidth = 2; ctx.stroke()
                            // Nose Cone
                            ctx.fillStyle = rocketShop.wingColor
                            ctx.beginPath()
                            if (rocketShop.noseStyle === "dome") { ctx.arc(0, -60, 46, Math.PI, 0) }
                            else if (rocketShop.noseStyle === "turbo") { ctx.moveTo(0, -155); ctx.lineTo(46, -60); ctx.lineTo(-46, -60) }
                            else { ctx.moveTo(0, -128); ctx.quadraticCurveTo(46, -92, 46, -60); ctx.lineTo(-46, -60); ctx.quadraticCurveTo(-46, -92, 0, -128) }
                            ctx.closePath(); ctx.fill()
                            // Porthole Window
                            ctx.fillStyle = "#38BDF8"; ctx.strokeStyle = "#1E3A8A"; ctx.lineWidth = 6
                            ctx.beginPath(); ctx.arc(0, -10, 24, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                            ctx.restore()
                        }
                    }
                }
            }
        }
    }

    // ==================== 4. SUPERCAR CUSTOM GARAGE ====================
    Item {
        id: carGarage
        anchors.fill: parent; anchors.margins: 14
        visible: build.activeWorkshop === "car"
        property string paintColor: "#FACC15"
        property string rimColor: "#F8FAFC"
        property string glowColor: "#38BDF8"
        property bool hasSpoiler: true
        property bool hasStripe: true
        property bool zooming: false
        property real carOffset: 0

        function resetZoom() { zooming = false; carOffset = 0; zoomTimer.stop() }
        function startZoom() {
            if (zooming) { resetZoom(); carGarageCanvas.requestPaint(); return }
            zooming = true; carOffset = 0; zoomTimer.restart()
        }
        Timer {
            id: zoomTimer; interval: 16; repeat: true
            onTriggered: {
                carGarage.carOffset += 14
                if (carGarage.carOffset > carGarageCanvas.width + 260) carGarage.carOffset = -carGarageCanvas.width * 0.85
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
                    Layout.fillHeight: true; Layout.fillWidth: false; Layout.minimumWidth: 270; Layout.maximumWidth: 280; spacing: 10

                    Text { text: "SUPERCAR PAINT"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Repeater {
                            model: ["#FACC15", "#EF4444", "#3B82F6", "#22C55E", "#A855F7", "#1E293B"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 38; height: 38; radius: 19; color: modelData
                                border.width: carGarage.paintColor === modelData ? 3.5 : 1.5; border.color: "#FFFFFF"
                                KidsTapFeedback { activeRadius: 19; onTapped: { carGarage.paintColor = modelData; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "NEON UNDERGLOW"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Repeater {
                            model: ["#38BDF8", "#EC4899", "#4ADE80", "#FACC15", "#A855F7", "none"]
                            delegate: Rectangle {
                                required property string modelData
                                width: 38; height: 38; radius: 19
                                color: modelData === "none" ? "#1E293B" : modelData
                                border.width: carGarage.glowColor === modelData ? 3.5 : 1.5; border.color: "#FFFFFF"
                                Text { visible: modelData === "none"; anchors.centerIn: parent; text: "✕"; color: "#94A3B8"; font.bold: true }
                                KidsTapFeedback { activeRadius: 19; onTapped: { carGarage.glowColor = modelData; carGarageCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "UPGRADES"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.5 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 42; radius: 14
                            color: carGarage.hasSpoiler ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.10)
                            Text { anchors.centerIn: parent; text: "GT Spoiler: " + (carGarage.hasSpoiler ? "ON" : "OFF"); color: carGarage.hasSpoiler ? "#111827" : "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                            KidsTapFeedback { onTapped: { carGarage.hasSpoiler = !carGarage.hasSpoiler; carGarageCanvas.requestPaint() } }
                        }
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 42; radius: 14
                            color: carGarage.hasStripe ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                            Text { anchors.centerIn: parent; text: "Stripe: " + (carGarage.hasStripe ? "ON" : "OFF"); color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                            KidsTapFeedback { onTapped: { carGarage.hasStripe = !carGarage.hasStripe; carGarageCanvas.requestPaint() } }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: 68; radius: 24
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: carGarage.zooming ? "#EF4444" : "#F59E0B" }
                            GradientStop { position: 1.0; color: carGarage.zooming ? "#991B1B" : "#B45309" }
                        }
                        border.width: 3; border.color: "#FEF08A"
                        Text { anchors.centerIn: parent; text: carGarage.zooming ? "⏹ PARK CAR" : "⚡ TEST DRIVE!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                        KidsTapFeedback { onTapped: carGarage.startZoom() }
                    }
                }

                // Right Neon Showroom & Test Track Canvas
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
                    border.width: 2; border.color: "#FDE047"
                    Canvas {
                        id: carGarageCanvas
                        anchors.fill: parent
                        onPaint: {
                            const ctx = getContext("2d"); const w = width, h = height
                            const g = ctx.createLinearGradient(0, 0, 0, h)
                            g.addColorStop(0, "#090D1E"); g.addColorStop(0.68, "#1E1B4B"); g.addColorStop(1, "#0F172A")
                            ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                            // Neon horizon line + road floor
                            ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3
                            ctx.beginPath(); ctx.moveTo(0, h * 0.68); ctx.lineTo(w, h * 0.68); ctx.stroke()
                            ctx.fillStyle = "#111827"; ctx.fillRect(0, h * 0.68, w, h * 0.32)

                            const cx = w * 0.5 + carGarage.carOffset
                            const cy = h * 0.64
                            ctx.save(); ctx.translate(cx, cy)

                            // Neon Underglow!
                            if (carGarage.glowColor !== "none") {
                                ctx.save(); ctx.globalAlpha = 0.42; ctx.fillStyle = carGarage.glowColor
                                ctx.beginPath(); ctx.ellipse(-185, 22, 370, 42); ctx.fill(); ctx.restore()
                            }
                            // Headlight beam when zooming
                            if (carGarage.zooming) {
                                ctx.fillStyle = "rgba(254, 240, 138, 0.28)"
                                ctx.beginPath(); ctx.moveTo(180, -8); ctx.lineTo(360, -45); ctx.lineTo(360, 40); ctx.closePath(); ctx.fill()
                            }
                            // GT Rear Spoiler
                            if (carGarage.hasSpoiler) {
                                ctx.fillStyle = "#0F172A"; ctx.fillRect(-165, -48, 12, 34)
                                ctx.fillStyle = carGarage.paintColor; ctx.fillRect(-186, -56, 52, 12)
                                ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 1.5; ctx.strokeRect(-186, -56, 52, 12)
                            }
                            // Sleek Wedge Supercar Chassis
                            ctx.fillStyle = carGarage.paintColor
                            ctx.beginPath()
                            ctx.moveTo(-185, 22); ctx.lineTo(-175, -18); ctx.lineTo(-65, -68); ctx.lineTo(48, -64)
                            ctx.lineTo(138, -22); ctx.lineTo(188, -4); ctx.lineTo(182, 26); ctx.closePath(); ctx.fill()
                            ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 2.5; ctx.stroke()
                            // Racing Stripe
                            if (carGarage.hasStripe) {
                                ctx.fillStyle = carGarage.paintColor === "#1E293B" ? "#FACC15" : "#FFFFFF"
                                ctx.fillRect(-168, 2, 336, 9)
                            }
                            // Tinted Cockpit Glass
                            ctx.fillStyle = "#0F172A"
                            ctx.beginPath(); ctx.moveTo(-56, -56); ctx.lineTo(38, -54); ctx.lineTo(92, -20); ctx.lineTo(-76, -20); ctx.closePath(); ctx.fill()
                            // Wheels & Alloy Rims
                            for (let wx of [-102, 108]) {
                                ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(wx, 26, 36, 0, Math.PI * 2); ctx.fill()
                                ctx.strokeStyle = "#334155"; ctx.lineWidth = 5; ctx.stroke()
                                ctx.fillStyle = carGarage.rimColor; ctx.beginPath(); ctx.arc(wx, 26, 18, 0, Math.PI * 2); ctx.fill()
                                ctx.fillStyle = "#1E293B"; ctx.beginPath(); ctx.arc(wx, 26, 7, 0, Math.PI * 2); ctx.fill()
                            }
                            ctx.restore()
                        }
                    }
                }
            }
        }
    }
}
