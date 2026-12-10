import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtTest
import Astra

// Captures real rendered QML screenshots of all 3 HORIZON Home layouts
// (Intelligence, Guardian, Surveillance) + Home Screen Settings at both tablet sizes
// (1280x800 logical dp and 1920x1200 native 10-inch landscape).
TestCase {
    id: test
    name: "HorizonHomeLayoutsRender"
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
        VoiceController.core.monitoredCamera = "camera.jensens_room"
        VoiceController.core.homeCamera = "camera.jensens_room"
        VoiceController.core.cameras = {
            cameras: [
                { id: "camera.jensens_room", name: "Jensen's Room", stream: true, sound: true },
                { id: "camera.front_porch", name: "Front Porch", stream: true, sound: false },
                { id: "camera.living_room", name: "Living Room", stream: true, sound: false },
                { id: "camera.driveway", name: "Driveway", stream: true, sound: false }
            ]
        }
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
            { id: "t1", label: "Pasta", state: "running", seconds: 600, due: nowSec + 258, remaining: 258 }
        ]
        VoiceController.core.clockState = { timezone: "America/Chicago", client_offset: 0, alarms: [], timers: VoiceController.core.timers, events: [] }
        Theme.preset = "obsidian"
        Theme.homeCameraMode = "live"
        Theme.homeShowRooms = true
        Theme.homeShowBriefing = true
        Theme.homeShowFavorites = true
    }

    Component {
        id: shellComp
        Rectangle {
            property string activeSection: "command"
            property Component bodyComp: null
            property int settingsSel: 3
            color: Theme.obsidian

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                ActivityStrip {
                    Layout.fillWidth: true
                    sentinelArmed: true
                    activeTimer: VoiceController.core.timers[0]
                    serverNow: Date.now() / 1000
                }

                Loader {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    sourceComponent: bodyComp
                    onLoaded: {
                        if (item && item.hasOwnProperty("selection")) item.selection = settingsSel
                    }
                }

                HorizonDock {
                    Layout.fillWidth: true
                    activeSection: activeSection
                    astraState: "idle"
                }
            }
        }
    }

    Component { id: homeComp; CommandScreen {} }
    Component { id: settingsComp; SettingsScreen { fullscreen: true; displayPrefs: ({}) } }

    function capture(tag, w, h, props) {
        test.Window.window.width = w
        test.Window.window.height = h
        test.width = w
        test.height = h
        const host = createTemporaryObject(shellComp, test, Object.assign({ width: w, height: h }, props))
        verify(host, "Failed to create shell for " + tag)
        wait(150)
        waitForRendering(host)
        const img = grabImage(host)
        verify(img && img.width > 0, "Empty grabImage for " + tag)
        img.save(outDir + "/" + tag + "_" + w + "x" + h + ".png")
        host.destroy()
    }

    function test_render_three_home_layouts() {
        seedRealisticState()

        for (const sz of [[1280, 800], [1920, 1200]]) {
            const w = sz[0], h = sz[1]

            Theme.homeLayout = "intelligence"
            capture("home_01_intelligence", w, h, { activeSection: "command", bodyComp: homeComp })

            Theme.homeLayout = "guardian"
            capture("home_02_guardian", w, h, { activeSection: "command", bodyComp: homeComp })

            Theme.homeLayout = "surveillance"
            capture("home_03_surveillance", w, h, { activeSection: "command", bodyComp: homeComp })
        }

        Theme.homeLayout = "guardian"
        capture("home_04_settings_home", 1280, 800, { activeSection: "settings", bodyComp: settingsComp, settingsSel: 3 })
    }
}
