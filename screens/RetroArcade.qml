import QtQuick
import QtMultimedia
import "../astra_core/kids_web/retro.js" as Retro
import "../astra_core/kids_web/jw_font.js" as Font
import "../astra_core/kids_web/jw_art.js" as Art

FocusScope {
    id: root
    required property string cabinet
    required property var session
    property var game
    signal leave()
    focus: true
    SoundEffect {
        id: music
        source: "../astra_core/kids_web/jw_" + (Retro.retroList().findIndex(r => r[0] === root.cabinet) % 3) + ".wav"
        loops: SoundEffect.Infinite
        volume: 0.66
    }
    Instantiator {
        id: cues
        model: ["jump", "gem", "bounce", "hurt", "win"]
        delegate: SoundEffect {
            required property string modelData
            source: "../astra_core/kids_web/jw_" + modelData + ".wav"
        }
    }
    function start() {
        const save = session
        game = Retro.retroGame(cabinet, Art.jensenArt(), Font.jensenFont, {
            sound: name => {
                for (let i=0; i<cues.count; i++) {
                    const cue=cues.objectAt(i)
                    if (cue && cue.modelData===name) cue.play()
                }
            },
            music: on => { if(on) music.play(); else music.stop() },
            best: () => save.data.score, save: save.save, exit: () => root.leave()
        },save.data.stage)
        forceActiveFocus()
    }
    Component.onCompleted: start()
    onVisibleChanged: if (!visible && game) game.blur()
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (Qt.application.state !== Qt.ApplicationActive && root.game) root.game.blur()
        }
    }
    function input(e,down) {
        let k=Retro.retroKeys(e.text.toLowerCase())
        if(e.key===Qt.Key_Left) k="l"
        if(e.key===Qt.Key_Right) k="r"
        if(e.key===Qt.Key_Up || e.key===Qt.Key_Return || e.key===Qt.Key_Select) k="a"
        if(e.key===Qt.Key_Down) k="b"
        if(e.key===Qt.Key_Escape || e.key===Qt.Key_Back) k="exit"
        if(k && game) {
            e.accepted=true
            if(!e.isAutoRepeat) game.press(k,down)
        }
    }
    Keys.onPressed: e => input(e,true)
    Keys.onReleased: e => input(e,false)
    Rectangle { anchors.fill: parent; color: "#100e28" }
    Canvas {
        id: canvas
        width: 384; height: 216
        anchors.centerIn: parent
        scale: Math.min(root.width/384,root.height/216)
        smooth: false
        FrameAnimation { running: root.visible && Qt.application.state === Qt.ApplicationActive; onTriggered: canvas.requestPaint() }
        onPaint: if (root.game) root.game.paint(getContext("2d"),Date.now(),false)
        MultiPointTouchArea {
            anchors.fill: parent
            maximumTouchPoints: 5
            function updateKeys(points, phase) {
                for (const p of points) root.game.touch(p.pointId,p.x,p.y,phase)
            }
            onPressed: points => updateKeys(points,"press")
            onUpdated: points => updateKeys(points,"move")
            onReleased: points => updateKeys(points,"release")
            onCanceled: points => updateKeys(points,"release")
        }
    }
}
