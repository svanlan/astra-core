import QtQuick
import QtQuick.Controls.Basic
import Astra
Button {
    id: button
    property string glyphName: "play"
    property bool ring: false
    implicitWidth: Theme.touch
    implicitHeight: Theme.touch
    hoverEnabled: true
    padding: 10
    contentItem: Glyph { name: button.glyphName; ink: button.enabled ? Theme.text : Theme.muted }
    background: Rectangle {
        anchors.centerIn: parent
        width: button.ring ? 46 : parent.width
        height: width
        radius: width/2
        gradient: Gradient { GradientStop {position:0;color:button.down?"#38515B":"#17252D"} GradientStop{position:1;color:"#060D12"} }
        visible: button.ring || button.hovered || button.visualFocus || button.down
        border.color: button.visualFocus ? Theme.cyan : "#91A8B2"
        border.width: button.visualFocus ? 2 : 1
    }
    opacity: enabled ? 1 : 0.4
}
