import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
import "../astra_core/kids_web/garage_drive.js" as Drive

Item {
    id: studio
    required property var core
    property string saveBanner: ""
    signal backRequested()

    // Extreme 360° 3D Hypercar State (Bugatti Chiron default!)
    property string carModel: "bugatti"      // bugatti | lambo | ferrari | monster | batjet
    property string paintColor: "#2563EB"
    property string accentColor: "#0F172A"
    property string paintFinish: "gloss"     // gloss | chameleon | gold | carbon | galaxy | magma
    property string liveryStyle: "stripe"    // none | stripe | flames | bolt | grid
    property string spoilerStyle: "gt"       // none | active | gt | rocket
    property string wheelStyle: "neon"       // alloy | gold | neon | monster
    property string glowColor: "#38BDF8"     // hex | rainbow | none
    property string roofMod: "none"          // none | turbo | police | rockets | crown
    property string showroom: "garage"       // garage | tokyo | space | volcano

    property bool doorsOpen: false
    property real doorAnim: 0.0
    property bool burnout: false
    property bool headlights: true
    property bool autoSpin: true
    property real yaw: -0.62
    property real pitch: 0.24
    property real wheelSpin: 0.0
    property int revFlame: 0
    property int animTick: 0
    property var smokes: []
    property bool dragging: false

    property var drive: null
    property string stats: ""
    onVisibleChanged: if (!visible) drive = null
    onDriveChanged: {
        dragging = false
        smokes = []
        revFlame = 0
        hyperCanvas.requestPaint()
    }
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (studio.drive && Qt.application.state !== Qt.ApplicationActive)
                Drive.releaseDrive(studio.drive)
        }
    }

    function resetCamera() {
        yaw = -0.62; pitch = 0.24; autoSpin = true; revFlame = 0; burnout = false; smokes = []
        hyperCanvas.requestPaint()
    }

    function parseHex(hex) {
        const h = String(hex || "#2563EB").replace("#", "")
        const n = parseInt(h, 16)
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
    }

    function hslToRgbCss(hDeg, sPct, lPct) {
        const h = ((hDeg % 360) + 360) % 360 / 360.0
        const s = sPct / 100.0, l = lPct / 100.0
        const q = l < 0.5 ? l * (1 + s) : l + s - l * s
        const p = 2 * l - q
        function hue2rgb(t) {
            if (t < 0) t += 1
            if (t > 1) t -= 1
            if (t < 1/6) return p + (q - p) * 6 * t
            if (t < 1/2) return q
            if (t < 2/3) return p + (q - p) * (2/3 - t) * 6
            return p
        }
        return "rgb(" + Math.round(hue2rgb(h + 1/3) * 255) + "," + Math.round(hue2rgb(h) * 255) + "," + Math.round(hue2rgb(h - 1/3) * 255) + ")"
    }

    function shadeColor(hex, factor, fin, yawRad, tick, seed) {
        if (fin === "chameleon") return hslToRgbCss((yawRad * 57.3) * 1.4 + tick * 2.2 + seed * 2.5, 92, Math.max(18, Math.min(76, 46 * factor)))
        if (fin === "galaxy") return hslToRgbCss(245 + Math.sin(yawRad * 2 + seed + tick * 0.05) * 55, 88, Math.max(14, Math.min(68, 38 * factor)))
        if (fin === "magma") return hslToRgbCss(12 + Math.sin(tick * 0.09 + seed) * 18, 98, Math.max(18, Math.min(64, 44 * factor)))
        let rgb = fin === "gold" ? [250, 204, 21] : fin === "carbon" ? [34, 42, 58] : parseHex(hex)
        if (fin === "gold") factor *= 1.15
        const spec = factor > 1.12 ? (factor - 1.12) * 175 : 0
        const cl = v => Math.max(0, Math.min(255, Math.round(v)))
        return "rgb(" + cl(rgb[0] * factor + spec) + "," + cl(rgb[1] * factor + spec) + "," + cl(rgb[2] * factor + spec) + ")"
    }

    Timer {
        interval: 33
        running: studio.visible && Qt.application.state === Qt.ApplicationActive
        repeat: true
        onTriggered: {
            studio.animTick++
            if (studio.drive) {
                const d = studio.drive
                Drive.advanceDrive(d, Date.now())
                studio.wheelSpin += d.speed * 0.028
                studio.stats = "★ " + d.stars + "   ·   " + Math.round(d.speed * 2.237) + " mph   ·   " + Math.floor(d.distance) + " m"
            }
            if (!studio.drive && studio.autoSpin && !studio.dragging) studio.yaw += 0.018
            const targetDoor = !studio.drive && studio.doorsOpen ? 1.0 : 0.0
            if (Math.abs(targetDoor - studio.doorAnim) > 0.005) studio.doorAnim += (targetDoor - studio.doorAnim) * 0.18
            if (studio.revFlame > 0) studio.revFlame--
            if (studio.burnout || studio.revFlame > 8) studio.wheelSpin += studio.burnout ? 0.52 : 0.30
            if (studio.drive || studio.autoSpin || studio.burnout || studio.revFlame > 0 || studio.roofMod === "police" || studio.glowColor === "rainbow"
                || studio.paintFinish === "chameleon" || studio.paintFinish === "magma" || Math.abs(targetDoor - studio.doorAnim) > 0.005
                || studio.smokes.length > 0) {
                hyperCanvas.requestPaint()
            }
        }
    }

    function savePoster() {
        if (!core) return
        const title = carModel === "bugatti" ? "My Custom Bugatti Chiron" : "My Extreme Hypercar"
        if (core.kidsTempArtPath && core.saveJuniorArtworkFile) {
            showroomRoot.grabToImage(function(res) {
                const p = core.kidsTempArtPath("hypercar")
                if (res && res.saveToFile(p)) core.saveJuniorArtworkFile(title, p)
            })
        } else if (core.saveJuniorArtwork) {
            core.saveJuniorArtwork(title, hyperCanvas.toDataURL("image/png"))
        }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 10

        // Header Bar
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Rectangle {
                implicitHeight: 42; implicitWidth: 142; radius: 21
                color: studio.drive ? "#19345D" : Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#FDE68A"
                Text { anchors.centerIn: parent; text: studio.drive ? "← Garage" : "← Workshops"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                KidsTapFeedback { onTapped: { if (studio.drive) studio.drive = null; else studio.backRequested() } }
            }
            Text { Layout.fillWidth: true; elide: Text.ElideRight; text: studio.drive ? studio.stats : "Supercar Garage"; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
            Rectangle {
                visible: !studio.drive
                implicitWidth: 144; implicitHeight: 44; radius: 22; color: "#FBBF24"
                Text { anchors.centerIn: parent; text: "🏁 Drive car"; color: "#10162C"; font.bold: true; font.pixelSize: 17 }
                KidsTapFeedback { onTapped: studio.drive = Drive.newDrive() }
            }
            Text { visible: !studio.drive && studio.saveBanner.length > 0; Layout.maximumWidth: 140; elide: Text.ElideRight; text: studio.saveBanner; color: "#4ADE80"; font.bold: true; font.pixelSize: 14 }
            Rectangle {
                visible: !studio.drive
                implicitHeight: 40; implicitWidth: 148; radius: 20; color: "#22C55E"
                Text { anchors.centerIn: parent; text: "💾 Save Hypercar"; color: "#06101F"; font.bold: true; font.pixelSize: 14 }
                KidsTapFeedback { onTapped: studio.savePoster() }
            }
        }

        // Main Split: Scrollable Extreme Controls Left + Interactive 360° Showroom Right
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12

            Flickable {
                visible: !studio.drive
                Layout.fillWidth: false; Layout.preferredWidth: 320; Layout.minimumWidth: 320; Layout.maximumWidth: 320
                Layout.fillHeight: true
                contentWidth: 320; contentHeight: ctrlCol.implicitHeight + 24; clip: true

                Column {
                    id: ctrlCol; width: 312; spacing: 10

                    Text { text: "HYPERCAR MODEL"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [
                                { k: "bugatti", l: "💎 Bugatti" }, { k: "lambo", l: "⚡ Lambo" },
                                { k: "ferrari", l: "🏎️ Cyber GT" }, { k: "monster", l: "🛻 Monster" }, { k: "batjet", l: "🛸 Bat-Jet" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.carModel === modelData.k
                                height: 42; width: mLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: mLbl; anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback {
                                    onTapped: {
                                        studio.carModel = modelData.k
                                        if (modelData.k === "bugatti") { studio.paintColor = "#2563EB"; studio.accentColor = "#0F172A" }
                                        hyperCanvas.requestPaint()
                                    }
                                }
                            }
                        }
                    }

                    Text { text: "EXOTIC PAINT FINISH"; color: "#F9A8D4"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [
                                { k: "gloss", l: "✨ Gloss" }, { k: "chameleon", l: "🌈 Chameleon" }, { k: "gold", l: "🏆 24K Gold" },
                                { k: "carbon", l: "⬛ Carbon" }, { k: "galaxy", l: "🌌 Galaxy" }, { k: "magma", l: "🌋 Magma" }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.paintFinish === modelData.k
                                height: 42; width: fLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10)
                                border.width: sel ? 1.8 : 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: fLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.paintFinish = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "PRIMARY BODY COLOR"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: ["#2563EB","#EF4444","#FACC15","#22C55E","#06B6D4","#A855F7","#EC4899","#F97316","#F8FAFC","#1E293B"]
                            delegate: Rectangle {
                                required property string modelData
                                readonly property bool sel: studio.paintColor === modelData
                                width: 38; height: 38; radius: 19; color: modelData
                                border.width: sel ? 3 : 1.5; border.color: "#FFFFFF"
                                KidsTapFeedback { onTapped: { studio.paintColor = modelData; studio.paintFinish = "gloss"; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "TWO-TONE C-LINE & ACCENT"; color: "#93C5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: ["#0F172A","#38BDF8","#FACC15","#EF4444","#FFFFFF","#EC4899","#22C55E","#F97316"]
                            delegate: Rectangle {
                                required property string modelData
                                readonly property bool sel: studio.accentColor === modelData
                                width: 38; height: 38; radius: 19; color: modelData
                                border.width: sel ? 3 : 1.5; border.color: "#FFFFFF"
                                KidsTapFeedback { onTapped: { studio.accentColor = modelData; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "LIVERY & AERO WING"; color: "#C4B5FD"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [{ k: "none", l: "Clean" }, { k: "stripe", l: "Stripes" }, { k: "flames", l: "🔥 Fire" }, { k: "bolt", l: "⚡ Bolt" }, { k: "grid", l: "Cyber" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.liveryStyle === modelData.k
                                height: 42; width: lLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#7C3AED" : Qt.rgba(1, 1, 1, 0.10); border.width: 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: lLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.liveryStyle = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [{ k: "none", l: "Stock" }, { k: "active", l: "Active" }, { k: "gt", l: "GT Wing" }, { k: "rocket", l: "🚀 Twin Jets" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.spoilerStyle === modelData.k
                                height: 42; width: sLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#2563EB" : Qt.rgba(1, 1, 1, 0.10); border.width: 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: sLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.spoilerStyle = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "WHEELS & MONSTER LIFT KIT"; color: "#FDE68A"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [{ k: "alloy", l: "Alloy" }, { k: "gold", l: "Gold" }, { k: "neon", l: "Neon LED" }, { k: "monster", l: "🛻 LIFT KIT!" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.wheelStyle === modelData.k
                                height: 42; width: wLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.10); border.width: 1; border.color: sel ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: wLbl; anchors.centerIn: parent; text: modelData.l; color: sel ? "#0F172A" : "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.wheelStyle = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "CRAZY ROOF & ENGINE MODS"; color: "#F9A8D4"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [{ k: "none", l: "Clean" }, { k: "turbo", l: "🔧 Twin Turbo" }, { k: "police", l: "🚨 Police" }, { k: "rockets", l: "🚀 Rockets" }, { k: "crown", l: "👑 Crown" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.roofMod === modelData.k
                                height: 42; width: rLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10); border.width: 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: rLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.roofMod = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "NEON UNDERGLOW & SHOWROOM"; color: "#67E8F9"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: ["#38BDF8","#EC4899","#4ADE80","#FACC15","rainbow","none"]
                            delegate: Rectangle {
                                required property string modelData
                                readonly property bool sel: studio.glowColor === modelData
                                width: 38; height: 38; radius: 19
                                color: modelData === "none" ? "#1E293B" : (modelData === "rainbow" ? "#A855F7" : modelData)
                                border.width: sel ? 3 : 1.5; border.color: "#FFFFFF"
                                Text { anchors.centerIn: parent; text: modelData === "none" ? "✕" : (modelData === "rainbow" ? "🌈" : ""); color: "#FFFFFF"; font.pixelSize: 12 }
                                KidsTapFeedback { onTapped: { studio.glowColor = modelData; hyperCanvas.requestPaint() } }
                            }
                        }
                    }
                    Flow {
                        width: 312; spacing: 8
                        Repeater {
                            model: [{ k: "garage", l: "🏎️ Garage" }, { k: "tokyo", l: "🌃 Tokyo" }, { k: "space", l: "🌌 Space" }, { k: "volcano", l: "🌋 Volcano" }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool sel: studio.showroom === modelData.k
                                height: 42; width: shLbl.implicitWidth + 28; radius: 14
                                color: sel ? "#7C3AED" : Qt.rgba(1, 1, 1, 0.10); border.width: 1; border.color: sel ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.22)
                                Text { id: shLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                                KidsTapFeedback { onTapped: { studio.showroom = modelData.k; hyperCanvas.requestPaint() } }
                            }
                        }
                    }

                    Text { text: "LIVE CAR CONTROLS"; color: "#86EFAC"; font.pixelSize: 12; font.bold: true; font.letterSpacing: 1.1 }
                    Flow {
                        width: 312; spacing: 8
                        Rectangle {
                            height: 44; width: 150; radius: 14; color: studio.doorsOpen ? "#22C55E" : Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: "#86EFAC"
                            Text { anchors.centerIn: parent; text: studio.doorsOpen ? "🚪 Close Doors" : "🚪 Open Doors"; color: studio.doorsOpen ? "#052E16" : "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                            KidsTapFeedback { onTapped: studio.doorsOpen = !studio.doorsOpen }
                        }
                        Rectangle {
                            height: 44; width: 150; radius: 14; color: studio.burnout ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.12); border.width: 1; border.color: "#FEF08A"
                            Text { anchors.centerIn: parent; text: studio.burnout ? "⏹ Stop Burnout" : "💨 Burnout!"; color: studio.burnout ? "#0F172A" : "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                            KidsTapFeedback { onTapped: studio.burnout = !studio.burnout }
                        }
                    }

                    Rectangle {
                        width: 308; height: 54; radius: 16
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#EF4444" }
                            GradientStop { position: 1.0; color: "#B91C1C" }
                        }
                        border.width: 2; border.color: "#FEF08A"
                        Text { anchors.centerIn: parent; text: "🔥 REV ENGINE & FLAME BLAST!"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                        KidsTapFeedback {
                            onTapped: {
                                studio.revFlame = 55
                                if (studio.core && studio.core.speakKids) {
                                    studio.core.speakKids(studio.carModel === "bugatti" ? "Vroom! Listen to that Bugatti W16!" : "Turbo blast off!")
                                }
                            }
                        }
                    }
                }
            }

            // Right Interactive 360° 3D Showroom Canvas
            Rectangle {
                id: showroomRoot
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 22; clip: true
                color: "#090D18"; border.width: 2; border.color: "#FDE68A"

                Image {
                    anchors.fill: parent
                    visible: studio.showroom === "garage" || studio.showroom === "space"
                    source: studio.showroom === "space" ? Qt.resolvedUrl("../assets/kids/kids_space_bg.jpg") : Qt.resolvedUrl("../assets/kids/kids_garage_bg.jpg")
                    fillMode: Image.PreserveAspectCrop
                    opacity: 0.72
                }

                Canvas {
                    id: hyperCanvas
                    anchors.fill: parent
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    Component.onCompleted: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        const w = width, h = height
                        if (w <= 10 || h <= 10) return
                        ctx.clearRect(0, 0, w, h)

                        const car = studio.drive ? Drive.road(ctx,w,h,studio.drive) : null
                        if (!car && studio.showroom === "tokyo") {
                            const g = ctx.createLinearGradient(0, 0, 0, h)
                            g.addColorStop(0, "#09041A"); g.addColorStop(0.55, "#2E1065"); g.addColorStop(0.66, "#EC4899"); g.addColorStop(1, "#090D1F")
                            ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                            ctx.strokeStyle = "rgba(56,189,248,0.28)"; ctx.lineWidth = 1.2
                            for (let gy = h * 0.64; gy < h; gy += 20) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke() }
                        } else if (!car && studio.showroom === "volcano") {
                            const g = ctx.createLinearGradient(0, 0, 0, h)
                            g.addColorStop(0, "#1C0806"); g.addColorStop(0.58, "#7C2D12"); g.addColorStop(0.68, "#F97316"); g.addColorStop(1, "#180A08")
                            ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
                        }

                        const shX = studio.revFlame > 0 ? (Math.random() - 0.5) * 5 : 0
                        const shY = studio.revFlame > 0 ? (Math.random() - 0.5) * 3.5 : 0
                        const cx = car ? car.x : w * 0.5 + shX, cy = car ? car.y - 56*car.scale : h * 0.64 + shY
                        const fov = car ? car.scale*610 : Math.min(w,h)*1.48, camDist = 610
                        const viewYaw = car ? Math.PI/2 - studio.drive.velocity*0.08 : studio.yaw
                        const viewPitch = car ? 0.32 : studio.pitch
                        const cosY = Math.cos(viewYaw), sinY = Math.sin(viewYaw)
                        const cosP = Math.cos(viewPitch), sinP = Math.sin(viewPitch)

                        function project(x, y, z) {
                            const x1 = x * cosY - z * sinY
                            const z1 = x * sinY + z * cosY
                            const y2 = y * cosP + z1 * sinP
                            const z2 = -y * sinP + z1 * cosP + camDist
                            const sc = fov / Math.max(120, z2)
                            return { x: cx + x1 * sc, y: cy - y2 * sc, z: z2, sc: sc }
                        }

                        const m = studio.carModel
                        const isBig = m === "monster" || studio.wheelStyle === "monster"
                        const wheelR = isBig ? 40 : 28
                        const liftY = isBig ? 28 : 0
                        const floorY = -(wheelR - (isBig ? 18 : 16))

                        // Turntable ring & floor shadow
                        const glowCol = studio.glowColor === "rainbow" ? studio.hslToRgbCss(studio.animTick * 6, 95, 58) : studio.glowColor
                        ctx.beginPath()
                        for (let i = 0; i <= 36; i++) {
                            const a = (i / 36) * Math.PI * 2, p = project(Math.cos(a) * 195, floorY, Math.sin(a) * 195)
                            if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y)
                        }
                        ctx.strokeStyle = "rgba(125,211,252,0.48)"; ctx.lineWidth = 3; if (!car) ctx.stroke()
                        if (glowCol !== "none") {
                            ctx.save(); ctx.globalAlpha = 0.42; ctx.fillStyle = glowCol; ctx.beginPath()
                            for (let i = 0; i <= 28; i++) {
                                const a = (i / 28) * Math.PI * 2, p = project(Math.cos(a) * 168, floorY, Math.sin(a) * 92)
                                if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y)
                            }
                            ctx.fill(); ctx.restore()
                        }
                        ctx.beginPath()
                        for (let i = 0; i <= 28; i++) {
                            const a = (i / 28) * Math.PI * 2, p = project(Math.cos(a) * 148, floorY + 0.5, Math.sin(a) * 70)
                            if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y)
                        }
                        ctx.fillStyle = "rgba(2,6,23,0.72)"; ctx.fill()

                        const faces = []
                        function addQuad(pts, baseCol, opts) {
                            const o = opts || ({})
                            const pr = pts.map(p => project(p[0], p[1] + liftY, p[2]))
                            let sumZ = 0; for (let p of pr) sumZ += p.z
                            const avgZ = sumZ / pr.length
                            const v1 = [pts[1][0] - pts[0][0], pts[1][1] - pts[0][1], pts[1][2] - pts[0][2]]
                            const v2 = [pts[2][0] - pts[0][0], pts[2][1] - pts[0][1], pts[2][2] - pts[0][2]]
                            const nx = v1[1] * v2[2] - v1[2] * v2[1], ny = v1[2] * v2[0] - v1[0] * v2[2], nz = v1[0] * v2[1] - v1[1] * v2[0]
                            const len = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1
                            const dot = Math.abs((nx * 0.35 + ny * 0.86 + nz * 0.36) / len)
                            const fill = o.unlit ? baseCol : studio.shadeColor(baseCol, 0.52 + dot * 0.78, o.rawColor ? "gloss" : studio.paintFinish, studio.yaw, studio.animTick, o.seed || 0)
                            faces.push({ pr: pr, avgZ: avgZ + (o.zBias || 0), fill: fill, stroke: o.stroke || "rgba(255,255,255,0.16)", lw: o.lw || 1.0, drawExtra: o.drawExtra || null })
                        }
                        function addBox(x0, x1, y0, y1, z0, z1, col, opts) {
                            addQuad([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], col, Object.assign({ seed: 1 }, opts))
                            addQuad([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], col, Object.assign({ seed: 2 }, opts))
                            addQuad([[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]], col, Object.assign({ seed: 3 }, opts))
                            addQuad([[x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]], col, Object.assign({ seed: 4 }, opts))
                            addQuad([[x0, y0, z1], [x0, y0, z0], [x0, y1, z0], [x0, y1, z1]], col, Object.assign({ seed: 5 }, opts))
                        }

                        const profiles = {
                            bugatti: [[148,6,16,20,44,48,36],[130,4,26,33,56,62,52],[88,4,34,41,60,66,56],[44,4,37,45,58,63,52],[8,4,40,70,58,64,40],[-42,4,41,71,60,66,41],[-92,4,42,53,62,68,54],[-132,6,38,46,58,64,52],[-146,10,32,38,52,56,46]],
                            lambo:   [[158,4,13,16,46,50,36],[132,3,22,29,60,66,54],[86,3,30,37,64,70,58],[36,3,33,41,62,68,54],[-2,3,35,63,62,68,38],[-50,3,37,63,64,70,40],[-104,4,38,46,64,70,56],[-144,8,34,40,58,64,52],[-152,12,28,34,52,56,46]],
                            ferrari: [[152,5,16,20,44,48,36],[124,4,26,33,58,63,52],[82,4,34,40,60,65,54],[38,4,36,44,57,62,50],[2,4,38,67,58,63,38],[-46,4,39,67,60,65,40],[-98,5,40,49,62,67,54],[-138,8,35,42,56,62,50],[-146,12,30,36,50,54,44]],
                            monster: [[130,18,42,56,54,58,50],[90,18,46,62,58,62,54],[44,18,48,64,58,62,54],[18,18,50,96,58,62,46],[-42,18,50,96,58,62,46],[-56,18,48,64,58,62,54],[-126,18,44,60,56,60,52]],
                            batjet:  [[172,4,12,15,22,28,18],[128,3,20,26,56,64,46],[74,3,28,36,66,74,54],[22,3,32,62,64,72,32],[-44,3,34,62,66,74,34],[-104,4,36,44,68,76,52],[-150,8,30,36,60,66,48]]
                        }
                        const prof = profiles[m] || profiles.bugatti
                        const isBug = m === "bugatti"
                        for (let i = 0; i < prof.length - 1; i++) {
                            const a = prof[i], b = prof[i + 1]
                            const segCol = (isBug && (a[0] + b[0]) * 0.5 < -4) ? studio.accentColor : studio.paintColor
                            const isWind = (m !== "monster" && i === 3) || (m === "monster" && i === 2)
                            const isSideG = (m !== "monster" && i === 4) || (m === "monster" && i === 3)
                            const isRearG = (m !== "monster" && i === 5)
                            addQuad([[a[0], a[3], -a[6]], [b[0], b[3], -b[6]], [b[0], b[3], b[6]], [a[0], a[3], a[6]]],
                                    isWind ? "#0C4A6E" : isRearG ? "#0F172A" : segCol,
                                    (isWind || isRearG) ? { rawColor: true, stroke: "#7DD3FC", lw: 1.5, seed: i } : { seed: i + 1 })
                            for (let s of [-1, 1]) {
                                if (isSideG) {
                                    const lf = studio.doorAnim * 44, ot = studio.doorAnim * 20
                                    addQuad([[a[0], a[2], s * a[5]], [b[0], b[2] + lf * 0.3, s * (b[5] + ot)], [b[0], b[3] + lf, s * (b[6] + ot * 1.1)], [a[0], a[3] + lf * 0.35, s * (a[6] + ot * 0.5)]],
                                            "#1E3A8A", { rawColor: true, stroke: "#93C5FD", lw: 1.8, seed: i + 10 })
                                } else {
                                    addQuad([[a[0], a[2], s * a[5]], [b[0], b[2], s * b[5]], [b[0], b[3], s * b[6]], [a[0], a[3], s * a[6]]], segCol, { seed: i + 20 })
                                }
                                addQuad([[a[0], a[1], s * a[4]], [b[0], b[1], s * b[4]], [b[0], b[2], s * b[5]], [a[0], a[2], s * a[5]]], segCol, { seed: i + 30 })
                            }
                        }

                        const fn = prof[0], rn = prof[prof.length - 1]
                        addQuad([[fn[0], fn[1], -fn[4]], [fn[0], fn[1], fn[4]], [fn[0], fn[2], fn[5]], [fn[0], fn[2], -fn[5]]], studio.paintColor, { seed: 40 })
                        addQuad([[fn[0], fn[2], -fn[5]], [fn[0], fn[2], fn[5]], [fn[0], fn[3], fn[6]], [fn[0], fn[3], -fn[6]]], studio.paintColor, { seed: 41 })
                        addQuad([[rn[0], rn[1], rn[4]], [rn[0], rn[1], -rn[4]], [rn[0], rn[2], -rn[5]], [rn[0], rn[2], rn[5]]], "#0F172A", { rawColor: true, seed: 42 })
                        addQuad([[rn[0], rn[2], rn[5]], [rn[0], rn[2], -rn[5]], [rn[0], rn[3], -rn[6]], [rn[0], rn[3], rn[6]]], "#0F172A", { rawColor: true, seed: 43 })

                        if (isBug) {
                            // Bugatti Horseshoe Grille, EB emblem, Chrome C-line, Quad LEDs, Quad Exhausts
                            addQuad([[fn[0] + 1.5, 6, -15], [fn[0] + 1.5, 6, 15], [fn[0] + 1.5, 17, 17], [fn[0] + 1.5, 25, 11], [fn[0] + 1.5, 25, -11], [fn[0] + 1.5, 17, -17]], "#090D16", { unlit: true, stroke: "#F1F5F9", lw: 3.2, zBias: -3 })
                            addQuad([[fn[0] + 2.2, 23, -4], [fn[0] + 2.2, 23, 4], [fn[0] + 2.2, 27, 4], [fn[0] + 2.2, 27, -4]], "#EF4444", { unlit: true, stroke: "#FFFFFF", lw: 1.2, zBias: -4 })
                            for (let s of [-1, 1]) {
                                const zc = s * 66.5
                                addQuad([[18, 6, zc], [26, 6, zc], [-12, 39, zc], [-20, 39, zc]], "#F1F5F9", { unlit: true, stroke: "#FFFFFF", lw: 1.8, zBias: -2 })
                                addQuad([[-20, 39, zc], [-12, 39, zc], [2, 68, s * 44], [-6, 68, s * 44]], "#F1F5F9", { unlit: true, stroke: "#FFFFFF", lw: 1.8, zBias: -2 })
                                for (let d = 0; d < 4; d++) {
                                    const z0 = s * (24 + d * 6.5)
                                    addQuad([[fn[0] - 4, 21, z0], [fn[0] - 4, 21, z0 + s * 4], [fn[0] - 4, 24.5, z0 + s * 4], [fn[0] - 4, 24.5, z0]], "#FEF9C3", { unlit: true, zBias: -4 })
                                }
                            }
                            for (let ez of [-18, -6, 6, 18]) addBox(rn[0] - 4, rn[0] + 1, 12, 18, ez - 3.5, ez + 3.5, "#CBD5E1", { rawColor: true })
                        } else {
                            for (let s of [-1, 1]) addQuad([[fn[0] + 1, fn[2] - 4, s * 22], [fn[0] + 1, fn[2] - 4, s * (fn[5] - 6)], [fn[0] + 1, fn[2] + 2, s * (fn[5] - 8)], [fn[0] + 1, fn[2] + 2, s * 20]], "#FEF9C3", { unlit: true, stroke: "#FFFFFF", lw: 1.2, zBias: -3 })
                            if (m === "batjet") for (let s of [-1, 1]) addQuad([[-150, 32, s * 62], [-96, 32, s * 62], [-162, 78, s * 72], [-168, 36, s * 66]], studio.accentColor, { rawColor: true, stroke: "#38BDF8", lw: 2 })
                        }
                        addQuad([[rn[0] - 1.5, rn[2] - 4, -rn[5] * 0.88], [rn[0] - 1.5, rn[2] - 4, rn[5] * 0.88], [rn[0] - 1.5, rn[2] + 2, rn[5] * 0.88], [rn[0] - 1.5, rn[2] + 2, -rn[5] * 0.88]], "#EF4444", { unlit: true, stroke: "#FCA5A5", lw: 2, zBias: -3 })

                        // Liveries
                        if (studio.liveryStyle === "stripe") {
                            for (let i = 0; i < prof.length - 1; i++) {
                                const a = prof[i], b = prof[i + 1]
                                if ((m !== "monster" && (i === 3 || i === 5)) || (m === "monster" && i === 2)) continue
                                for (let sz of [-10, 10]) addQuad([[a[0], a[3] + 1.2, sz - 4], [b[0], b[3] + 1.2, sz - 4], [b[0], b[3] + 1.2, sz + 4], [a[0], a[3] + 1.2, sz + 4]], "#FFFFFF", { unlit: true, zBias: -2 })
                            }
                        } else if (studio.liveryStyle === "flames") {
                            for (let s of [-1, 1]) { const zf = s * 66.5; addQuad([[118, 14, zf], [104, 24, zf], [22, 32, zf], [-36, 16, zf]], "#F97316", { unlit: true, stroke: "#FEF08A", lw: 2, zBias: -3 }) }
                        } else if (studio.liveryStyle === "bolt") {
                            for (let s of [-1, 1]) { const zf = s * 66.5; addQuad([[112, 22, zf], [36, 30, zf], [16, 16, zf], [-64, 24, zf]], "#38BDF8", { unlit: true, stroke: "#FFFFFF", lw: 2, zBias: -3 }) }
                        }

                        // Spoiler & Jet Flames
                        const tailX = rn[0], tailY = rn[3]
                        if (studio.spoilerStyle === "active") addBox(tailX - 6, tailX + 18, tailY + 6, tailY + 11, -50, 50, studio.accentColor, { rawColor: true })
                        else if (studio.spoilerStyle === "gt" || studio.spoilerStyle === "rocket") {
                            addBox(tailX + 2, tailX + 12, tailY - 2, tailY + 26, -38, -32, "#0F172A", { rawColor: true })
                            addBox(tailX + 2, tailX + 12, tailY - 2, tailY + 26, 32, 38, "#0F172A", { rawColor: true })
                            addBox(tailX - 14, tailX + 18, tailY + 24, tailY + 30, -64, 64, "#1E293B", { rawColor: true, stroke: "#38BDF8", lw: 1.5 })
                            addBox(tailX - 16, tailX + 18, tailY + 16, tailY + 34, -67, -63, studio.paintColor, { rawColor: true })
                            addBox(tailX - 16, tailX + 18, tailY + 16, tailY + 34, 63, 67, studio.paintColor, { rawColor: true })
                        }
                        if (studio.spoilerStyle === "rocket" || studio.revFlame > 0 || studio.burnout) {
                            const flLen = (studio.revFlame > 0 ? 115 : 64) + Math.random() * 24
                            for (let fz of [-16, 16]) {
                                addQuad([[tailX - 2, 14, fz - 7], [tailX - flLen, 20, fz], [tailX - 2, 26, fz + 7], [tailX - 2, 20, fz]], "#38BDF8", { unlit: true, stroke: "#FFFFFF", lw: 1.5 })
                                addQuad([[tailX - 2, 17, fz - 3.5], [tailX - flLen * 0.62, 20, fz], [tailX - 2, 23, fz + 3.5], [tailX - 2, 20, fz]], "#FEF08A", { unlit: true })
                            }
                        }

                        // Crazy Roof Mods
                        const yRoof = m === "monster" ? 96 : (m === "lambo" ? 63 : 71)
                        if (studio.roofMod === "turbo") {
                            addBox(56, 98, 40, 62, -18, 18, "#CBD5E1", { rawColor: true, stroke: "#FFFFFF", lw: 2 })
                            addBox(94, 102, 46, 58, -12, 12, "#EF4444", { unlit: true })
                        } else if (studio.roofMod === "police") {
                            const fl = Math.floor(studio.animTick / 4) % 2 === 0
                            addBox(-24, -6, yRoof, yRoof + 12, -30, -2, fl ? "#EF4444" : "#7F1D1D", { unlit: true })
                            addBox(-24, -6, yRoof, yRoof + 12, 2, 30, fl ? "#1E3A8A" : "#38BDF8", { unlit: true })
                        } else if (studio.roofMod === "rockets") {
                            addBox(-42, 12, yRoof + 1, yRoof + 20, -24, 24, "#334155", { rawColor: true, stroke: "#FACC15", lw: 2 })
                        } else if (studio.roofMod === "crown") {
                            addBox(-24, 8, yRoof + 1, yRoof + 24, -20, 20, "#FACC15", { unlit: true, stroke: "#FEF9C3", lw: 2.5 })
                        }

                        // 4 Independent 3D Wheels FLUSH on the showroom floor!
                        const wheelY = floorY + wheelR
                        const wheelZ = isBig ? 68 : 60
                        const rimCol = studio.wheelStyle === "gold" ? "#FACC15" : studio.wheelStyle === "neon" ? "#38BDF8" : "#E2E8F0"
                        const wPos = [[86, wheelY, wheelZ], [86, wheelY, -wheelZ], [-86, wheelY, wheelZ], [-86, wheelY, -wheelZ]]
                        for (let wpCoord of wPos) {
                            const wp = project(wpCoord[0], wpCoord[1], wpCoord[2])
                            if (isBig) addBox(wpCoord[0] - 5, wpCoord[0] + 5, wheelY, liftY + 8, wpCoord[2] * 0.65, wpCoord[2] * 0.92, "#FACC15", { rawColor: true })
                            faces.push({
                                avgZ: wp.z - 4, pr: [wp],
                                drawExtra: function() {
                                    const rad = wheelR * wp.sc
                                    const rx = Math.max(0.36, Math.abs(cosY)) * rad + 4
                                    ctx.save(); ctx.translate(wp.x, wp.y)
                                    ctx.fillStyle = "#090D16"; ctx.strokeStyle = "#334155"; ctx.lineWidth = isBig ? 4.5 : 2.5
                                    ctx.beginPath(); ctx.ellipse(-rx, -rad, rx * 2, rad * 2); ctx.fill(); ctx.stroke()
                                    ctx.strokeStyle = rimCol; ctx.lineWidth = 3
                                    ctx.beginPath(); ctx.ellipse(-rx * 0.64, -rad * 0.64, rx * 1.28, rad * 1.28); ctx.stroke()
                                    for (let s = 0; s < 5; s++) {
                                        const a = studio.wheelSpin + s * (Math.PI * 2 / 5)
                                        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(a) * rx * 0.62, Math.sin(a) * rad * 0.62); ctx.stroke()
                                    }
                                    ctx.fillStyle = studio.paintColor; ctx.beginPath(); ctx.arc(0, 0, Math.max(3, rad * 0.16), 0, Math.PI * 2); ctx.fill()
                                    ctx.restore()
                                }
                            })
                        }

                        faces.sort((a, b) => b.avgZ - a.avgZ)
                        for (let f of faces) {
                            if (f.drawExtra) { f.drawExtra(); continue }
                            ctx.save()
                            ctx.fillStyle = f.fill; ctx.strokeStyle = f.stroke; ctx.lineWidth = f.lw
                            ctx.beginPath()
                            for (let i = 0; i < f.pr.length; i++) {
                                if (i === 0) ctx.moveTo(f.pr[i].x, f.pr[i].y)
                                else ctx.lineTo(f.pr[i].x, f.pr[i].y)
                            }
                            ctx.closePath(); ctx.fill(); ctx.stroke()
                            ctx.restore()
                        }
                    }
                }

                // Touch-drag to spin 360° & tilt pitch!
                MouseArea {
                    enabled: !studio.drive
                    anchors.fill: parent
                    property real lastX: 0
                    property real lastY: 0
                    onPressed: mouse => { studio.dragging = true; studio.autoSpin = false; lastX = mouse.x; lastY = mouse.y }
                    onPositionChanged: mouse => {
                        if (!pressed) return
                        studio.yaw += (mouse.x - lastX) * 0.012
                        studio.pitch = Math.max(0.08, Math.min(0.82, studio.pitch + (mouse.y - lastY) * 0.008))
                        lastX = mouse.x; lastY = mouse.y
                        hyperCanvas.requestPaint()
                    }
                    onReleased: studio.dragging = false
                }

                Row {
                    visible: !!studio.drive
                    anchors.bottom: parent.bottom; anchors.bottomMargin: 8
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 10
                    Repeater {
                        model: ["left", "right", "brake", "turbo"]
                        delegate: Rectangle {
                            required property int index
                            required property string modelData
                            width: (showroomRoot.width-48)/4
                            height: Math.min(70,Math.max(46,showroomRoot.height*0.16))
                            radius: 18
                            color: pad.pressed ? "#E0F2FE" : ["#075985","#075985","#B91C45","#6D28D9"][index]
                            border.color: "#AFD9FF"; border.width: 2
                            Accessible.name: caption.text
                            Accessible.role: Accessible.Button
                            Text {
                                id: caption; anchors.centerIn: parent
                                text: ["◀ Left","Right ▶","Brake","Turbo"][index]
                                color: pad.pressed ? "#091126" : "#FFFFFF"
                                font.pixelSize: 20; font.bold: true
                            }
                            TapHandler {
                                id: pad
                                gesturePolicy: TapHandler.ReleaseWithinBounds
                                onPressedChanged: if (studio.drive) studio.drive[modelData] = pressed
                            }
                        }
                    }
                }

                // Floating 360° Camera Presets Overlay
                Row {
                    visible: !studio.drive
                    anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 10; spacing: 6
                    Repeater {
                        model: [
                            { k: "spin",  l: studio.autoSpin ? "🔄 Spinning" : "⏸ Spin" },
                            { k: "hero",  l: "3/4 Hero" }, { k: "front", l: "Front" },
                            { k: "side",  l: "Side" }, { k: "rear", l: "Rear" }, { k: "top", l: "Top" }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            height: 38; width: camLbl.implicitWidth + 26; radius: 19
                            color: Qt.rgba(0.04, 0.07, 0.16, 0.80); border.width: 1.2; border.color: "#7DD3FC"
                            Text { id: camLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                            KidsTapFeedback {
                                onTapped: {
                                    if (modelData.k === "spin") { studio.autoSpin = !studio.autoSpin; return }
                                    studio.autoSpin = false
                                    if (modelData.k === "hero") { studio.yaw = -0.62; studio.pitch = 0.24 }
                                    else if (modelData.k === "front") { studio.yaw = -Math.PI * 0.5; studio.pitch = 0.16 }
                                    else if (modelData.k === "side") { studio.yaw = 0.0; studio.pitch = 0.14 }
                                    else if (modelData.k === "rear") { studio.yaw = Math.PI * 0.5; studio.pitch = 0.18 }
                                    else if (modelData.k === "top") { studio.yaw = -0.55; studio.pitch = 0.72 }
                                    hyperCanvas.requestPaint()
                                }
                            }
                        }
                    }
                }

                // Bottom-left Model Badge
                Rectangle {
                    visible: !studio.drive
                    anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.margins: 12
                    height: 32; width: modTag.implicitWidth + 24; radius: 16
                    color: Qt.rgba(0.04, 0.07, 0.16, 0.82); border.width: 1.5; border.color: "#FACC15"
                    Text {
                        id: modTag; anchors.centerIn: parent
                        text: studio.carModel === "bugatti" ? "💎 BUGATTI CHIRON W16 · Drag to spin 360°!"
                            : studio.carModel === "lambo" ? "⚡ LAMBORGHINI AVENTADOR · Drag to spin 360°!"
                            : studio.carModel === "ferrari" ? "🏎️ FERRARI CYBER GT · Drag to spin 360°!"
                            : studio.carModel === "monster" ? "🛻 MEGA MONSTER TRUCK · Drag to spin 360°!"
                            : "🛸 HYPER BAT-JET · Drag to spin 360°!"
                        color: "#FEF08A"; font.pixelSize: 12; font.bold: true
                    }
                }
            }
        }
    }
}
