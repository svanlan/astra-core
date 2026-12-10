import QtQuick
import QtQuick.Controls.Basic
import Astra

Dialog {
    id: dialog
    padding: Theme.padding + 4
    font.family: Theme.sans
    palette.window: "#0B131E"
    palette.windowText: Theme.text
    palette.text: Theme.text
    palette.button: Theme.surface
    palette.buttonText: Theme.text
    palette.highlight: Theme.cyan
    background: Rectangle {
        radius: 18
        color: "#0A121C"
        border.width: 1
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
    }
    Overlay.modal: Rectangle { color: Qt.rgba(0.02, 0.04, 0.07, 0.78) }
}
