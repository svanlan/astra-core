import QtQuick
import QtQuick.Window
import QtTest
import Astra
TestCase {
    id: test
    name: "RelayNativeControls"
    width: 1280; height: 800; when: windowShown; visible: true
    Component { id: panelComponent; RelayPanel {} }
    function cleanup() {
        VoiceController.relay.state = ({peers:[],sessions:[]})
        VoiceController.relay.talk(false)
    }
    function test_incoming_offer_opens_notification_and_sentinel_closes_it() {
        const panel = createTemporaryObject(panelComponent, test)
        verify(panel)
        VoiceController.relay.state = ({peers:[],sessions:[{id:"offer",kind:"intercom",status:"offered",source_name:"ATLAS",target_name:"SOVEREIGN",incoming:true}]})
        VoiceController.relay.changed()
        tryCompare(panel,"opened",true)
        panel.sentinel=true
        tryCompare(panel,"opened",false)
    }
    function test_push_to_talk_survives_peer_status_updates() {
        test.Window.window.width=1280
        test.Window.window.height=800
        const panel = createTemporaryObject(panelComponent, test)
        verify(panel)
        const session = {id:"active",kind:"intercom",status:"active",source_name:"ATLAS",target_name:"SOVEREIGN",incoming:false,muted:[],talker:""}
        VoiceController.relay.state = ({peers:[],sessions:[session]})
        panel.open()
        tryCompare(panel,"opened",true)
        const button = findChild(panel.contentItem,"relayTalk")
        verify(button)
        waitForRendering(button)
        mousePress(button,button.width/2,button.height/2)
        tryCompare(VoiceController.relay,"talking",true,1000)
        VoiceController.relay.state = ({peers:[],sessions:[Object.assign({},session,{talker:VoiceController.core.terminalId})]})
        VoiceController.relay.changed()
        wait(30)
        verify(VoiceController.relay.talking,"A status poll must not release the held microphone button")
        mouseRelease(findChild(panel.contentItem,"relayTalk"))
        verify(!VoiceController.relay.talking)
    }

    function test_closing_panel_stops_microphone() {
        const panel = createTemporaryObject(panelComponent, test)
        verify(panel)
        panel.open()
        tryCompare(panel,"opened",true)
        VoiceController.relay.talk(true)
        panel.close()
        tryCompare(VoiceController.relay,"talking",false)
    }

}
