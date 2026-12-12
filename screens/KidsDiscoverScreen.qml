import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: discover
    required property var core
    required property var voice
    property string activeWorld: "hub" // hub | solar | nasa | dinos | animals
    property var zoomPhoto: null
    signal backRequested()

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 1.8
    border.color: Qt.rgba(0.18, 0.85, 0.78, 0.55)

    onVisibleChanged: if (!visible && core && core.stopKidsSpeech) core.stopKidsSpeech()

    function speak(text) {
        if (!text) return
        if (core && core.speakKids) core.speakKids(text)
        else if (voice && voice.speakResponse) voice.speakResponse(text)
    }

    // ==================== 1. DISCOVER HUB ====================
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 18
        visible: discover.activeWorld === "hub"
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text { text: "🌍  ASTRA-KIDS DISCOVER DECK"; color: "#99F6E4"; font.family: Theme.display; font.pixelSize: 24; font.letterSpacing: 1.6; font.bold: true }
            Item { Layout.fillWidth: true }
            Text { text: "Explore space, dinosaurs & wild animals!"; color: "#A9C4E4"; font.pixelSize: 15 }
        }

        GridLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            columns: 2; rowSpacing: 16; columnSpacing: 16

            Repeater {
                model: [
                    { key: "solar",   icon: "🪐", title: "Living Solar System", sub: "Watch planets orbit & tap any world for cool space facts!", c1: "#3B82F6", c2: "#1E1B4B", rim: "#93C5FD" },
                    { key: "nasa",    icon: "🔭", title: "Real Space Photos", sub: "Actual NASA telescope photos of nebulae, Mars & galaxies!", c1: "#6366F1", c2: "#312E81", rim: "#C7D2FE" },
                    { key: "dinos",   icon: "🦖", title: "Dinosaur Field Guide", sub: "Meet T-Rex, Triceratops & giant dinos with voice facts!", c1: "#16A34A", c2: "#14532D", rim: "#86EFAC" },
                    { key: "animals", icon: "🐋", title: "Amazing Animals", sub: "Fastest cheetahs, giant blue whales & deep-sea wonders!", c1: "#0D9488", c2: "#134E4A", rim: "#99F6E4" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: modelData.c1 }
                        GradientStop { position: 1.0; color: modelData.c2 }
                    }
                    border.width: 2.2; border.color: modelData.rim
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 4
                        height: parent.height * 0.40; radius: 18
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.24) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.0) }
                        }
                    }
                    ColumnLayout {
                        anchors.centerIn: parent; width: parent.width - 30; spacing: 6
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 52 }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.92); font.pixelSize: 14; wrapMode: Text.WordWrap }
                    }
                    KidsTapFeedback {
                        pressedScale: 0.93
                        onTapped: {
                            discover.activeWorld = modelData.key
                            if (modelData.key === "nasa" && discover.core && discover.core.refreshObservatory) {
                                discover.core.refreshObservatory()
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 2. LIVING SOLAR SYSTEM ====================
    Item {
        id: solarWorld
        anchors.fill: parent; anchors.margins: 14
        visible: discover.activeWorld === "solar"
        property int selectedPlanet: 5 // Saturn!
        property real orbitAngle: 0
        readonly property var planets: [
            { name: "Sun",     r: 28, dist: 0,    spd: 0,    col: "#FACC15", ring: false, fact: "The Sun is a giant glowing star! Over one million Earths could fit inside it!" },
            { name: "Mercury", r: 7,  dist: 0.14, spd: 2.4,  col: "#94A3B8", ring: false, fact: "Mercury is the closest planet to the Sun and zooms around it in just 88 days!" },
            { name: "Venus",   r: 10, dist: 0.23, spd: 1.7,  col: "#FDBA74", ring: false, fact: "Venus is the brightest planet in our night sky and is covered in thick golden clouds!" },
            { name: "Earth",   r: 11, dist: 0.33, spd: 1.25, col: "#38BDF8", ring: false, fact: "Earth is our home! It's the only known planet with oceans, trees, dinosaurs, and Lamborghinis!" },
            { name: "Mars",    r: 9,  dist: 0.43, spd: 0.95, col: "#EF4444", ring: false, fact: "Mars is the Red Planet! Real NASA robots called rovers drive around exploring Mars right now!" },
            { name: "Jupiter", r: 19, dist: 0.56, spd: 0.65, col: "#F59E0B", ring: false, fact: "Jupiter is the biggest planet of all! Its Giant Red Spot is a storm bigger than all of Earth!" },
            { name: "Saturn",  r: 16, dist: 0.70, spd: 0.48, col: "#FDE047", ring: true,  fact: "Saturn's sparkling rings are made of billions of floating chunks of ice and rock!" },
            { name: "Uranus",  r: 12, dist: 0.83, spd: 0.34, col: "#67E8F9", ring: false, fact: "Uranus is an icy blue giant that actually rolls around the Sun sideways like a ball!" },
            { name: "Neptune", r: 12, dist: 0.94, spd: 0.24, col: "#3B82F6", ring: false, fact: "Neptune is deep ocean blue and has the fastest supersonic winds in the entire solar system!" }
        ]
        readonly property var cur: planets[selectedPlanet]

        Timer {
            interval: 24; repeat: true
            running: solarWorld.visible && discover.visible && !AppearanceSettings.reducedMotion
            onTriggered: { solarWorld.orbitAngle += 0.015; solarCanvas.requestPaint() }
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 142; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "← Discover"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: discover.activeWorld = "hub" }
                }
                Text { text: "🪐 LIVING SOLAR SYSTEM"; color: "#93C5FD"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 158; radius: 21; color: "#38BDF8"
                    Text { anchors.centerIn: parent; text: "🔊 Read to Me"; color: "#06101F"; font.bold: true; font.pixelSize: 15 }
                    KidsTapFeedback { onTapped: discover.speak(solarWorld.cur.name + ". " + solarWorld.cur.fact) }
                }
            }

            // Orbiting Solar System Canvas
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 20; clip: true
                color: "#040715"; border.width: 2; border.color: "#3B82F6"
                Canvas {
                    id: solarCanvas
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d"); const w = width, h = height
                        ctx.fillStyle = "#040715"; ctx.fillRect(0, 0, w, h)
                        const cx = w * 0.5, cy = h * 0.5
                        const maxRx = w * 0.45, maxRy = h * 0.43
                        for (let i = 0; i < solarWorld.planets.length; i++) {
                            const p = solarWorld.planets[i]
                            if (p.dist > 0) {
                                ctx.strokeStyle = (i === solarWorld.selectedPlanet) ? "rgba(253, 224, 71, 0.65)" : "rgba(148, 163, 184, 0.22)"
                                ctx.lineWidth = (i === solarWorld.selectedPlanet) ? 2.5 : 1
                                ctx.beginPath(); ctx.ellipse(cx - maxRx * p.dist, cy - maxRy * p.dist, maxRx * p.dist * 2, maxRy * p.dist * 2); ctx.stroke()
                            }
                            const ang = solarWorld.orbitAngle * p.spd + i * 1.15
                            const px = p.dist === 0 ? cx : cx + Math.cos(ang) * maxRx * p.dist
                            const py = p.dist === 0 ? cy : cy + Math.sin(ang) * maxRy * p.dist
                            if (i === solarWorld.selectedPlanet) {
                                ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 3
                                ctx.beginPath(); ctx.arc(px, py, p.r + 8, 0, Math.PI * 2); ctx.stroke()
                            }
                            ctx.fillStyle = p.col
                            ctx.beginPath(); ctx.arc(px, py, p.r, 0, Math.PI * 2); ctx.fill()
                            if (p.ring) {
                                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3.5
                                ctx.beginPath(); ctx.ellipse(px - p.r * 1.9, py - p.r * 0.52, p.r * 3.8, p.r * 1.04); ctx.stroke()
                            }
                        }
                    }
                }
            }

            // Selected Planet Fact Banner + Planet Selector Pills
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 68; radius: 18
                color: Qt.rgba(0.10, 0.16, 0.34, 0.90); border.width: 1.5; border.color: solarWorld.cur.col
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 18; spacing: 14
                    Rectangle { width: 32; height: 32; radius: 16; color: solarWorld.cur.col; border.width: 2; border.color: "#FFFFFF" }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 1
                        Text { text: solarWorld.cur.name; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 20; font.bold: true }
                        Text { Layout.fillWidth: true; text: solarWorld.cur.fact; color: "#FFFFFF"; font.pixelSize: 14; elide: Text.ElideRight }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true; spacing: 6
                Repeater {
                    model: solarWorld.planets
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        readonly property bool sel: solarWorld.selectedPlanet === index
                        Layout.fillWidth: true; implicitHeight: 38; radius: 14
                        color: sel ? modelData.col : Qt.rgba(1, 1, 1, 0.10)
                        border.width: sel ? 2 : 1; border.color: sel ? "#FFFFFF" : modelData.col
                        Text { anchors.centerIn: parent; text: modelData.name; color: sel ? "#06101F" : "#FFFFFF"; font.pixelSize: 12; font.bold: true }
                        KidsTapFeedback {
                            onTapped: {
                                solarWorld.selectedPlanet = index
                                solarCanvas.requestPaint()
                                discover.speak(modelData.name + ". " + modelData.fact)
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 3. REAL NASA SPACE PHOTOS (OBSERVATORY) ====================
    Item {
        anchors.fill: parent; anchors.margins: 14
        visible: discover.activeWorld === "nasa"
        readonly property var obsItems: {
            const obs = (discover.core && discover.core.observatory) ? discover.core.observatory : ({})
            return obs.items || obs.observations || []
        }

        ColumnLayout {
            anchors.fill: parent; spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 142; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#C7D2FE"
                    Text { anchors.centerIn: parent; text: "← Discover"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: discover.activeWorld = "hub" }
                }
                Text { text: "🔭 REAL SPACE PHOTOS (NASA)"; color: "#C7D2FE"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 38; implicitWidth: 110; radius: 19; color: "#4F46E5"; border.width: 1.5; border.color: "#C7D2FE"
                    Text { anchors.centerIn: parent; text: "↻ Refresh"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                    KidsTapFeedback { onTapped: if (discover.core && discover.core.refreshObservatory) discover.core.refreshObservatory() }
                }
            }

            GridView {
                id: nasaGrid
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                readonly property int cols: Math.max(3, Math.floor(width / 250))
                cellWidth: Math.floor(width / cols); cellHeight: 215
                model: parent.parent.obsItems.slice(0, 24)
                delegate: Item {
                    required property var modelData
                    width: nasaGrid.cellWidth - 10; height: nasaGrid.cellHeight - 10
                    Rectangle {
                        anchors.fill: parent; radius: 18; clip: true; color: "#0D132B"; border.width: 1.6; border.color: "#818CF8"
                        Image {
                            anchors.fill: parent; anchors.margins: 2
                            source: modelData.image_url || modelData.url || ""
                            fillMode: Image.PreserveAspectCrop; asynchronous: true
                        }
                        Rectangle {
                            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 68
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.04, 0.12, 0.0) }
                                GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.12, 0.94) }
                            }
                            Text {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 10
                                text: modelData.title || "Space Photo"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 15; font.bold: true
                                wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                            }
                        }
                        KidsTapFeedback {
                            onTapped: {
                                discover.zoomPhoto = modelData
                                if (modelData.title) discover.speak(modelData.title)
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 4. DINOSAUR FIELD GUIDE & AMAZING ANIMALS ====================
    Item {
        id: deckWorld
        anchors.fill: parent; anchors.margins: 14
        visible: discover.activeWorld === "dinos" || discover.activeWorld === "animals"
        readonly property bool isDinos: discover.activeWorld === "dinos"
        readonly property var entries: isDinos ? [
            { icon: "🦖", name: "T-Rex",         tag: "MEAT EATER · 40 FT", c1: "#16A34A", c2: "#14532D", fact: "Tyrannosaurus Rex had teeth the size of bananas and a roar you could feel in the ground!" },
            { icon: "🦕", name: "Brachiosaurus", tag: "PLANT EATER · 85 FT", c1: "#0D9488", c2: "#134E4A", fact: "Brachiosaurus was as tall as a four-story building so it could munch leaves from the tallest treetops!" },
            { icon: "🛡️", name: "Triceratops",   tag: "3 HORNS · 30 FT",    c1: "#CA8A04", c2: "#713F12", fact: "Triceratops had three giant horns and a huge bony shield around its neck to protect itself from T-Rex!" },
            { icon: "🌿", name: "Stegosaurus",   tag: "SPIKY TAIL · 30 FT", c1: "#2563EB", c2: "#1E3A8A", fact: "Stegosaurus had giant armor plates along its back and four sharp spikes on its tail!" },
            { icon: "⚡", name: "Velociraptor",  tag: "SUPER FAST · 6 FT",  c1: "#DC2626", c2: "#7F1D1D", fact: "Velociraptor was covered in feathers, super smart, and could sprint faster than a bicycle!" },
            { icon: "🦅", name: "Pteranodon",    tag: "SKY GLIDER · 20 FT", c1: "#7C3AED", c2: "#4C1D95", fact: "Pteranodon soared high over dinosaur oceans with wings wider than a school bus!" }
        ] : [
            { icon: "🐆", name: "Cheetah",      tag: "70 MPH · FASTEST!", c1: "#F59E0B", c2: "#92400E", fact: "A cheetah is the fastest land animal on Earth! It accelerates as fast as a real Lamborghini!" },
            { icon: "🐋", name: "Blue Whale",   tag: "100 FT · BIGGEST!", c1: "#0284C7", c2: "#0C4A6E", fact: "The Blue Whale is the largest animal to ever live on Earth — even bigger than any dinosaur!" },
            { icon: "🦈", name: "Great White",  tag: "OCEAN HUNTER",      c1: "#475569", c2: "#1E293B", fact: "Great White Sharks can smell a tiny drop of food from miles away and grow thousands of teeth!" },
            { icon: "🐙", name: "Giant Octopus",tag: "3 HEARTS · 8 ARMS", c1: "#EC4899", c2: "#831843", fact: "An octopus has three hearts, blue blood, and can change its skin color in one second to hide!" },
            { icon: "🦅", name: "Bald Eagle",   tag: "SUPER VISION",      c1: "#854D0E", c2: "#422006", fact: "A Bald Eagle can spot a tiny fish swimming in a river from over two miles up in the clouds!" },
            { icon: "🦁", name: "African Lion", tag: "KING OF SAVANNA",   c1: "#EA580C", c2: "#7C2D12", fact: "A lion's mighty roar is so loud that you can hear it from five miles away!" }
        ]

        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 142; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "← Discover"; color: "#FFFFFF"; font.pixelSize: 14; font.bold: true }
                    KidsTapFeedback { onTapped: discover.activeWorld = "hub" }
                }
                Text {
                    text: deckWorld.isDinos ? "🦖 DINOSAUR FIELD GUIDE" : "🐋 AMAZING ANIMALS"
                    color: deckWorld.isDinos ? "#86EFAC" : "#99F6E4"
                    font.family: Theme.display; font.pixelSize: 22; font.bold: true
                }
                Item { Layout.fillWidth: true }
                Text { text: "Tap any card to hear ASTRA read the fun fact!"; color: "#FDE68A"; font.pixelSize: 14; font.bold: true }
            }

            GridLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                columns: 3; rowSpacing: 14; columnSpacing: 14
                Repeater {
                    model: deckWorld.entries
                    delegate: Rectangle {
                        required property var modelData
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: modelData.c1 }
                            GradientStop { position: 1.0; color: modelData.c2 }
                        }
                        border.width: 2; border.color: Qt.rgba(1, 1, 1, 0.50)
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 14; spacing: 6
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: modelData.icon; font.pixelSize: 42 }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 1
                                    Text { text: modelData.name; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 21; font.bold: true }
                                    Text { text: modelData.tag; color: "#FEF08A"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                                }
                                Text { text: "🔊"; font.pixelSize: 22 }
                            }
                            Text {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                text: modelData.fact; color: "#FFFFFF"; font.pixelSize: 14; wrapMode: Text.WordWrap
                            }
                        }
                        KidsTapFeedback {
                            pressedScale: 0.94
                            onTapped: discover.speak(modelData.name + "! " + modelData.fact)
                        }
                    }
                }
            }
        }
    }

    // Full-screen Space Photo Viewer
    Rectangle {
        anchors.fill: parent; visible: Boolean(discover.zoomPhoto); radius: 24
        color: Qt.rgba(0.02, 0.04, 0.12, 0.96); z: 20
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 18; spacing: 10
            RowLayout {
                Layout.fillWidth: true
                Text { text: discover.zoomPhoto ? (discover.zoomPhoto.title || "Space Photo") : ""; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 112; radius: 20; color: "#3B82F6"
                    Text { anchors.centerIn: parent; text: "✕ Close"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: discover.zoomPhoto = null }
                }
            }
            Image {
                Layout.fillWidth: true; Layout.fillHeight: true; fillMode: Image.PreserveAspectFit
                source: discover.zoomPhoto ? (discover.zoomPhoto.image_url || discover.zoomPhoto.url || "") : ""
            }
        }
    }
}
