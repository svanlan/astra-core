import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id:tile
    heading:"Clock"
    property date now:new Date()
    Timer {interval:1000;repeat:true;running:tile.visible;onTriggered:tile.now=new Date()}
    TerminalText {Layout.fillWidth:true;font.pixelSize:38;font.family:Theme.display;text:Qt.formatTime(tile.now,ClockPreferences.clock24h?"HH:mm":"h:mm AP")}
    TerminalText {text:Qt.formatDate(tile.now,"ddd, MMM d");color:Theme.muted}
    Repeater {model:(tile.core.timers||[]).slice(0,3);delegate:TerminalText {required property var modelData;Layout.fillWidth:true;elide:Text.ElideRight;text:modelData.label+" · "+(modelData.state==="paused"?"Paused "+ClockPreferences.duration(modelData.remaining):modelData.state==="due"?"Complete":ClockPreferences.duration(modelData.due-tile.now.getTime()/1000-(tile.core.clockState.client_offset||0)))}}
    TerminalButton {text:"Open Clock";Accessible.name:"Open Clock and timers";onClicked:tile.navigate("clock")}
    TapHandler {onTapped:tile.navigate("clock");gesturePolicy:TapHandler.ReleaseWithinBounds}
}
