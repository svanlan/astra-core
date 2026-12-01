import QtQuick
import Astra
Text {
    property bool micro: false
    property bool technical: false
    color: micro ? Theme.muted : Theme.text
    font.family: technical ? Theme.mono : Theme.sans
    font.pixelSize: micro ? Theme.caption : Theme.body
    font.letterSpacing: micro ? 0.8 : 0
    textFormat: Text.PlainText
    Accessible.role: Accessible.StaticText
    Accessible.name: text
}
