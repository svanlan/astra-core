import QtQuick
import Astra
Canvas {
    id: trace
    property bool active: false
    property real level: 0
    Accessible.name: active ? "Microphone amplitude " + Math.round(level*100) + " percent" : "Microphone idle"
    Accessible.role: Accessible.Indicator
    onLevelChanged: requestPaint()
    onActiveChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const c=getContext("2d");c.reset()
        const gradient=c.createLinearGradient(0,0,width,0)
        gradient.addColorStop(0,"#002421");gradient.addColorStop(0.28,"#20AA95");gradient.addColorStop(0.5,"#31F3C9");gradient.addColorStop(0.72,"#20AA95");gradient.addColorStop(1,"#002421")
        c.strokeStyle=gradient;c.lineWidth=1;c.beginPath();c.moveTo(0,height/2);c.lineTo(width,height/2);c.stroke()
        if(!active || level<=0)return
        const amplitude=Math.log1p(30*Math.min(1,level))/Math.log(31)
        c.fillStyle="#36E7BB"
        for(let i=0;i<31;i++){
            const distance=Math.abs(i-15)/15
            const value=Math.max(0,amplitude-distance)*height*0.9
            if(value<1)continue
            const x=(i+0.5)*width/31
            c.globalAlpha=0.16;c.fillRect(x-3,(height-value)/2-2,6,value+4)
            c.globalAlpha=1;c.fillRect(x-1,(height-value)/2,2,value)
        }
    }
}
