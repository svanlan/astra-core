import QtQuick
import QtQuick.Controls.Basic
import Astra

Switch {
    id: control
    implicitHeight: Theme.touch
    spacing: 10
    Accessible.name: text
    padding: 0

    contentItem: TerminalText {
        text: control.text
        rightPadding: control.indicator.width + control.spacing
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    indicator: Rectangle {
        x: control.width - width
        y: (control.height - height) / 2
        implicitWidth: 50
        implicitHeight: 28
        radius: 12
        color: control.checked ? Theme.accentFill : Theme.rail
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.cyan : control.checked ? Theme.accent : Theme.controlBorder

        Rectangle {
            x: control.checked ? parent.width - width - 4 : 4
            y: 4
            width: 20
            height: 20
            radius: 10
            color: control.checked ? Theme.accent : Theme.muted
        }
    }
}
