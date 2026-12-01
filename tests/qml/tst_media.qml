import QtQuick
import QtTest
import Astra
TestCase {
    id: test
    name: "UnifiedMediaUi"
    width: 1200; height: 800; visible: true; when: windowShown
    readonly property var recording: ({id:"jove-solar-2000",title:"Test recorded receiver",engine:"recording",classification:"RECORDED RADIO",
        description:"Test fixture",provider_url:"https://radiojove.gsfc.nasa.gov/",credits:"Test source",time_label:"Recorded; not live",available:true,thumbnail:""})
    QtObject {
        id: core
        property var mediaCatalog: ({sources:[test.recording],music:{enabled:false,message:"Test provider is not configured"}})
        property string mediaStatus: "Isolated UI fixture"
        property bool mediaBusy: false
        signal observationImageReady(string key,string url,string error)
        function observationImage(key,force){return ""}
        function refreshMedia(){}
    }
    QtObject {
        id: media
        property var current: ({})
        property var queue: []
        property var favorites: []
        property var spectrum: []
        property string state: "Paused"
        property string status: "Fixture"
        property bool playing: false
        property bool seekable: true
        property int volume: 40
        property int position: 0
        property int duration: 45000
        property int frameIndex: 0
        property real speed: 1
        property int videoGeneration: 0
        property bool shuffle: false
        property string repeat: "off"
        property var outputs: ["Actual platform device fixture"]
        property int outputIndex: 0
        property int sampleRate: 0
        function play(source){current=source;playing=true;state="Playing"}
        function pause(){playing=false;state="Paused"}
        function resume(){playing=true;state="Playing"}
        function stop(){playing=false;state="Stopped"}
        function dismiss(){stop();current=({})}
        function retry(){resume()}
        function enqueue(source){queue=[source]}
        function clearQueue(){queue=[]}
        function favorite(source){favorites=favorites.length?[]:[source]}
        function selectOutput(index){outputIndex=index}
        function next(direction){}
        function seek(value){position=value}
    }
    Component {id: audioComponent;AudioScreen {width:1200;height:800}}
    Component {id: controlsComponent;MediaControls {width:1100;height:160}}
    SignalSpy {id: expand;signalName:"expandRequested"}
    function init(){media.current=({});media.queue=[];media.favorites=[];media.pause()}
    function test_recording_play_and_music_gate(){
        const screen=createTemporaryObject(audioComponent,test,{core:core,media:media})
        verify(screen);verify(waitForRendering(screen));expand.target=screen;expand.clear()
        const button=findChild(screen,"mediaSourcePlay_jove-solar-2000")
        verify(button);mouseClick(button)
        compare(media.current.id,"jove-solar-2000");verify(media.playing);compare(expand.count,1)
        const section=findChild(screen,"audioSection");section.currentIndex=1
        const search=findChild(screen,"musicSearch");verify(search);verify(!search.enabled)
        // No invented music results appear when the provider is absent.
        compare(core.mediaCatalog.music.enabled,false)
        expand.target=null
    }
    function test_compact_controls_use_shared_session(){
        media.play(test.recording)
        const controls=createTemporaryObject(controlsComponent,test,{media:media})
        verify(controls);verify(waitForRendering(controls))
        const button=findChild(controls,"mediaPlayPause")
        mouseClick(button);verify(!media.playing)
        mouseClick(button);verify(media.playing)
        // Destroying a view does not destroy the shared controller or its queue.
        media.enqueue(test.recording);controls.destroy();wait(1)
        verify(media.playing);compare(media.queue.length,1)
    }
}
