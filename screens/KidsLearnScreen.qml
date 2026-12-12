import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: learn
    required property var core
    required property var voice
    property string activeActivity: "hub" // hub | abc | math | shapes | words
    property int totalStars: 0
    signal backRequested()

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.90)
    border.width: 1.8
    border.color: Qt.rgba(0.28, 0.85, 0.50, 0.55)

    onVisibleChanged: if (!visible && core && core.stopKidsSpeech) core.stopKidsSpeech()

    function speak(text) {
        if (!text) return
        if (core && core.speakKids) core.speakKids(text)
        else if (voice && voice.speakResponse) voice.speakResponse(text)
    }

    // ==================== 1. LEARN HUB ====================
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 18
        visible: learn.activeActivity === "hub"
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            Text { text: "📚  ASTRA-KIDS LEARN STUDIO"; color: "#86EFAC"; font.family: Theme.display; font.pixelSize: 24; font.letterSpacing: 1.6; font.bold: true }
            Item { Layout.fillWidth: true }
            Rectangle {
                implicitHeight: 38; implicitWidth: 138; radius: 19
                color: Qt.rgba(0.98, 0.80, 0.08, 0.24); border.width: 1.5; border.color: "#FDE047"
                Text { anchors.centerIn: parent; text: "★ " + learn.totalStars + " Stars"; color: "#FEF08A"; font.bold: true; font.pixelSize: 15 }
            }
        }

        GridLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            columns: 2; rowSpacing: 16; columnSpacing: 16

            Repeater {
                model: [
                    { key: "abc",    icon: "🔤", title: "ABC Phonics Studio", sub: "Tap A–Z to hear letters, sounds & cool words!", c1: "#22C55E", c2: "#15803D", rim: "#86EFAC" },
                    { key: "math",   icon: "🔢", title: "Rocket Counting & Math", sub: "Count glowing stars & solve picture puzzles!", c1: "#3B82F6", c2: "#1D4ED8", rim: "#93C5FD" },
                    { key: "shapes", icon: "🔷", title: "Shape & Pattern Quest", sub: "Match bright shapes & complete fun patterns!", c1: "#A855F7", c2: "#6B21A8", rim: "#E9D5FF" },
                    { key: "words",  icon: "🧩", title: "Mini Word Builder", sub: "Tap giant letters to spell fun words!", c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" }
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
                        anchors.centerIn: parent; width: parent.width - 32; spacing: 6
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 52 }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.title; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true }
                        Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: modelData.sub; color: Qt.rgba(1, 1, 1, 0.92); font.pixelSize: 14; wrapMode: Text.WordWrap }
                    }
                    KidsTapFeedback {
                        pressedScale: 0.93
                        onTapped: {
                            learn.activeActivity = modelData.key
                            if (modelData.key === "math") mathAct.nextQuestion()
                            else if (modelData.key === "shapes") shapeAct.nextQuestion()
                            else if (modelData.key === "words") wordAct.loadWord(wordAct.wordIdx)
                        }
                    }
                }
            }
        }
    }

    // ==================== 2. ABC PHONICS STUDIO ====================
    Item {
        id: abcAct
        anchors.fill: parent; anchors.margins: 14
        visible: learn.activeActivity === "abc"
        property int selectedIdx: 11 // L for Lamborghini!
        readonly property var alphabet: [
            { l: "A", w: "Astronaut", ph: "ah", c: "#EF4444" },
            { l: "B", w: "Bear",      ph: "buh", c: "#F97316" },
            { l: "C", w: "Car",       ph: "kuh", c: "#F59E0B" },
            { l: "D", w: "Dinosaur",  ph: "duh", c: "#84CC16" },
            { l: "E", w: "Elephant",  ph: "eh",  c: "#22C55E" },
            { l: "F", w: "Firetruck", ph: "fuh", c: "#10B981" },
            { l: "G", w: "Galaxy",    ph: "guh", c: "#06B6D4" },
            { l: "H", w: "Helicopter",ph: "huh", c: "#0EA5E9" },
            { l: "I", w: "Igloo",     ph: "ih",  c: "#3B82F6" },
            { l: "J", w: "Jensen",    ph: "juh", c: "#6366F1" },
            { l: "K", w: "Kite",      ph: "kuh", c: "#8B5CF6" },
            { l: "L", w: "Lamborghini", ph: "luh", c: "#EAB308" },
            { l: "M", w: "Moon",      ph: "muh", c: "#A855F7" },
            { l: "N", w: "Neptune",   ph: "nuh", c: "#D946EF" },
            { l: "O", w: "Octopus",   ph: "ah",  c: "#EC4899" },
            { l: "P", w: "Planet",    ph: "puh", c: "#F43F5E" },
            { l: "Q", w: "Queen",     ph: "kwuh",c: "#FB7185" },
            { l: "R", w: "Rocket",    ph: "ruh", c: "#EF4444" },
            { l: "S", w: "Star",      ph: "sss", c: "#F59E0B" },
            { l: "T", w: "T-Rex",     ph: "tuh", c: "#22C55E" },
            { l: "U", w: "Universe",  ph: "yoo", c: "#06B6D4" },
            { l: "V", w: "Volcano",   ph: "vuh", c: "#F97316" },
            { l: "W", w: "Whale",     ph: "wuh", c: "#3B82F6" },
            { l: "X", w: "X-Ray",     ph: "eks", c: "#8B5CF6" },
            { l: "Y", w: "Yellow",    ph: "yuh", c: "#EAB308" },
            { l: "Z", w: "Zebra",     ph: "zzz", c: "#EC4899" }
        ]
        readonly property var cur: alphabet[selectedIdx]

        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "← All Learn"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: learn.activeActivity = "hub" }
                }
                Text { text: "🔤 ABC PHONICS STUDIO"; color: "#86EFAC"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 42; implicitWidth: 158; radius: 21; color: "#22C55E"; border.width: 1.5; border.color: "#86EFAC"
                    Text { anchors.centerIn: parent; text: "🔊 Say It Aloud"; color: "#06101F"; font.bold: true; font.pixelSize: 15 }
                    KidsTapFeedback { onTapped: learn.speak(abcAct.cur.l + " is for " + abcAct.cur.w + "!") }
                }
            }

            // Big Spotlight Banner for Selected Letter
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 112; radius: 22
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: abcAct.cur.c }
                    GradientStop { position: 1.0; color: Qt.darker(abcAct.cur.c, 1.7) }
                }
                border.width: 2.5; border.color: "#FFFFFF"
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 28; anchors.rightMargin: 28; spacing: 22
                    Text { text: abcAct.cur.l + abcAct.cur.l.toLowerCase(); color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 64; font.bold: true }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { text: abcAct.cur.l + " is for " + abcAct.cur.w + "!"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 32; font.bold: true }
                        Text { text: "Sound: \"" + abcAct.cur.ph + "\"  ·  Tap any letter below to hear ASTRA!"; color: "#FEF9C3"; font.pixelSize: 15; font.bold: true }
                    }
                }
                KidsTapFeedback { onTapped: learn.speak(abcAct.cur.l + " says " + abcAct.cur.ph + ". " + abcAct.cur.l + " is for " + abcAct.cur.w + "!") }
            }

            // 26 Giant Colorful Letter Tiles
            GridLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                columns: 9; rowSpacing: 8; columnSpacing: 8
                Repeater {
                    model: abcAct.alphabet
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        readonly property bool sel: abcAct.selectedIdx === index
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 16
                        color: sel ? modelData.c : Qt.rgba(0.12, 0.17, 0.34, 0.90)
                        border.width: sel ? 3 : 1.5; border.color: sel ? "#FFFFFF" : modelData.c
                        ColumnLayout {
                            anchors.centerIn: parent; spacing: 0
                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.l; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 28; font.bold: true }
                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.w; color: sel ? "#FEF9C3" : "#A9C4E4"; font.pixelSize: 10; elide: Text.ElideRight }
                        }
                        KidsTapFeedback {
                            onTapped: {
                                abcAct.selectedIdx = index
                                learn.totalStars++
                                learn.speak(modelData.l + " is for " + modelData.w + "!")
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 3. ROCKET COUNTING & VISUAL MATH ====================
    Item {
        id: mathAct
        anchors.fill: parent; anchors.margins: 14
        visible: learn.activeActivity === "math"
        property int leftCount: 3
        property int rightCount: 2
        property int answer: 5
        property var choices: [4, 5, 6]
        property string feedback: "Count the glowing stars and tap the right number!"
        property bool solved: false

        function nextQuestion() {
            solved = false
            leftCount = 1 + Math.floor(Math.random() * 5)
            rightCount = 1 + Math.floor(Math.random() * 4)
            answer = leftCount + rightCount
            const opts = [answer]
            while (opts.length < 3) {
                const cand = Math.max(1, answer + (Math.floor(Math.random() * 5) - 2))
                if (opts.indexOf(cand) < 0) opts.push(cand)
            }
            opts.sort((a, b) => a - b)
            choices = opts
            feedback = "How many stars is " + leftCount + " + " + rightCount + "?"
            mathCanvas.requestPaint()
        }

        function pickAnswer(val) {
            if (val === answer) {
                solved = true
                learn.totalStars += 2
                feedback = "★ YES! " + leftCount + " + " + rightCount + " = " + answer + "! Awesome job!"
                learn.speak("Awesome job! " + leftCount + " plus " + rightCount + " equals " + answer + "!")
                nextMathTimer.restart()
            } else {
                feedback = "Almost! Try counting the stars one more time!"
                learn.speak("Almost! Try counting them again!")
            }
        }
        Timer { id: nextMathTimer; interval: 1600; onTriggered: mathAct.nextQuestion() }

        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#93C5FD"
                    Text { anchors.centerIn: parent; text: "← All Learn"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: learn.activeActivity = "hub" }
                }
                Text { text: "🔢 ROCKET COUNTING & MATH"; color: "#93C5FD"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { text: "★ " + learn.totalStars + " Stars"; color: "#FDE047"; font.pixelSize: 18; font.bold: true }
            }

            // Visual Star Groups Canvas (pure vector stars!)
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                color: "#091026"; border.width: 2; border.color: mathAct.solved ? "#4ADE80" : "#60A5FA"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 10
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: mathAct.feedback
                        color: mathAct.solved ? "#4ADE80" : "#FDE68A"
                        font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Canvas {
                        id: mathCanvas
                        Layout.fillWidth: true; Layout.fillHeight: true
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.clearRect(0, 0, width, height)
                            function drawGroup(count, startX, endX, col) {
                                const span = endX - startX
                                for (let i = 0; i < count; i++) {
                                    const x = startX + ((i + 0.5) / count) * span
                                    const y = height * 0.5
                                    ctx.save(); ctx.translate(x, y)
                                    ctx.beginPath()
                                    for (let p = 0; p < 10; p++) {
                                        const r = (p % 2 === 0) ? 30 : 14
                                        const a = (p * Math.PI / 5) - Math.PI / 2
                                        if (p === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r)
                                        else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r)
                                    }
                                    ctx.closePath(); ctx.fillStyle = col; ctx.fill(); ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2; ctx.stroke()
                                    ctx.restore()
                                }
                            }
                            drawGroup(mathAct.leftCount, width * 0.04, width * 0.43, "#FACC15")
                            ctx.fillStyle = "#93C5FD"; ctx.font = "bold 52px sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"
                            ctx.fillText("+", width * 0.50, height * 0.50)
                            drawGroup(mathAct.rightCount, width * 0.57, width * 0.96, "#38BDF8")
                        }
                    }
                }
            }

            // 3 Giant Answer Buttons
            RowLayout {
                Layout.fillWidth: true; Layout.preferredHeight: 96; spacing: 18
                Repeater {
                    model: mathAct.choices
                    delegate: Rectangle {
                        required property int modelData
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: (mathAct.solved && modelData === mathAct.answer) ? "#22C55E" : "#3B82F6" }
                            GradientStop { position: 1.0; color: (mathAct.solved && modelData === mathAct.answer) ? "#15803D" : "#1D4ED8" }
                        }
                        border.width: 2.5; border.color: "#BFDBFE"
                        Text { anchors.centerIn: parent; text: String(modelData); color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 44; font.bold: true }
                        KidsTapFeedback { onTapped: mathAct.pickAnswer(modelData) }
                    }
                }
            }
        }
    }

    // ==================== 4. SHAPE & PATTERN QUEST ====================
    Item {
        id: shapeAct
        anchors.fill: parent; anchors.margins: 14
        visible: learn.activeActivity === "shapes"
        readonly property var allShapes: [
            { key: "circle",   name: "Circle",   col: "#38BDF8" },
            { key: "triangle", name: "Triangle", col: "#4ADE80" },
            { key: "square",   name: "Square",   col: "#FACC15" },
            { key: "star",     name: "Star",     col: "#F472B6" },
            { key: "diamond",  name: "Diamond",  col: "#A78BFA" },
            { key: "hexagon",  name: "Hexagon",  col: "#FB923C" }
        ]
        property int targetIdx: 3
        property string promptText: "Tap the Star!"

        function nextQuestion() {
            targetIdx = Math.floor(Math.random() * allShapes.length)
            promptText = "Find and tap the " + allShapes[targetIdx].name + "!"
        }

        function drawShape(ctx, key, cx, cy, r, col) {
            ctx.save(); ctx.translate(cx, cy); ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 3
            ctx.beginPath()
            if (key === "circle") { ctx.arc(0, 0, r, 0, Math.PI * 2) }
            else if (key === "square") { ctx.rect(-r * 0.82, -r * 0.82, r * 1.64, r * 1.64) }
            else if (key === "triangle") { ctx.moveTo(0, -r); ctx.lineTo(r, r * 0.82); ctx.lineTo(-r, r * 0.82); ctx.closePath() }
            else if (key === "diamond") { ctx.moveTo(0, -r); ctx.lineTo(r * 0.82, 0); ctx.lineTo(0, r); ctx.lineTo(-r * 0.82, 0); ctx.closePath() }
            else if (key === "hexagon") {
                for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; if (i === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r) }
                ctx.closePath()
            } else {
                for (let i = 0; i < 10; i++) { const rad = (i % 2 === 0) ? r : r * 0.46; const a = i * Math.PI / 5 - Math.PI / 2; if (i === 0) ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad); else ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad) }
                ctx.closePath()
            }
            ctx.fill(); ctx.stroke(); ctx.restore()
        }

        Timer { id: nextShapeTimer; interval: 1300; onTriggered: shapeAct.nextQuestion() }

        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#E9D5FF"
                    Text { anchors.centerIn: parent; text: "← All Learn"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: learn.activeActivity = "hub" }
                }
                Text { text: "🔷 SHAPE QUEST"; color: "#E9D5FF"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Text { text: shapeAct.promptText; color: "#FDE047"; font.family: Theme.display; font.pixelSize: 24; font.bold: true }
                Item { Layout.fillWidth: true }
            }

            GridLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                columns: 3; rowSpacing: 14; columnSpacing: 14
                Repeater {
                    model: shapeAct.allShapes
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                        color: Qt.rgba(0.10, 0.15, 0.30, 0.90); border.width: 2; border.color: modelData.col
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 12; spacing: 4
                            Canvas {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                onPaint: {
                                    const ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    shapeAct.drawShape(ctx, modelData.key, width / 2, height / 2, Math.min(width, height) * 0.38, modelData.col)
                                }
                            }
                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.name; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 20; font.bold: true }
                        }
                        KidsTapFeedback {
                            onTapped: {
                                if (index === shapeAct.targetIdx) {
                                    learn.totalStars += 2
                                    shapeAct.promptText = "★ YES! That's the " + modelData.name + "!"
                                    learn.speak("Great job! That is the " + modelData.name + "!")
                                    nextShapeTimer.restart()
                                } else {
                                    shapeAct.promptText = "That's a " + modelData.name + "! Try finding the " + shapeAct.allShapes[shapeAct.targetIdx].name + "!"
                                    learn.speak("That is a " + modelData.name + ". Can you find the " + shapeAct.allShapes[shapeAct.targetIdx].name + "?")
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 5. MINI WORD BUILDER ====================
    Item {
        id: wordAct
        anchors.fill: parent; anchors.margins: 14
        visible: learn.activeActivity === "words"
        readonly property var wordList: [
            { word: "CAR",  hint: "🏎️", clue: "Zooms super fast on the road!" },
            { word: "SUN",  hint: "☀️", clue: "Shines bright in the daytime sky!" },
            { word: "STAR", hint: "⭐", clue: "Twinkles high in space at night!" },
            { word: "MOON", hint: "🌙", clue: "Glows peacefully at bedtime!" },
            { word: "DOG",  hint: "🐶", clue: "A friendly pet that loves to bark!" },
            { word: "FISH", hint: "🐟", clue: "Swims happily in the ocean!" }
        ]
        property int wordIdx: 0
        property string built: ""
        property var letterPool: []

        function loadWord(idx) {
            wordIdx = idx % wordList.length
            built = ""
            const chars = wordList[wordIdx].word.split("")
            for (let i = chars.length - 1; i > 0; i--) {
                const j = Math.floor(Math.random() * (i + 1))
                const t = chars[i]; chars[i] = chars[j]; chars[j] = t
            }
            letterPool = chars
        }

        function tapLetter(ch) {
            const target = wordList[wordIdx].word
            if (built.length >= target.length) return
            const expected = target.charAt(built.length)
            if (ch === expected) {
                built = built + ch
                if (built === target) {
                    learn.totalStars += 3
                    learn.speak("You spelled " + target + "! Awesome!")
                    nextWordTimer.restart()
                }
            } else {
                learn.speak("Try the letter " + expected + "!")
            }
        }
        Timer { id: nextWordTimer; interval: 1500; onTriggered: wordAct.loadWord(wordAct.wordIdx + 1) }

        ColumnLayout {
            anchors.fill: parent; spacing: 14
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    implicitHeight: 42; implicitWidth: 148; radius: 21
                    color: Qt.rgba(1, 1, 1, 0.14); border.width: 1.5; border.color: "#FDE68A"
                    Text { anchors.centerIn: parent; text: "← All Learn"; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                    KidsTapFeedback { onTapped: learn.activeActivity = "hub" }
                }
                Text { text: "🧩 MINI WORD BUILDER"; color: "#FDE68A"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitHeight: 40; implicitWidth: 128; radius: 20; color: "#F59E0B"
                    Text { anchors.centerIn: parent; text: "Next Word →"; color: "#111827"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback { onTapped: wordAct.loadWord(wordAct.wordIdx + 1) }
                }
            }

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 22
                color: "#0A1228"; border.width: 2; border.color: "#FDE68A"
                ColumnLayout {
                    anchors.centerIn: parent; spacing: 16
                    Text { Layout.alignment: Qt.AlignHCenter; text: wordAct.wordList[wordAct.wordIdx].hint; font.pixelSize: 78 }
                    Text { Layout.alignment: Qt.AlignHCenter; text: wordAct.wordList[wordAct.wordIdx].clue; color: "#BFD6F6"; font.pixelSize: 18 }

                    // Target Letter Slots
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter; spacing: 14
                        Repeater {
                            model: wordAct.wordList[wordAct.wordIdx].word.length
                            delegate: Rectangle {
                                required property int index
                                readonly property bool filled: index < wordAct.built.length
                                width: 82; height: 86; radius: 18
                                color: filled ? "#22C55E" : Qt.rgba(1, 1, 1, 0.08)
                                border.width: 2.5; border.color: filled ? "#86EFAC" : "#FDE047"
                                Text {
                                    anchors.centerIn: parent
                                    text: filled ? wordAct.built.charAt(index) : "_"
                                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 44; font.bold: true
                                }
                            }
                        }
                    }

                    // Giant Tappable Letter Tiles
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter; spacing: 16
                        Repeater {
                            model: wordAct.letterPool
                            delegate: Rectangle {
                                required property string modelData
                                width: 88; height: 88; radius: 22
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: "#F59E0B" }
                                    GradientStop { position: 1.0; color: "#B45309" }
                                }
                                border.width: 2.5; border.color: "#FEF08A"
                                Text { anchors.centerIn: parent; text: modelData; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 44; font.bold: true }
                                KidsTapFeedback { onTapped: wordAct.tapLetter(modelData) }
                            }
                        }
                    }
                }
            }
        }
    }
}
