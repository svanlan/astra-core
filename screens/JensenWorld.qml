import QtQuick
import QtCore as Core
import QtMultimedia
import "../astra_core/kids_web/jw_levels.js" as Levels
import "../astra_core/kids_web/jw_engine.js" as Engine
import "../astra_core/kids_web/jw_input.js" as Input
import "../astra_core/kids_web/jw_save.js" as Saves
import "../astra_core/kids_web/jw_view.js" as View
import "../astra_core/kids_web/jw_font.js" as Font
import "../astra_core/kids_web/jw_art.js" as Art

FocusScope {
    id: root
    signal leave()
    focus: true
    property var session: null
    property var game
    property int song: -1
    Core.Settings {
        id: progress
        category: "JensensWorld"
        property string data: ""
    }
    Instantiator {
        id: sounds
        model: ["gem", "jump", "bounce", "hurt", "flag", "win", "0", "1", "2"]
        delegate: SoundEffect {
            required property string modelData
            property bool music: modelData.length === 1
            source: "../astra_core/kids_web/jw_" + modelData + ".wav"
            loops: music ? SoundEffect.Infinite : 1
            onStatusChanged: {
                if (status === SoundEffect.Ready && music && root.song === Number(modelData))
                    play()
            }
        }
    }
    function play(name) {
        for (let i = 0; i < sounds.count; i++) {
            const cue = sounds.objectAt(i)
            if (cue && cue.modelData === name) cue.play()
        }
    }
    onSongChanged: {
        for (let i = 0; i < sounds.count; i++) {
            const cue = sounds.objectAt(i)
            if (cue && cue.music) cue.stop()
        }
        if (song >= 0) play(String(song))
    }
    Component.onCompleted: {
        game = Engine.jensenGame(Levels.jensenWorlds(), Levels.buildJensenStage,
            Saves.jensenSave, Input.jensenInput, {
                read: () => session ? JSON.stringify(session.data.records) : progress.data,
                write: value => { if(session)session.save(0,1,0,value); else { progress.data = value; progress.sync() } },
                music: number => root.song = number,
                sound: name => root.play(name),
                exit: () => root.leave()
            })
        forceActiveFocus()
    }
    onVisibleChanged: {
        if (!visible && game) game.blur()
        if (visible) forceActiveFocus()
    }
    Connections {
        target: Qt.application
        function onStateChanged() {
            if (Qt.application.state !== Qt.ApplicationActive && root.game) root.game.blur()
        }
    }
    function key(event, down) {
        const names = {}
        names[Qt.Key_Left] = "ArrowLeft"
        names[Qt.Key_Right] = "ArrowRight"
        names[Qt.Key_Up] = "ArrowUp"
        names[Qt.Key_Escape] = "Escape"
        names[Qt.Key_Return] = "Enter"
        const name = names[event.key] || event.text.toLowerCase()
        if (game && !event.isAutoRepeat) event.accepted = game.input.key(name, down, false)
    }
    Keys.onPressed: event => key(event, true)
    Keys.onReleased: event => key(event, false)

    Rectangle { anchors.fill: parent; color: "#100f28" }
    Canvas {
        id: surface
        width: 384
        height: 216
        anchors.centerIn: parent
        scale: Math.min(root.width / width, root.height / height)
        smooth: false
        property var render
        FrameAnimation {
            running: root.visible && Qt.application.state === Qt.ApplicationActive
            onTriggered: surface.requestPaint()
        }
        onPaint: {
            if (!root.game) return
            if (!render) render = View.jensenView(getContext("2d"), Art.jensenArt(), Font.jensenFont)
            root.game.advance(Date.now())
            render(root.game)
        }
        MultiPointTouchArea {
            anchors.fill: parent
            maximumTouchPoints: 5
            mouseEnabled: true
            function send(points, drag) {
                for (const p of points)
                    root.game.input.touch(p.pointId, p.x, p.y, root.game.mode, drag)
            }
            function release(points) {
                for (const p of points) root.game.input.release(p.pointId)
            }
            onPressed: points => send(points, false)
            onUpdated: points => send(points, true)
            onReleased: points => release(points)
            onCanceled: points => release(points)
        }
    }
}
