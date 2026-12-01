import QtQuick
import QtQuick.Layouts
import Astra

ColumnLayout {
    id: row
    property bool compact: false
    required property string label
    required property int confirmedValue
    required property string confirmedLabel
    signal commit(int value)
    spacing: 0

    TerminalText {
        visible: !row.compact
        micro: true
        text: row.label.toUpperCase() + "  /  " + (slider.pressed ? slider.value + "%" : row.confirmedLabel)
    }
    TerminalSlider {
        id: slider
        Layout.fillWidth: true
        Accessible.name: row.label
        from: 0
        to: 100
        stepSize: 1
        value: row.confirmedValue
        property bool movedDuringPress: false
        property int pendingValue: 0

        onMoved: {
            pendingValue = Math.round(value)
            if (pressed)
                movedDuringPress = true
            else {
                row.commit(pendingValue)
                value = Qt.binding(() => row.confirmedValue)
            }
        }
        onPressedChanged: {
            if (!pressed && movedDuringPress) {
                movedDuringPress = false
                row.commit(pendingValue)
                value = Qt.binding(() => row.confirmedValue)
            }
        }
    }
}
