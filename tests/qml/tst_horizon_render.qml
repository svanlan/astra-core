import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtTest
import Astra

// Captures real rendered QML screenshots of the COMPLETE PROJECT HORIZON application
// across every primary screen and key secondary interaction at both 1280x800 and 1920x1200.
TestCase {
    id: test
    name: "HorizonFullAppRender"
    width: 1280
    height: 800
    when: windowShown
    visible: true

    readonly property string outDir: "/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_renders"

    function seedRealisticState() {
        const nowSec = Date.now() / 1000
        VoiceController.core.terminalName = "ATLAS"
        VoiceController.core.terminalId = "atlas-firehd10-living"
        VoiceController.core.profile = "Family"
        VoiceController.core.connected = true
        VoiceController.core.cameraMonitoring = true
        VoiceController.core.monitoredCamera = "camera.jensens_room"
        VoiceController.core.homeCamera = "camera.jensens_room"
        VoiceController.core.cameras = {
            cameras: [
                { id: "camera.jensens_room", name: "Jensen's Room", online: true, stream: true, sound: true },
                { id: "camera.front_porch", name: "Front Porch", online: true, stream: true, sound: false },
                { id: "camera.living_room", name: "Living Room", online: true, stream: true, sound: false },
                { id: "camera.driveway", name: "Driveway", online: true, stream: true, sound: false }
            ]
        }
        VoiceController.core.home = {
            status: "connected",
            areas: [
                {
                    id: "upstairs", name: "Upstairs Hall", count: 2, on: 2, on_count: 2, can_dim: true,
                    lights: [
                        { entity_id: "light.hall_1", name: "Hall Sconce", state: "on", available: true, brightness_percent: 78, can_dim: true },
                        { entity_id: "light.hall_2", name: "Landing Overhead", state: "on", available: true, brightness_percent: 65, can_dim: true }
                    ]
                },
                {
                    id: "bedroom", name: "Master Bedroom", count: 2, on: 1, on_count: 1, can_dim: true,
                    lights: [
                        { entity_id: "light.bed_1", name: "Bedside Lamp", state: "on", available: true, brightness_percent: 42, can_dim: true },
                        { entity_id: "light.bed_2", name: "Ceiling Fan Light", state: "off", available: true, brightness_percent: 0, can_dim: true }
                    ]
                },
                {
                    id: "living", name: "Living Room", count: 3, on: 0, on_count: 0, can_dim: true,
                    lights: [
                        { entity_id: "light.liv_1", name: "Floor Lamp", state: "off", available: true, brightness_percent: 0, can_dim: true }
                    ]
                },
                {
                    id: "kitchen", name: "Kitchen", count: 2, on: 2, on_count: 2, can_dim: true,
                    lights: [
                        { entity_id: "light.kit_1", name: "Island Pendants", state: "on", available: true, brightness_percent: 90, can_dim: true },
                        { entity_id: "light.kit_2", name: "Under Cabinet", state: "on", available: true, brightness_percent: 70, can_dim: true }
                    ]
                }
            ]
        }
        VoiceController.core.timers = [
            { id: "t1", label: "Pasta", state: "running", seconds: 600, due: nowSec + 258, remaining: 258 },
            { id: "t2", label: "Laundry", state: "running", seconds: 2700, due: nowSec + 1412, remaining: 1412 }
        ]
        VoiceController.core.clockState = {
            timezone: "America/Chicago",
            client_offset: 0,
            alarms: [
                { id: "a1", label: "Weekday Wakeup", time: "06:30", enabled: true, days: ["mon", "tue", "wed", "thu", "fri"], state: "armed" },
                { id: "a2", label: "School Bus", time: "07:40", enabled: true, days: ["mon", "tue", "wed", "thu", "fri"], state: "armed" },
                { id: "a3", label: "Weekend", time: "08:30", enabled: false, days: ["sat", "sun"], state: "off" }
            ],
            timers: VoiceController.core.timers,
            events: []
        }
        VoiceController.core.ai = {
            cloud_available: true,
            local_model: "qwen3:4b (ASTRA-2 GPU)",
            preferences: { mode: "LOCAL_FIRST", cloud_allowed: true }
        }
        VoiceController.history = [
            {
                heard: "Dim the kitchen to 70% and recommend a great sci-fi movie from Plex for tonight.",
                response: "Kitchen island and cabinet lights are set to 70%. Here are two high-rated sci-fi picks ready to stream from your Plex library:",
                provider: "ollama",
                model: "qwen3:4b",
                tool: {
                    name: "cinema",
                    status: "completed",
                    items: [
                        { id: "m1", type: "movie", name: "Arrival", year: 2016, duration: 6960000, position: 1840000, reason: "Thoughtful first-contact sci-fi · 4K HDR in Movies" },
                        { id: "m2", type: "movie", name: "Blade Runner 2049", year: 2017, duration: 9840000, position: 0, reason: "Atmospheric neo-noir cinematography · 4K Atmos" }
                    ]
                }
            }
        ]
        VoiceController.core.cortexState = {
            plan: {
                id: "plan-evening-01",
                title: "Evening Wind-Down Routine",
                status: "planned",
                steps: [
                    { text: "Dim Living Room and Kitchen lighting to 35%", status: "pending" },
                    { text: "Arm SENTINEL sound monitor on Jensen's Room", status: "pending", depends_on: [0] },
                    { text: "Start 20-minute bedtime wind-down timer", status: "pending", depends_on: [1] }
                ]
            },
            routines: [{ id: "r1", name: "Bedtime Lockup" }, { id: "r2", name: "Morning School Prep" }],
            history: [{ id: "h1002394", status: "succeeded" }, { id: "h1002381", status: "succeeded" }]
        }
        VoiceController.core.continueWatching = {
            items: [
                { id: "m1", type: "movie", name: "Arrival", year: 2016, duration: 6960000, position: 1840000, content_rating: "PG-13", summary: "A linguist works with the military to communicate with alien lifeforms after twelve mysterious spacecraft appear around the world." },
                { id: "s1", type: "episode", name: "Severance · S2E4", year: 2025, duration: 3120000, position: 900000 }
            ]
        }
        VoiceController.media.current = {
            id: "trk-1",
            title: "Midnight City",
            source_name: "M83 · Hurry Up, We're Dreaming",
            classification: "YOUTUBE MUSIC · LIVING ROOM",
            engine: "music"
        }
        VoiceController.media.playing = true
        VoiceController.media.position = 94000
        VoiceController.media.duration = 243000
        VoiceController.media.seekable = true
        VoiceController.media.queue = [VoiceController.media.current, { id: "trk-2", title: "Wait", source_name: "M83" }]

        Theme.preset = "obsidian"
        Theme.homeCameraMode = "live"
        Theme.homeShowRooms = true
        Theme.homeShowBriefing = true
        Theme.homeShowFavorites = true
    }

    Component {
        id: shellComp
        Rectangle {
            id: shell
            property string activeSection: "command"
            property Component bodyComp: null
            property var bodyInit: null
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
                    sourceComponent: shell.bodyComp
                    onLoaded: if (item && shell.bodyInit) shell.bodyInit(item)
                }

                HorizonDock {
                    Layout.fillWidth: true
                    activeSection: shell.activeSection
                    astraState: "idle"
                }
            }
        }
    }

    Component { id: homeComp; CommandScreen {} }
    Component { id: lightingComp; LightingScreen {} }
    Component { id: camerasComp; CamerasScreen {} }
    Component { id: astraComp; VoiceScreen {} }
    Component {
        id: cinemaComp
        CinemaLanding {
            core: VoiceController.core
            libraries: [{ id: "1", name: "Movies", type: "movie" }, { id: "2", name: "TV Shows", type: "show" }]
        }
    }
    Component {
        id: cinemaDetailComp
        CinemaDetail {
            core: VoiceController.core
            entry: ({
                id: "show-1", type: "show", name: "Andor", year: 2022, content_rating: "TV-14",
                episode_count: 12, watched_count: 7,
                summary: "In an era filled with danger, deception and intrigue, Cassian Andor embarks on a path that is destined to turn him into a rebel hero."
            })
            entries: [
                { id: "ep1", type: "episode", episode: 8, name: "Narkina 5", duration: 3180000, position: 1200000, watched: false },
                { id: "ep2", type: "episode", episode: 9, name: "Nobody's Listening!", duration: 2940000, position: 0, watched: false },
                { id: "ep3", type: "episode", episode: 10, name: "One Way Out", duration: 3060000, position: 0, watched: false }
            ]
            seasons: [{ id: "s1", type: "season", name: "Season 1" }, { id: "s2", type: "season", name: "Season 2" }]
        }
    }
    Component { id: audioComp; AudioScreen {} }
    Component { id: downloadsComp; DownloadsScreen {} }
    Component { id: agendaComp; AgendaScreen {} }
    Component { id: settingsComp; SettingsScreen { fullscreen: true; displayPrefs: ({}) } }
    Component {
        id: recipeComp
        RecipeViewer {
            recipe: ({
                title: "Garlic Herb Cast-Iron Chicken",
                provenance: "saved_personal",
                servings: 4,
                prep_time: "15 min",
                cook_time: "28 min",
                ingredients: [
                    { quantity: 4, rest: "bone-in chicken thighs", text: "4 bone-in chicken thighs" },
                    { quantity: 3, rest: "tbsp unsalted butter", text: "3 tbsp unsalted butter" },
                    { quantity: 4, rest: "cloves garlic, smashed", text: "4 cloves garlic, smashed" },
                    { quantity: 2, rest: "sprigs fresh rosemary", text: "2 sprigs fresh rosemary" }
                ],
                steps: [
                    "Preheat oven to 400°F and pat chicken dry with paper towels.",
                    "Sear skin-side down in cast iron for 6 minutes until golden crisp.",
                    "Add butter, smashed garlic, and rosemary; transfer to oven for 18 minutes."
                ]
            })
        }
    }

    function capture(tag, w, h, props) {
        test.Window.window.width = w
        test.Window.window.height = h
        test.width = w
        test.height = h
        const host = createTemporaryObject(shellComp, test, Object.assign({ width: w, height: h }, props))
        verify(host, "Failed to create shell for " + tag)
        wait(140)
        waitForRendering(host)
        const img = grabImage(host)
        verify(img && img.width > 0, "Empty grabImage for " + tag)
        img.save(outDir + "/" + tag + "_" + w + "x" + h + ".png")
        host.destroy()
    }

    function capturePopup(tag, w, h, comp) {
        test.Window.window.width = w
        test.Window.window.height = h
        test.width = w
        test.height = h
        const host = createTemporaryObject(shellComp, test, { width: w, height: h, activeSection: "command", bodyComp: homeComp })
        const pop = comp.createObject(host)
        verify(pop, "Failed to create popup for " + tag)
        pop.open()
        wait(140)
        waitForRendering(host)
        const img = grabImage(host)
        verify(img && img.width > 0, "Empty popup grabImage for " + tag)
        img.save(outDir + "/" + tag + "_" + w + "x" + h + ".png")
        pop.close()
        pop.destroy()
        host.destroy()
    }

    Component { id: appsHubComp; ApplicationsHub { adultEnabled: true } }
    Component { id: cortexComp; CortexPanel {} }

    function test_render_complete_application() {
        seedRealisticState()

        // 1. Primary screens at both tablet resolutions (1280x800 & 1920x1200)
        for (const sz of [[1280, 800], [1920, 1200]]) {
            const w = sz[0], h = sz[1]
            Theme.homeLayout = "guardian"
            capture("full_01_home_guardian", w, h, { activeSection: "command", bodyComp: homeComp })
            Theme.homeLayout = "intelligence"
            capture("full_02_home_intelligence", w, h, { activeSection: "command", bodyComp: homeComp })
            Theme.homeLayout = "surveillance"
            capture("full_03_home_surveillance", w, h, { activeSection: "command", bodyComp: homeComp })
            capture("full_04_environment_lighting", w, h, { activeSection: "lighting", bodyComp: lightingComp })
            capture("full_05_cameras_sentinel", w, h, { activeSection: "cameras", bodyComp: camerasComp })
            capture("full_06_astra_intelligence", w, h, { activeSection: "voice", bodyComp: astraComp })
            capture("full_07_cinema_landing", w, h, {
                activeSection: "cinema", bodyComp: cinemaComp,
                bodyInit: function(item) {
                    item.movies = [
                        { id: "m1", type: "movie", name: "Arrival", year: 2016, duration: 6960000 },
                        { id: "m2", type: "movie", name: "Dune: Part Two", year: 2024, duration: 9960000 },
                        { id: "m3", type: "movie", name: "Interstellar", year: 2014, duration: 10140000 },
                        { id: "m4", type: "movie", name: "Ex Machina", year: 2015, duration: 6480000 }
                    ]
                    item.shows = [
                        { id: "s1", type: "show", name: "Andor", year: 2022 },
                        { id: "s2", type: "show", name: "Severance", year: 2022 },
                        { id: "s3", type: "show", name: "Silo", year: 2023 }
                    ]
                }
            })
            capture("full_08_audio_console", w, h, { activeSection: "audio", bodyComp: audioComp })
            capture("full_09_settings_home", w, h, {
                activeSection: "settings", bodyComp: settingsComp,
                bodyInit: function(item) { item.selection = 3 }
            })
        }

        // 2. Key secondary screens & overlays (1280x800)
        capture("full_10_cinema_detail", 1280, 800, { activeSection: "cinema", bodyComp: cinemaDetailComp })
        capture("full_11_agenda_school", 1280, 800, {
            activeSection: "agenda", bodyComp: agendaComp,
            bodyInit: function(item) {
                item.agendaData = {
                    timezone: "America/Chicago",
                    today_events: [
                        { title: "Central Primary — Regular School Day (Dismissal 3:15 PM)", start_iso: "08:00 AM", calendar_name: "Central Primary School", source: "school" },
                        { title: "Soccer Practice — Field 4", start_iso: "05:30 PM", calendar_name: "Family Calendar", location: "North Park", source: "calendar" },
                        { title: "Family Movie Night — Arrival (4K)", start_iso: "07:45 PM", calendar_name: "Household", source: "calendar" }
                    ]
                }
            }
        })
        capture("full_12_downloads_queue", 1280, 800, {
            activeSection: "downloads", bodyComp: downloadsComp,
            bodyInit: function(item) {
                item.statusData = {
                    status: "ok",
                    vpn: { status: "protected", verified: true },
                    transfer: { dl_info_speed: 18400000, up_info_speed: 1200000 },
                    torrents: [
                        { hash: "abc1", name: "Dune.Part.Two.2024.2160p.HDR", progress: 0.74, state: "downloading", dlspeed: 18400000, eta: 245, size: 19400000000 },
                        { hash: "abc2", name: "Andor.S02E05.2160p.WEB-DL", progress: 1.0, state: "uploading", dlspeed: 0, eta: 0, size: 4200000000 }
                    ]
                }
            }
        })
        capture("full_13_recipe_viewer", 1280, 800, { activeSection: "voice", bodyComp: recipeComp })
        Theme.homeLayout = "guardian"
        capturePopup("full_14_applications_hub", 1280, 800, appsHubComp)
        capturePopup("full_15_cortex_plan", 1280, 800, cortexComp)
    }
}
