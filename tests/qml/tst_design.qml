import QtQuick
import QtTest
import Astra
TestCase {
    id: test
    name: "VisualEvolution"
    width: 1280; height: 900; visible: true; when: windowShown
    Component { id: lightingComponent; LightingScreen { width: 1280; height: 740 } }
    function test_individual_light_navigation_keeps_room() {
        const savedHome = VoiceController.core.home
        const light = {entity_id: "light.fixture", name: "Fixture", available: true,
            state: "on", brightness_percent: 42, can_dim: true, can_color: false, can_temperature: false}
        try {
            VoiceController.core.home = {status: "connected", areas: [
                {id: "fixture", name: "Fixture room", count: 1, on: 1, lights: [light]}
            ]}
            const screen = createTemporaryObject(lightingComponent, test)
            verify(screen)
            screen.openRoom("fixture")
            compare(screen.heading, "Fixture room")
            screen.openLight(light.entity_id, null)
            compare(screen.heading, light.name)
            compare(screen.selectedLight.brightness_percent, 42)
            screen.backToRooms()
            compare(screen.selectedKey, "fixture")
            verify(!screen.lightOpen)
            screen.backToRooms()
            verify(!screen.detailOpen)
        } finally {
            VoiceController.core.home = savedHome
        }
    }
    QtObject {
        id: core
        property bool connected: false
        property string terminalId: "visual-test-terminal"
        property string terminalName: "Isolated design validation"
        property string profile: "Command"
        property string connectionStatus: "Core offline / isolated test"
        property var ai: ({})
        property var home: ({status:"disabled",message:"Home Assistant not configured"})
        property string homeFeedback: ""
        property bool homeBusy: false
        property var observatory: ({items:[]})
        property bool observatoryBusy: false
        property string observatoryStatus: "No observations loaded"
        property int refreshes: 0
        property bool watching: false
        signal connectionChanged()
        signal observationImageReady(string key,string url,string error)
        function observationImage(key,force){ return key && visualImagePath ? visualImagePath : "" }
        function refreshMedia(){ refreshes++ }
        function refreshObservatory(){ refreshes++ }
        function watchHome(active){ watching=active }
        function changeLights(target,action){}
    }
    QtObject {
        id: assistant
        property string stateLabel: "Ready"
        property bool busy: false
        property bool recording: false
        property real level: 0
        property var history: []
        function sendText(text,cloud){}
    }
    QtObject {
        id: media
        property var current: ({})
        property bool playing: false
        property string status: "No source selected"
        property var spectrum: []
        property int sampleRate: 0
        property string state: "Idle"
        property int videoGeneration: 0
        signal changed()
        function pause(){playing=false}
        function resume(){playing=true}
    }
    Component { id: shellComponent; Main { visible: true; width:1280; height:800 } }
    Component { id: commandComponent; CommandScreen { } }
    Component { id: cinemaComponent; CinemaScreen { } }
    Component { id: camerasComponent; CamerasScreen { } }
    Component { id: navigationComponent; NavigationState {} }
    Component { id: buttonComponent; TerminalButton {text:"Accessible action"} }
    function init(){AppearanceSettings.reducedMotion=true;AppearanceSettings.largeText=false;AppearanceSettings.setTerminalLayout(core.terminalId,[])}
    function cleanup(){AppearanceSettings.reducedMotion=false;AppearanceSettings.largeText=false;AppearanceSettings.setTerminalLayout(core.terminalId,[])}
    function test_capture_overlay_and_bundled_font() {
        compare(Theme.sans,"Rajdhani")
        const shell=createTemporaryObject(shellComponent,test)
        verify(shell);wait(50)
        VoiceController.recording=true;VoiceController.level=0.4;wait(50)
        const popup=findChild(shell,"captureOverlay")
        verify(popup);verify(popup.visible)
        grabImage(shell.contentItem).save(testArtifactDirectory+"/visual-evolution-capture-fixture.png")
        const stop=findChild(popup.contentItem,"captureStop")
        verify(stop);mouseClick(stop)
        compare(VoiceController.recording,false)
        VoiceController.level=0
    }
    function test_hands_free_overlay_closes_cleanly() {
        const shell=createTemporaryObject(shellComponent,test)
        verify(shell);wait(50)
        VoiceController.handsFree.enabled=true;VoiceController.handsFree.active=true
        VoiceController.handsFree.status="Listening for ASTRA"
        VoiceController.handsFreeInteraction=true;VoiceController.recording=true
        VoiceController.stateLabel="LISTENING";VoiceController.recognizedCommand=""
        wait(60)
        const popup=findChild(shell,"handsFreeOverlay")
        verify(popup);verify(popup.visible);verify(popup.width<=460)
        verify(!findChild(shell,"captureOverlay").visible)
        grabImage(shell.contentItem).save(testArtifactDirectory+"/milestone85-wake-overlay.png")
        VoiceController.handsFreeInteraction=false;VoiceController.recording=false
        wait(60);verify(!popup.visible)
        VoiceController.handsFree.enabled=false;VoiceController.handsFree.active=false
        VoiceController.handsFree.status="Hands-free off";VoiceController.stateLabel="Ready"
    }
    function test_shell_routes_and_back() {
        if (visualObservation.id) VoiceController.core.observatory={items:[visualObservation],sources:[]}
        const shell=createTemporaryObject(shellComponent,test)
        verify(shell);wait(100)
        for (const key of ["voice","media","audio","cinema","lighting","cameras","devices","settings"]) {
            shell.route(key);wait(80);compare(shell.sectionKey,key)
            grabImage(shell.contentItem).save(testArtifactDirectory+"/visual-evolution-"+key+".png")
        }
        for (let i=0;i<9;i++) {
            const button=findChild(shell.contentItem,"settingsSection_"+i)
            verify(button);mouseClick(button);wait(20)
        }
        shell.goBack();compare(shell.sectionKey,"devices")
        shell.route("command");wait(100)
        grabImage(shell.contentItem).save(testArtifactDirectory+"/visual-evolution-shell.png")
        VoiceController.core.observatory={items:[],sources:[]}
    }
    function test_public_cached_image_preview() {
        if (!visualObservation.id) skip("Optional public NOAA fixture is absent")
        core.observatory={items:[visualObservation]}
        const screen=createTemporaryObject(commandComponent,test,{width:1200,height:850,core:core,assistant:assistant,media:media})
        verify(screen);wait(500)
        grabImage(screen).save(testArtifactDirectory+"/visual-evolution-observation.png")
        core.observatory={items:[]}
    }
    function test_navigation_history_and_invalid_routes(){
        const nav=createTemporaryObject(navigationComponent,test)
        compare(nav.key,"command");verify(nav.openKey("cinema"));compare(nav.key,"cinema")
        verify(nav.openKey("voice"));nav.back();compare(nav.key,"cinema");nav.back();compare(nav.key,"command")
        verify(!nav.openKey("invalid"));verify(!nav.open(-1));compare(nav.currentIndex,0)
        compare(nav.sections.filter(s=>s.key==="media").length,1)
    }
    function test_responsive_dashboard_offline(){
        const screen=createTemporaryObject(commandComponent,test,{width:1200,height:850,core:core,assistant:assistant,media:media})
        verify(screen);verify(waitForRendering(screen));wait(100)
        compare(screen.modules.length,6);compare(core.watching,true)
        verify(screen.contentHeight>300)
        const observation=findChild(screen,"commandTile_observatory")
        const aiTile=findChild(screen,"commandTile_ai")
        const audioTile=findChild(screen,"commandTile_audio")
        const cinemaTile=findChild(screen,"commandTile_cinema")
        verify(observation.width/aiTile.width>1.25)
        verify(observation.width/aiTile.width<1.4)
        verify(observation.x<aiTile.x)
        verify(aiTile.y<audioTile.y)
        verify(cinemaTile.y>observation.y)
        verify(screen.contentHeight<=screen.height+1)
        media.current={id:"isolated-video-layout",engine:"youtube",title:"Isolated layout fixture",classification:"LIVE VIDEO"}
        wait(20)
        const video=findChild(screen,"commandObservationSurface")
        const metadata=findChild(screen,"commandObservationMetadata")
        verify(video.height>200)
        verify(video.y+video.height<=metadata.y+1)
        media.current={}
        screen.width=600;wait(100)
        const prompt=findChild(screen,"homePrompt");verify(prompt);verify(!prompt.enabled)
        verify(prompt.width>200);verify(screen.contentHeight>1000)
        screen.width=1200;wait(100)
        grabImage(screen).save(testArtifactDirectory+"/visual-evolution-home.png")
        screen.width=600;wait(100)
        grabImage(screen).save(testArtifactDirectory+"/visual-evolution-portrait.png")
    }
    Component {
        id: searchComponent
        GlobalSearch {
            routes: NavigationState {}
            core: VoiceController.core
        }
    }
    function test_command_global_search_registry() {
        const state = VoiceController.core.home
        try {
            VoiceController.core.home = {areas: [{id:"bedroom", name:"Bedroom",
                lights:[{entity_id:"light.reading_lamp", name:"Reading lamp"}]}]}
            const search = createTemporaryObject(searchComponent, test)
            const light = search.resultsFor("reading lamp")[0]
            compare(light.light, "light.reading_lamp")
            compare(light.room, "bedroom")
            compare(light.route, "lighting")
            verify(search.resultsFor("plex movies").some(row => row.route === "cinema"))
            verify(search.resultsFor("reduced motion").some(row => row.page === 7))
            compare(search.resultsFor("missing entity xyz").length, 0)
        } finally {
            VoiceController.core.home = state
        }
    }
    function test_command_groups_and_preferences() {
        const nav = createTemporaryObject(navigationComponent, test)
        verify(nav.openGroup(2))
        compare(nav.key, "cinema")
        compare(nav.secondary.map(route => route.key), ["cinema", "audio"])
        verify(nav.openKey("audio"))
        compare(nav.group.key, "entertainment")
        verify(!nav.openGroup(5))
        const id = "command-layout-isolated"
        const saved = AppearanceSettings.commandPreferences(id)
        try {
            DashboardRegistry.update(id, "widgets", ["clock", "ai", "clock"])
            DashboardRegistry.update(id, "room", "Kitchen")
            compare(DashboardRegistry.ordered(id).map(module => module.key), ["clock", "ai"])
            compare(DashboardRegistry.settings(id).room, "Kitchen")
            DashboardRegistry.update(id, "widgets", ["home", "ai", "observatory", "system"])
            compare(DashboardRegistry.ordered(id).map(module => module.key), ["observatory", "home", "ai", "system"])
            DashboardRegistry.update(id, "widgets", [])
            compare(DashboardRegistry.ordered(id).length, 0)
            DashboardRegistry.restore(id)
            compare(DashboardRegistry.ordered(id).map(module => module.key), DashboardRegistry.defaults)
            compare(DashboardRegistry.settings(id).room, "Kitchen")
        } finally {
            AppearanceSettings.setCommandPreferences(id, saved)
        }
    }
    function test_priority_preferences_and_reduced_motion(){
        AppearanceSettings.setTerminalLayout(core.terminalId,["home","ai"])
        compare(DashboardRegistry.ordered(core.terminalId).slice(0, 3).map(module => module.key), ["observatory", "home", "ai"])
        compare(AppearanceSettings.layoutForTerminal("different-test-terminal").length,0)
        AppearanceSettings.reducedMotion=true;compare(Theme.transition,0)
        AppearanceSettings.largeText=true;verify(Theme.body>=18);verify(Theme.touch>=48)
        AppearanceSettings.decorations=false;compare(AppearanceSettings.decorations,false)
        AppearanceSettings.decorations=true
    }
    function test_primary_contrast_pairs() {
        function luminance(c) {
            function linear(x) { return x<=0.04045 ? x/12.92 : Math.pow((x+0.055)/1.055,2.4) }
            return 0.2126*linear(c.r)+0.7152*linear(c.g)+0.0722*linear(c.b)
        }
        function ratio(a,b) { const x=luminance(a),y=luminance(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05) }
        verify(ratio(Theme.text,Theme.panel)>=4.5)
        verify(ratio(Theme.muted,Theme.panel)>=4.5)
        verify(ratio(Theme.cyan,Theme.panel)>=4.5)
        verify(ratio(Theme.controlBorder,Theme.rail)>=3)
        verify(ratio(Theme.background,Theme.accent)>=4.5)
    }
    function test_cinema_toolbar_adapts_without_shrinking_touch_targets() {
        const cinema = createTemporaryObject(cinemaComponent, test, { width: 1000, height: 660 })
        verify(cinema)
        const toolbar = findChild(cinema, "cinemaToolbar")
        verify(toolbar)
        tryCompare(toolbar, "columns", 2)
        tryVerify(() => toolbar.height >= Theme.touch && toolbar.height < Theme.touch * 2)
        cinema.width = 420
        tryCompare(toolbar, "columns", 1)
        tryVerify(() => toolbar.height >= Theme.touch * 2)
    }
    function test_empty_integrations_and_touch_focus(){
        const cinema=createTemporaryObject(cinemaComponent,test,{width:600,height:800})
        const cameras=createTemporaryObject(camerasComponent,test,{width:600,height:800})
        verify(cinema);verify(cameras);verify(waitForRendering(cinema))
        const button=createTemporaryObject(buttonComponent,test)
        verify(button.implicitHeight>=48);compare(button.Accessible.name,"Accessible action")
        button.forceActiveFocus();verify(button.activeFocus)
    }
}
