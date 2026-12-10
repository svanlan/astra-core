import QtQuick
import Astra

Rectangle {
    id: bezel
    property color fill: Theme.panel
    property color edge: Theme.border
    property bool highlighted: false
    property real radius: 14
    property bool sculpted: AppearanceSettings.decorations
    Accessible.ignored: true

    color: highlighted ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.08)
                       : Qt.rgba(fill.r, fill.g, fill.b, 0.72)
    border.width: highlighted ? 1.5 : 1
    border.color: highlighted ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.42)
                              : Qt.rgba(1, 1, 1, 0.09)

    // Subtle top specular hairline for atmospheric depth
    Rectangle {
        visible: bezel.sculpted && parent.width > 40
        anchors.top: parent.top
        anchors.topMargin: 1
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.max(0, parent.width - bezel.radius * 2)
        height: 1
        color: bezel.highlighted ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.35)
                                 : Qt.rgba(1, 1, 1, 0.07)
    }
}
