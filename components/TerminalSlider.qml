import QtQuick
import QtQuick.Controls.Basic
import Astra
Slider {
    id: control
    implicitHeight: Theme.touch
    live: true
    leftPadding: 14; rightPadding: 14
    background: Rectangle {
        x: control.leftPadding; y: (control.height-height)/2
        width: control.availableWidth; height: 8; radius: 4
        gradient: Gradient { GradientStop {position:0;color:"#24333D"} GradientStop{position:1;color:"#101B23"} }
        border.color: "#31434E"
        Rectangle { width: control.visualPosition*parent.width; height: parent.height; radius: 4; gradient: Gradient {GradientStop{position:0;color:"#FFC66F"} GradientStop{position:1;color:"#CE761B"}} }
    }
    handle: Item {
        x: control.leftPadding+control.visualPosition*control.availableWidth-width/2
        y: (control.height-height)/2
        width: 30; height: 30
        Rectangle { anchors.fill: parent; color:"#30FFAA43"; radius:15; visible:AppearanceSettings.decorations }
        Rectangle { anchors.fill:parent; anchors.margins:4; radius:11; gradient: Gradient {GradientStop{position:0;color:"#FFD584"} GradientStop{position:1;color:"#DF8C23"}}
            border.color:control.visualFocus?Theme.cyan:"#FFBF61"; border.width:control.visualFocus?2:1 }
    }
    opacity:enabled?1:0.45
}
