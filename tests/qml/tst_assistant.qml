import QtQuick
import QtQuick.Controls.Basic
import QtTest
import Astra
TestCase {
    id: test
    name: "Assistant"
    width: 1280; height: 800; visible: true; when: windowShown
    Component { id: shellComponent; Main {visible: true; width:1280; height:800} }
    Component { id: voiceComponent; VoiceScreen {width:1280; height:760} }
    function cleanup(){VoiceController.history=[];VoiceController.busy=false;VoiceController.core.connected=false;VoiceController.stateLabel="Ready";VoiceController.confirmations=[]}
    function test_compact_assistant_preserves_page_and_turn() {
        const shell=createTemporaryObject(shellComponent,test)
        verify(shell);shell.route("audio");wait(80)
        const count=VoiceController.cancelCount
        const launcher=findChild(shell,"compactAiLauncher");verify(launcher);mouseClick(launcher)
        const popup=findChild(shell,"compactAi");verify(popup);tryCompare(popup,"visible",true)
        compare(shell.sectionKey,"audio")
        popup.close();VoiceController.busy=true;VoiceController.stateLabel="THINKING"
        shell.route("media");compare(VoiceController.cancelCount,count)
        compare(VoiceController.busy,true)
    }
    function test_tool_feedback_and_confirmation() {
        VoiceController.core.connected=true
        VoiceController.history=[{heard:"Turn off all lights",response:"Change 12 lights?",provider:"local_tool",model:"astra-tools",route_reason:"Validated lighting selection",tool:{name:"lighting",status:"confirmation_required",confirmation:{id:"fixture-confirmation"}}}]
        const screen=createTemporaryObject(voiceComponent,test);verify(screen);wait(100)
        const button=findChild(screen,"confirmAssistantAction");verify(button);verify(button.enabled)
        mouseClick(button)
        compare(VoiceController.confirmations.length,1)
        compare(VoiceController.confirmations[0].id,"fixture-confirmation")
        compare(VoiceController.confirmations[0].accepted,true)
        grabImage(screen).save(testArtifactDirectory+"/milestone8-ai-fixture.png")
    }
}
