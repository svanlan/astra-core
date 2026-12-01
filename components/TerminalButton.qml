pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Button {
    id: control
    property string glyphName: ""
    property color swatch: "transparent"
    property bool selected: false
    property bool primary: false
    property bool subtle: false
    property bool alignLeft: false
    property bool illuminated: selected || primary
    padding: 8; leftPadding: 14; rightPadding: 14
    implicitHeight: Math.max(Theme.touch, implicitContentHeight+16)
    implicitWidth: Math.max(Theme.touch,implicitContentWidth+leftPadding+rightPadding)
    hoverEnabled: true
    Accessible.name: text
    Accessible.description: selected ? "Selected" : ""
    font.family: Theme.sans
    font.pixelSize: Theme.body
    font.weight: Font.Medium
    readonly property color ink: !enabled ? Theme.muted : illuminated || down ? "#FFF4DE" : Theme.text
    contentItem: RowLayout {
        spacing: 9
        Item { Layout.fillWidth: true; visible: !control.alignLeft }
        Glyph { visible: control.glyphName !== ""; Layout.preferredWidth: 23; Layout.preferredHeight: 23; name: control.glyphName; ink: control.ink }
        Rectangle { visible: control.swatch.a!==0; width: 10; height: 10; color: control.swatch; radius: 2 }
        Text { Layout.fillWidth: control.alignLeft; text: control.text; visible: text!==""; font: control.font; color: control.ink; elide: Text.ElideRight }
        Item { Layout.fillWidth: true; visible: !control.alignLeft }
    }
    background: Item {
        Canvas {
            id: face
            anchors.fill: parent
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Connections { target: control; function onDownChanged(){face.requestPaint()} function onHoveredChanged(){face.requestPaint()} function onIlluminatedChanged(){face.requestPaint()} function onVisualFocusChanged(){face.requestPaint()} function onEnabledChanged(){face.requestPaint()} }
            onPaint: {
                const c=getContext("2d");c.reset();const w=width,h=height
                const lit=control.illuminated || control.down
                if(control.subtle && !lit && !control.visualFocus && !control.hovered)return
                function path(i){c.beginPath();c.roundedRect(i,i,w-2*i,h-2*i,6,6)}
                const g=c.createLinearGradient(0,0,0,h)
                if(lit){g.addColorStop(0,"#793D17");g.addColorStop(0.17,"#53240A");g.addColorStop(0.75,"#44200D");g.addColorStop(1,"#9D4C12")}
                else{g.addColorStop(0,"#16262F");g.addColorStop(0.18,"#0A141A");g.addColorStop(1,control.hovered?"#16232B":"#040C11")}
                if(lit && AppearanceSettings.decorations){
                    for(let i=0;i<3;i++){path(1+i);c.strokeStyle=["#39200D","#744319","#BE7E31"][i];c.lineWidth=2;c.stroke()}
                }
                path(3);c.fillStyle=g;c.fill();c.strokeStyle=control.visualFocus?Theme.cyan:lit?"#E29C45":"#47606D";c.lineWidth=control.visualFocus?2:1;c.stroke()
                path(5);c.strokeStyle=lit?"#7F491C":"#142A35";c.lineWidth=1;c.stroke()
                if(lit){
                    const shine=c.createLinearGradient(0,0,w,0)
                    shine.addColorStop(0,"#4F2D11");shine.addColorStop(0.5,"#FFE0A4");shine.addColorStop(1,"#4F2D11")
                    c.beginPath();c.moveTo(10,h-4);c.lineTo(w-10,h-4);c.strokeStyle=shine;c.lineWidth=2;c.stroke()
                }
            }
        }
    }
    opacity: enabled ? 1 : 0.5
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
}
