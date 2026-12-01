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
    background: InstrumentFrame { fill: field.activeFocus ? "#14232C" : "#101D26"; edge: field.activeFocus ? Theme.cyan : "#476170" }

    opacity: enabled ? 1 : 0.55
}
