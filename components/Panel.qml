import QtQuick
import QtQuick.Controls.Basic
import Astra
Pane {
    id: panel
    property bool highlighted: false
    padding: Theme.padding
    background: InstrumentFrame {
        fill: Theme.panel
        edge: panel.highlighted ? Theme.accentEdge : Theme.border
        highlighted: panel.highlighted
    }
}
