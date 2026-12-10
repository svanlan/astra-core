import QtQuick
import Astra

// HORIZON 2051 luminous progress bar with Glacier-to-Violet/Champagne fill.
Rectangle {
    id: bar
    property real progress: 0.0 // 0.0 .. 1.0
    property color startColor: Theme.cyan
    property color endColor: Theme.violet
    readonly property real clamped: Math.max(0.0, Math.min(1.0, progress))

    implicitHeight: 8
    radius: height / 2
    color: Qt.rgba(1, 1, 1, 0.08)
    clip: true

    Rectangle {
        height: parent.height
        width: Math.max(bar.clamped > 0 ? parent.height : 0, parent.width * bar.clamped)
        radius: parent.radius
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: bar.startColor }
            GradientStop { position: 1.0; color: bar.endColor }
        }
        Behavior on width { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
    }
}
