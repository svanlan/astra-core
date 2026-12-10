pragma Singleton
import QtQml
QtObject {
    enum State { Idle, Listening, Thinking, Speaking, Error }
    property QtObject relay: QtObject {
        property var state: ({peers:[],sessions:[]})
        property string message: ""
        property bool active: false
        property bool talking: false
        property bool requestingTalk: false
        property int talkStarts: 0
        signal changed()
        signal delivery(var data)
        function presence(sentinel,busy,activity) {}
        function request(kind,target,text) {}
        function control(id,action) {}
        function fetch(id) {}
        function prepared(id,payload) {}
        function talk(held) { talking=held; if(held)++talkStarts }
    }
    function continueConversation() {}
    function pauseForHandoff() { media.pause() }
    property bool handsFreeInteraction: false
    property string recognizedCommand: ""
    property QtObject handsFree: QtObject {
        property bool enabled: false
        property bool active: false
        property bool capturing: false
        property int sensitivity: 50
        property int microphoneMode: 0
        property int priority: 0
        property string status: "Hands-free off"
        property bool echoCancellation: false
    }
    property bool monitoringPriority: false
    property int conversationTimeout: 12
    property bool bargeInEnabled: true
    property bool busy: false
    property bool recording: false
    property bool requesting: false
    property bool available: false
    property bool retryAvailable: false
    property int state: 0
    property string stateLabel: "Ready"
    property string elapsed: "00:00"
    property real level: 0
    property string message: "Isolated interface validation"
    property string lastError: ""
    property string permissionLabel: "Not requested"
    property string selectedDevice: "No microphone"
    property string audioFormat: "Unavailable"
    property var inputOptions: []
    property var outputOptions: []
    property int inputIndex: 0
    property int outputIndex: 0
    property int speechVolume: 50
    property real speechRate: 1
    property var history: []
    signal statusChanged()
    property int cancelCount: 0
    property var confirmations: []
    function cancel(){recording=false;cancelCount++}
    function cancelCortexAction(){}
    function acceptCortexTurn(turn){return false}
    function pushToTalk(){recording=!recording}
    function sendText(text,cloud){}
    function confirmAction(id,accepted){confirmations=confirmations.concat([{id:id,accepted:accepted}])}
    function completeNavigation(id,success){}
    signal observatoryRequested(string category,string id)
    function retry(){}
    function speakResponse(text){}
    function selectInput(index){}
    function selectOutput(index){}
    property QtObject core: QtObject {
        property var clockState: ({alarms:[],events:[],timers:[],client_offset:0})
        property bool clockBusy: false
        property string clockStatus: ""
        property var clockCalls: []
        signal clockChanged()
        function refreshClock(){}
        function clockCommand(action,fields){clockCalls=clockCalls.concat([{action,fields}])}
        function syncClockAlerts(priority,enabled){}
        function clockBackgroundStatus(){return "Isolated Clock fixture"}
        function requestClockPermission(){}
        function monotonicMilliseconds(){return Date.now()}
        property var cortexState: ({})
        property bool cortexBusy: false
        signal cortexChanged()
        function cortexRequest(action,id,text){}
        property string terminalId: "isolated-test-terminal"
        property string terminalName: "Isolated UI validation"
        property string profile: "Command"
        property string visualContext: ""
        property string address: ""
        property string connectionStatus: "Core offline / test harness"
        property bool connected: false
        property var cameras: ({cameras: []})
        property bool cameraMonitoring: false
        property string monitoredCamera: ""
        property string homeCamera: ""
        property var continueWatching: ({items: []})
        property var adultSites: []
        function fetchCameraSnapshot(entity) {}
        function refreshCameras() {}
        function fetchMusicStatus() {}
        function fetchLovelineStatus() {}
        function fetchDownloads() {}
        function fetchDownloadOptions(service) {}
        function fetchCinema(path) {}
        function fetchCinemaArtwork(path) {}
        function refreshContinueWatching() {}
        function changeLights(target, action) {}
        signal cameraRequested(string entity, string name)
        signal cinemaPageReady(string path, var data)
        signal cinemaArtworkReady(string path, string url)
        signal musicStatusReady(var data)
        signal downloadsReady(var data)
        property string cameraMonitoringStatus: "Disarmed"
        property bool cameraMonitoringWarning: false
        property bool cameraWarningMuted: false
        signal cameraSoundDetected(string entity)
        signal conversationReady(var turn)
        function prepareCamera(entity){return 0}
        property int monitorVolumeCalls: 0
        property int testSystemVolume: 40
        function setMonitorVolume(active){monitorVolumeCalls++; testSystemVolume = active ? 100 : 40}
        function deviceDiagnostics(){return ({})}
        function reportTerminalState(state, revision){}
        property bool savedAuthentication: false
        property string authenticationStatus: "No authentication in test harness"
        property var home: ({status:"disabled",message:"Home Assistant not configured",areas:[]})
        property string homeFeedback: ""
        property bool homeBusy: false
        property var memory: ({})
        property var timers: []
        function searchMemory(q){}
        function manageMemory(action,id,name){}
        function refreshTimers(id){}
        property var ai: ({cloud_available:false})
        property bool aiBusy: false
        property string aiStatus: "Not configured"
        property var voices: []
        property string selectedVoice: ""
        property bool fastEnglish: true
        property var observatory: ({items:[],sources:[]})
        property var observationFavorites: []
        property string observatoryStatus: "No observations loaded"
        property bool observatoryBusy: false
        property var mediaCatalog: ({sources:[],music:{enabled:false,message:"Music provider not configured"}})
        property bool mediaBusy: false
        property string mediaStatus: "No sources loaded"
        signal connectionChanged()
        signal observationImageReady(string key,string url,string error)
        function observationImage(key,force){return key && visualImagePath ? visualImagePath : ""}
        function refreshObservatory(){}
        function watchObservatory(active){}
        function refreshMedia(){}
        function watchHome(active){}
        function refreshHome(){}
        function chooseVoice(voice){}
        function aiOperation(operation){}
    }
    property QtObject media: QtObject {
        property var current: ({})
        property var queue: []
        property var favorites: []
        property var spectrum: []
        property bool playing: false
        property string state: "Idle"
        property string status: "No source selected"
        property int sampleRate: 0
        property int videoGeneration: 0
        property int frameIndex: 0
        property int position: 0
        property int duration: 0
        property int volume: 40
        property bool seekable: false
        property real speed: 1
        signal changed()
        property var outputs: []
        property int outputIndex: 0
        property bool shuffle: false
        property string repeat: "off"
        function pause(){playing=false}
        function resume(){playing=true}
    }
}
