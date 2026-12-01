pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Pane {
    id: rail
    required property int currentIndex
    required property var sections
    property bool compact: false
    signal navigate(int index)
    implicitWidth: compact ? 72 : 250
    padding: compact ? 6 : 12
    background: InstrumentFrame { fill: "#071014"; edge: "#344D5A" }
    ScrollView {
        id: scroll
        anchors.fill: parent
        contentWidth: availableWidth
        contentHeight: routes.implicitHeight
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ColumnLayout {
            id: routes
            width: scroll.availableWidth
            spacing: 5
            Repeater {
                model: rail.sections
                delegate: TerminalButton {
                    required property int index
                    required property var modelData
                    visible: modelData.routes === undefined ? modelData.key !== "devices" : modelData.routes.length > 0
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredHeight: rail.compact ? 54 : 59
                    text: rail.compact ? "" : modelData.label.toUpperCase()
                    glyphName: modelData.icon
                    font.pixelSize: 21 * Theme.textScale
                    subtle: true
                    alignLeft: !rail.compact
                    selected: rail.currentIndex === index
                    Accessible.name: modelData.label
                    ToolTip.text: modelData.label
                    ToolTip.visible: rail.compact && hovered
                    onClicked: rail.navigate(index)
                }
            }
        }
    }
}
