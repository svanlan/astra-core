import QtQuick
import QtQuick.Controls.Basic
import Astra
Dialog {
    id: dialog
    padding: Theme.padding
    font.family: Theme.sans
    palette.window: Theme.panel
    palette.windowText: Theme.text
    palette.text: Theme.text
    palette.button: Theme.surface
    palette.buttonText: Theme.text
    palette.highlight: Theme.cyan
    background: InstrumentFrame { highlighted: true }
    Overlay.modal: Rectangle { color: Theme.overlay }
}
