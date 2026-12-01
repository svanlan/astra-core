pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Popup {
    id: capture
    objectName: "captureOverlay"
    property var assistant: VoiceController
    anchors.centerIn: Overlay.overlay
    width: Math.min(720,Overlay.overlay ? Overlay.overlay.width-32 : 600)
    height: Math.min(470,Overlay.overlay ? Overlay.overlay.height-32 : 420)
    visible: assistant.recording && !assistant.handsFreeInteraction
    modal: true
    focus: true
    closePolicy: Popup.NoAutoClose
    padding: 24
    Overlay.modal: Rectangle {color:"#C9000509"}
    background: InstrumentFrame {fill:"#061A20";edge:Theme.cyan;highlighted:false;radius:18}
    contentItem: ColumnLayout {
        Accessible.name: "ASTRA voice capture"
        spacing: 8
        Item {
            Layout.fillWidth:true
            Layout.fillHeight:true
            Canvas {
                anchors.centerIn:parent;width:Math.min(parent.width,250);height:width
                Accessible.ignored:true
                onWidthChanged:requestPaint()
                onPaint:{
                    const c=getContext("2d");c.reset();const r=width/2-5
                    for(let i=0;i<5;i++){c.beginPath();c.arc(width/2,height/2,r-i,0,Math.PI*2);c.strokeStyle=["#153E49","#175A62","#138A8F","#21B6B5","#0C464F"][i];c.lineWidth=1;c.stroke()}
                }
            }
            ColumnLayout {
                anchors.centerIn:parent;spacing:3
                Glyph{Layout.alignment:Qt.AlignHCenter;Layout.preferredWidth:40;Layout.preferredHeight:40;name:"mark";ink:Theme.accent}
                Text{text:"ASTRA";font.family:Theme.display;font.pixelSize:36;font.letterSpacing:4;color:Theme.text;Layout.alignment:Qt.AlignHCenter}
                TerminalText{text:"Listening";font.pixelSize:30;Layout.alignment:Qt.AlignHCenter}
                TerminalText{text:capture.assistant.elapsed||"";color:Theme.muted;Layout.alignment:Qt.AlignHCenter}
            }
        }
        Waveform {Layout.fillWidth:true;Layout.preferredHeight:74;active:capture.assistant.recording;level:capture.assistant.level||0}
        RowLayout {
            Layout.fillWidth:true
            TerminalButton {Layout.fillWidth:true;text:"Cancel";onClicked:capture.assistant.cancel()}
            TerminalButton {objectName:"captureStop";Layout.fillWidth:true;text:"Stop recording";primary:true;onClicked:capture.assistant.pushToTalk()}
        }
    }
    enter:Transition {NumberAnimation{property:"opacity";from:0;to:1;duration:Theme.transition}}
    exit:Transition {NumberAnimation{property:"opacity";from:1;to:0;duration:Theme.fast}}
}
