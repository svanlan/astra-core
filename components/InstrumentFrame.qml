import QtQuick
import Astra
Canvas {
    id: bezel
    property color fill: Theme.panel
    property color edge: Theme.border
    property bool highlighted: false
    property real radius: 13
    property bool sculpted: AppearanceSettings.decorations
    Accessible.ignored: true
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onFillChanged: requestPaint()
    onEdgeChanged: requestPaint()
    onHighlightedChanged: requestPaint()
    onSculptedChanged: requestPaint()
    onPaint: {
        const c=getContext("2d");c.reset()
        const w=width,h=height,r=sculpted?radius:3
        if(w<4 || h<4)return
        function outline(inset) { c.beginPath();c.roundedRect(inset,inset,w-2*inset,h-2*inset,Math.max(2,r-inset),Math.max(2,r-inset)) }
        const surface=c.createLinearGradient(0,0,w*0.18,h)
        surface.addColorStop(0,Qt.lighter(fill,1.55));surface.addColorStop(0.13,fill)
        surface.addColorStop(0.7,Qt.darker(fill,1.6));surface.addColorStop(1,"#020609")
        outline(1);c.fillStyle=surface;c.fill()
        if(sculpted){
            outline(2);c.strokeStyle="#081219";c.lineWidth=4;c.stroke()
            const rim=c.createLinearGradient(0,0,w*0.6,h)
            rim.addColorStop(0,"#78919B");rim.addColorStop(0.22,edge);rim.addColorStop(0.62,"#172C36");rim.addColorStop(1,"#45606D")
            outline(0.75);c.strokeStyle=highlighted?"#B57731":rim;c.lineWidth=1.5;c.stroke()
            outline(3);c.strokeStyle="#101D24";c.lineWidth=1;c.stroke()
            c.beginPath();c.moveTo(r+5,3);c.lineTo(w-r-5,3)
            const light=c.createLinearGradient(0,0,w,0)
            light.addColorStop(0,"#335461");light.addColorStop(0.4,"#8CABB2");light.addColorStop(0.8,"#28404A");light.addColorStop(1,"#0A1820")
            c.strokeStyle=light;c.lineWidth=0.6;c.stroke()
        } else {outline(0.5);c.strokeStyle=edge;c.lineWidth=1;c.stroke()}
    }
}
