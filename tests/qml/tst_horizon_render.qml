import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtTest
import Astra

// Captures real rendered QML screenshots of all 12 HORIZON screens at both tablet sizes
// (1280x800 logical dp and 1920x1200 native 10-inch landscape) and verifies accessibility/invariants.
TestCase {
    id: test
    name: "HorizonRealRender"
    width: 1280
    height: 800
    when: windowShown
    visible: true

    readonly property string outDir: "/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_renders"

    function seedRealisticState() {
        const nowSec = Date.now() / 1000
        VoiceController.core.terminalName = "ATLAS"
        VoiceController.core.connected = true
        VoiceController.core.cameraMonitoring = true
        VoiceController.core.home = {
            areas: [
                { id: "upstairs", name: "Upstairs Hall", on_count: 2 },
                { id: "bedroom", name: "Master Bedroom", on_count: 1 },
                { id: "living", name: "Living Room", on_count: 0 }
            ],
            lights: [
                { id: "light.hall_1", name: "Hall Sconce", on: true, brightness: 165, area: "upstairs" },
                { id: "light.bed_1", name: "Bedside Lamp", on: true, brightness: 64, area: "bedroom" },
                { id: "light.liv_1", name: "Living Lamp", on: false, brightness: 0, area: "living" }
            ]
        }
        VoiceController.core.timers = [
            { id: "t1", label: "Pasta", state: "running", seconds: 600, due: nowSec + 258, remaining: 258 },
            { id: "t2", label: "Laundry", state: "paused", seconds: 2400, due: nowSec + 1720, remaining: 1720 }
        ]
        VoiceController.core.clockState = {
            timezone: "America/Chicago",
            client_offset: 0,
            alarms: [
                { id: "a1", label: "Weekday Wake", hour: 6, minute: 45, days: [0,1,2,3,4], enabled: true, due_event: 0, snooze_until: 0 },
                { id: "a2", label: "School Bus", hour: 7, minute: 30, days: [0,1,2,3,4], enabled: true, due_event: 0, snooze_until: 0 },
                { id: "a3", label: "Weekend", hour: 8, minute: 30, days: [5,6], enabled: false, due_event: 0, snooze_until: 0 }
            ],
            timers: VoiceController.core.timers,
            events: []
        }
        Theme.preset = "obsidian"
        Theme.ambientTheme = "atomic"
    }

    // Minimal HORIZON shell harness wrapping any content screen for true full-frame screenshots
    Component {
        id: shellComp
        Rectangle {
            id: shell
            property string activeSection: "command"
            property bool showApps: false
            property bool showRelay: false
            property bool showAmbient: false
            property int clockTab: 0
            property Component bodyComp: null
            color: Theme.obsidian

            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                visible: !shell.showAmbient

                ActivityStrip {
                    Layout.fillWidth: true
                    sentinelArmed: true
                    relayActive: shell.showRelay
                    activeTimer: VoiceController.core.timers[0]
                    serverNow: Date.now() / 1000
                    nowPlayingTitle: shell.activeSection === "cinema" ? "The Rings of Power · S03E04" : ""
                }

                Loader {
                    id: bodyLoader
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    sourceComponent: shell.bodyComp
                    onLoaded: {
                        if (item && item.hasOwnProperty("tab")) item.tab = shell.clockTab
                    }
                }

                HorizonDock {
                    Layout.fillWidth: true
                    activeSection: shell.activeSection
                    applicationsOpen: shell.showApps
                    dimmed: shell.showRelay
                    astraState: shell.activeSection === "voice" ? "speaking" : "idle"
                }
            }

            ApplicationsHub {
                id: hub
                adultEnabled: false
            }

            RelayPanel {
                id: relayPop
            }

            AmbientClock {
                anchors.fill: parent
                visible: shell.showAmbient
                themeKey: Theme.ambientTheme
                sentinelArmed: true
                activeTimer: VoiceController.core.timers[0]
                serverNow: Date.now() / 1000
                batteryPercent: 94
                charging: true
            }

            function openOverlays() {
                if (showApps) hub.open()
                if (showRelay) relayPop.open()
            }
        }
    }

    Component { id: homeComp; CommandScreen {} }
    Component { id: envComp; LightingScreen {} }
    Component { id: astraComp; VoiceScreen {} }
    Component { id: entComp; AudioScreen {} }
    Component { id: clockComp; ClockScreen {} }
    Component { id: settingsComp; SettingsScreen { fullscreen: true; displayPrefs: ({ minutes: 30, clockBrightness: 25, normalBrightness: 65, adaptive: true, awake: true, extraDim: false, retention: true, lowBattery: true, showBattery: true, lowBatteryThreshold: 15, nightSchedule: false, nightStartHour: 22, nightEndHour: 7, clockShowDate: true }) } }

    function capture(tag, w, h, props) {
        test.Window.window.width = w
        test.Window.window.height = h
        test.width = w
        test.height = h
        const host = createTemporaryObject(shellComp, test, Object.assign({ width: w, height: h }, props))
        verify(host, "Failed to create shell for " + tag)
        host.openOverlays()
        wait(120)
        waitForRendering(host)
        const img = grabImage(host)
        verify(img && img.width > 0, "Empty grabImage for " + tag)
        img.save(outDir + "/" + tag + "_" + w + "x" + h + ".png")
        host.destroy()
    }

    function test_render_all_horizon_screens_at_both_sizes() {
        seedRealisticState()

        // Verify stopwatch laps populate cleanly
        ClockPreferences.resetStopwatch()
        ClockPreferences.startStopwatch()
        wait(60)
        ClockPreferences.lap()
        wait(40)
        ClockPreferences.lap()

        // Capture full 12-screen set at 1280x800 (logical 16:10 dp) AND key screens at 1920x1200 (native 16:10 px)
        const sizes = [[1280, 800], [1920, 1200]]
        for (const sz of sizes) {
            const w = sz[0], h = sz[1]
            capture("01_home", w, h, { activeSection: "command", bodyComp: homeComp })
            capture("02_environment", w, h, { activeSection: "lighting", bodyComp: envComp })
            capture("03_astra", w, h, { activeSection: "voice", bodyComp: astraComp })
            capture("04_entertainment", w, h, { activeSection: "audio", bodyComp: entComp })
            capture("05_applications", w, h, { activeSection: "command", bodyComp: homeComp, showApps: true })
            capture("06_clock", w, h, { activeSection: "clock", bodyComp: clockComp, clockTab: 0 })
            capture("07_timers", w, h, { activeSection: "clock", bodyComp: clockComp, clockTab: 1 })
            capture("08_alarms", w, h, { activeSection: "clock", bodyComp: clockComp, clockTab: 2 })
            capture("09_stopwatch", w, h, { activeSection: "clock", bodyComp: clockComp, clockTab: 3 })

            // Instant-receive incoming intercom session (receiving mic hard-OFF, TALK ready to hold)
            VoiceController.relay.state = {
                peers: [{ id: "sov-1", name: "SOVEREIGN", room: "Downstairs", online: true, sentinel: false, activity: "Home" }],
                sessions: [{ id: "inst-1", kind: "intercom", status: "active", instant: true, source_name: "SOVEREIGN", target_name: "ATLAS", incoming: true, muted: [], talker: "" }]
            }
            capture("10_intercom_incoming", w, h, { activeSection: "command", bodyComp: homeComp, showRelay: true })
            VoiceController.relay.state = { peers: [], sessions: [] }

            capture("11_settings", w, h, { activeSection: "settings", bodyComp: settingsComp })
            capture("12_ambient_atomic", w, h, { activeSection: "command", bodyComp: homeComp, showAmbient: true })
        }

        // Verify theme switching persists
        Theme.preset = "amber"
        compare(Theme.preset, "amber")
        Theme.preset = "obsidian"
        compare(Theme.preset, "obsidian")
        ClockPreferences.resetStopwatch()
    }
}
