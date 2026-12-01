pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra
Flickable {
    id: tabs
    property var model: []
    property int currentIndex: 0
    signal selected(int index)
    implicitHeight: Theme.touch
    contentWidth: strip.implicitWidth
    contentHeight: height
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.HorizontalFlick
    clip: true
    RowLayout {
        id: strip
        height: tabs.height
        spacing: 8
        Repeater {
            model: tabs.model
            delegate: TerminalButton {
                required property int index
                required property string modelData
                text: modelData
                selected: tabs.currentIndex === index
                Accessible.name: modelData + " tab"
                onClicked: { tabs.currentIndex=index; tabs.selected(index) }
            }
        }
    }
}
