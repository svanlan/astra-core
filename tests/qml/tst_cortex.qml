import QtQuick
import QtQuick.Window
import QtTest
import Astra
TestCase {
    id: test
    name: "CortexReviewedTasks"
    width: 1280; height: 800; when: windowShown; visible: true
    QtObject {
        id: fakeCore
        property var calls: []
        property var cortexState: ({plan:{id:"fixture",title:"Garage test",status:"planned",steps:[{text:"system status",status:"pending",depends_on:[],if_step:null}]},routines:[],history:[]})
        function cortexRequest(action,id,text){calls=calls.concat([{action,id,text}])}
    }
    Component { id: panelComponent; CortexPanel {core: fakeCore} }
    function init(){fakeCore.calls=[]}
    function test_review_does_not_execute_until_explicit_start(){
        test.Window.window.width=1280;test.Window.window.height=800
        const panel=createTemporaryObject(panelComponent,test)
        verify(panel);panel.open();tryCompare(panel,"opened",true)
        compare(fakeCore.calls.length,0)
        const start=findChild(panel.contentItem,"cortexStart")
        verify(start);waitForRendering(start)
        mouseClick(start)
        compare(fakeCore.calls.length,1);compare(fakeCore.calls[0].action,"start");compare(fakeCore.calls[0].id,"fixture")
        panel.close()
    }
    function test_monitoring_closes_task_controls(){
        const panel=createTemporaryObject(panelComponent,test)
        verify(panel);panel.open();tryCompare(panel,"opened",true)
        panel.sentinel=true;tryCompare(panel,"opened",false)
        compare(fakeCore.calls.length,0)
    }
}
