pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import Astra

ComboBox {
    id: control
    implicitHeight: Theme.touch
    font.family: Theme.sans
    font.pixelSize: Theme.body
    leftPadding: 12
    rightPadding: 36
    contentItem: TerminalText {
        text: control.displayText
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    indicator: TerminalText {
        x: control.width - width - 13
        y: (control.height - height) / 2
        text: "⌄"
        color: Theme.accent
    }
    background: InstrumentFrame { fill: Theme.rail; edge: control.visualFocus ? Theme.cyan : Theme.border; highlighted: control.down }
    delegate: ItemDelegate {
        id: option
        required property string modelData
        required property int index
        width: control.width
        height: Theme.touch
        highlighted: control.highlightedIndex === index
        text: modelData
        contentItem: TerminalText {
            text: option.text
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            color: option.highlighted ? Theme.accentFill : Theme.panel
            border.color: option.highlighted ? Theme.accentEdge : Theme.controlBorder
        }
    }
}
