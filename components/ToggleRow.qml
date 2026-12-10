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
        implicitWidth: 52
        implicitHeight: 28
        radius: 14
        color: control.checked ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24) : Qt.rgba(1, 1, 1, 0.06)
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.cyan
                    : control.checked ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65)
                    : Qt.rgba(1, 1, 1, 0.16)

        Rectangle {
            x: control.checked ? parent.width - width - 4 : 4
            y: 4
            width: 20
            height: 20
            radius: 10
            color: control.checked ? Theme.cyan : Theme.muted
            Behavior on x { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
        }
    }
}
