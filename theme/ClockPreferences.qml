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

    property QtObject general: Core.Settings {
        id: generalSettings
        category: "General"
        property bool clock24h: false
    }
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

    onClock24hChanged: generalSettings.sync()

    function sync() { prefs.sync(); general.sync() }

    // Authoritative American 12-hour (AM/PM) or 24-hour formatting across the entire app
    function formatTime(dateObj, includeSeconds, includeAmPm) {
        const d = dateObj || new Date()
        const h24 = d.getHours()
        const m = String(d.getMinutes()).padStart(2, "0")
        const s = String(d.getSeconds()).padStart(2, "0")
        if (clock24h) {
            return String(h24).padStart(2, "0") + ":" + m + (includeSeconds ? (":" + s) : "")
        }
        const h12 = (h24 % 12) === 0 ? 12 : (h24 % 12)
        const ap = h24 >= 12 ? "PM" : "AM"
        const base = String(h12) + ":" + m + (includeSeconds ? (":" + s) : "")
        return (includeAmPm === false) ? base : (base + " " + ap)
    }

    function formatHourMinute(hour, minute) {
        const h24 = ((Number(hour) || 0) % 24 + 24) % 24
        const m = String(Math.max(0, Math.min(59, Number(minute) || 0))).padStart(2, "0")
        if (clock24h) return String(h24).padStart(2, "0") + ":" + m
        const h12 = (h24 % 12) === 0 ? 12 : (h24 % 12)
        return String(h12) + ":" + m + (h24 >= 12 ? " PM" : " AM")
    }

    function elapsed() {
        if (!stopwatchRunning) return stopwatchBase
        const tick = VoiceController.core.monotonicMilliseconds()
        return stopwatchBase + Math.max(0, tick >= stopwatchTick ? tick - stopwatchTick : Date.now() - stopwatchWall)
    }
    function startStopwatch() { stopwatchTick = VoiceController.core.monotonicMilliseconds(); stopwatchWall = Date.now(); stopwatchRunning = true; sync() }
    function pauseStopwatch() { stopwatchBase = elapsed(); stopwatchRunning = false; sync() }
    function resetStopwatch() { stopwatchRunning = false; stopwatchBase = 0; lapsJson = "[]"; sync() }
    function lap() { let list = JSON.parse(lapsJson); if (list.length < 100) { list.push(elapsed()); lapsJson = JSON.stringify(list); sync() } }
    function duration(seconds) { let n = Math.max(0, Math.ceil(seconds)); return Math.floor(n / 3600).toString().padStart(2, "0") + ":" + Math.floor(n % 3600 / 60).toString().padStart(2, "0") + ":" + (n % 60).toString().padStart(2, "0") }
}
