pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import Astra

ComboBox {
    id: control
    implicitHeight: Theme.touch
    font.family: Theme.sans
    font.pixelSize: Theme.body
    leftPadding: 14
    rightPadding: 38

    contentItem: TerminalText {
        text: control.displayText
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    indicator: TerminalText {
        x: control.width - width - 14
        y: (control.height - height) / 2
        text: "⌄"
        color: Theme.cyan
    }
    background: Rectangle {
        radius: 12
        color: control.down ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.10) : Qt.rgba(1, 1, 1, 0.04)
        border.width: control.visualFocus || control.down ? 1.5 : 1
        border.color: control.visualFocus || control.down ? Theme.cyan : Qt.rgba(1, 1, 1, 0.12)
    }
    popup.background: Rectangle {
        radius: 14
        color: "#0C1520"
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.30)
    }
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
            color: option.highlighted ? Theme.cyan : Theme.text
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 10
            color: option.highlighted ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14) : "transparent"
        }
    }
}
