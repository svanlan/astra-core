pragma Singleton
import QtQuick
import QtCore as Core
import Astra
QtObject {
    id: clock
    property alias clock24h: generalSettings.clock24h
    property alias alertsEnabled: clockSettings.alertsEnabled
    property alias snoozeMinutes: clockSettings.snoozeMinutes
    property alias stopwatchRunning: clockSettings.stopwatchRunning
    property alias stopwatchBase: clockSettings.stopwatchBase
    property alias stopwatchTick: clockSettings.stopwatchTick
    property alias stopwatchWall: clockSettings.stopwatchWall
    property alias lapsJson: clockSettings.lapsJson
    property QtObject general: Core.Settings { id: generalSettings; category: "General"; property bool clock24h: false }
    property QtObject prefs: Core.Settings {
        id: clockSettings
        category: "Clock"
        property bool alertsEnabled: true
        property int snoozeMinutes: 9
        property bool stopwatchRunning: false
        property real stopwatchBase: 0
        property real stopwatchTick: 0
        property real stopwatchWall: 0
        property string lapsJson: "[]"
    }
    function sync() { prefs.sync(); general.sync() }
    function elapsed() {
        if (!stopwatchRunning) return stopwatchBase
        const tick = VoiceController.core.monotonicMilliseconds()
        return stopwatchBase + Math.max(0, tick >= stopwatchTick ? tick - stopwatchTick : Date.now()-stopwatchWall)
    }
    function startStopwatch() { stopwatchTick=VoiceController.core.monotonicMilliseconds();stopwatchWall=Date.now();stopwatchRunning=true;sync() }
    function pauseStopwatch() { stopwatchBase=elapsed();stopwatchRunning=false;sync() }
    function resetStopwatch() { stopwatchRunning=false;stopwatchBase=0;lapsJson="[]";sync() }
    function lap() { let list=JSON.parse(lapsJson);if(list.length<100){list.push(elapsed());lapsJson=JSON.stringify(list);sync()} }
    function duration(seconds) { let n=Math.max(0,Math.ceil(seconds));return Math.floor(n/3600).toString().padStart(2,"0")+":"+Math.floor(n%3600/60).toString().padStart(2,"0")+":"+(n%60).toString().padStart(2,"0") }
}
