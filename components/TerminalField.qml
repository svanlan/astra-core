import QtQuick
import QtQuick.Controls.Basic
import Astra

TextField {
    id: field
    implicitHeight: Theme.touch
    color: Theme.text
    placeholderTextColor: Theme.muted
    selectionColor: Theme.cyan
    selectedTextColor: Theme.background
    font.family: Theme.sans
    font.pixelSize: Theme.body
    padding: 14
    selectByMouse: true

    background: Rectangle {
        radius: 12
        color: field.activeFocus ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.08) : Qt.rgba(1, 1, 1, 0.04)
        border.width: field.activeFocus ? 1.5 : 1
        border.color: field.activeFocus ? Theme.cyan : Qt.rgba(1, 1, 1, 0.12)
    }

    opacity: enabled ? 1 : 0.5
}
