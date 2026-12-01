import QtQuick
import QtQuick.Layouts
import Astra

RowLayout {
    id: tag
    required property string text
    property color indicator: Theme.phosphor
    spacing: 7

    Rectangle {
        Layout.preferredWidth: 6
        Layout.preferredHeight: 6
        rotation: 45
        color: tag.indicator
    }
    TerminalText {
        micro: true
        color: tag.indicator
        text: tag.text
    }
}
