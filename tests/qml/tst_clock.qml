import QtQuick
import QtQuick.Window
import QtTest
import Astra
TestCase {
    id:test
    name:"ClockAndSettings"
    width:1280;height:800;when:windowShown;visible:true
    Component {id:clockComponent;ClockScreen {width:1000;height:740}}
    Component {id:settingsComponent;SettingsScreen {width:1100;height:740;fullscreen:false;displayPrefs:({})}}
    Component {id:widgetComponent;ClockWidget {width:360;height:240}}
    function cleanup(){ClockPreferences.resetStopwatch();VoiceController.core.clockState=({alarms:[],timers:[],events:[]});VoiceController.core.clockCalls=[]}
    function test_navigation_and_real_clock_controls(){
        const nav=Qt.createQmlObject('import Astra; NavigationState {}',test)
        verify(nav.groups.some(g=>g.key==="clock"));verify(nav.openKey("clock"));compare(nav.key,"clock");nav.destroy()
        const screen=createTemporaryObject(clockComponent,test);verify(screen)
        screen.tab=1
        compare(VoiceController.core.clockCalls.length,0)
        ClockPreferences.clock24h=true
        screen.tab=0
        verify(ClockPreferences.clock24h)
        wait(80);waitForRendering(screen)
        grabImage(screen).save(testArtifactDirectory+"/clock-landscape-preview.png")
    }
    function test_stopwatch_survives_screen_recreation_and_laps(){
        let screen=createTemporaryObject(clockComponent,test);verify(screen)
        ClockPreferences.startStopwatch();wait(90);verify(ClockPreferences.elapsed()>=60)
        ClockPreferences.lap();compare(JSON.parse(ClockPreferences.lapsJson).length,1)
        screen.destroy();screen=createTemporaryObject(clockComponent,test);verify(screen)
        verify(ClockPreferences.stopwatchRunning)
        ClockPreferences.pauseStopwatch();const held=ClockPreferences.elapsed();wait(50);compare(ClockPreferences.elapsed(),held)
        ClockPreferences.startStopwatch();wait(50);verify(ClockPreferences.elapsed()>held)
    }
    function test_settings_categories_and_home_widget(){
        const screen=createTemporaryObject(settingsComponent,test);verify(screen)
        compare(screen.categories.map(c=>c.name).join("|"),"Appearance|Home Screen|Display & Ambient|Accessibility|Voice / ECHO|Audio & Media|Clock|RELAY|CORTEX|SENTINEL|System")
        screen.selection=12;wait(20);compare(screen.currentCategory.name,"Clock")
        const tile=createTemporaryObject(widgetComponent,test);verify(tile)
    }
}
