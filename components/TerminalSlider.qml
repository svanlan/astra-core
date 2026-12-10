import QtQuick
import QtQuick.Controls.Basic
import Astra

Slider {
    id: control
    implicitHeight: Theme.touch
    live: true
    leftPadding: 14
    rightPadding: 14

    background: Rectangle {
        x: control.leftPadding
        y: (control.height - height) / 2
        width: control.availableWidth
        height: 6
        radius: 3
        color: Qt.rgba(1, 1, 1, 0.10)

        Rectangle {
            width: control.visualPosition * parent.width
            height: parent.height
            radius: 3
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.cyan }
                GradientStop { position: 1.0; color: Theme.accent }
            }
        }
    }

    handle: Item {
        x: control.leftPadding + control.visualPosition * control.availableWidth - width / 2
        y: (control.height - height) / 2
        width: 28
        height: 28
        Rectangle {
            anchors.fill: parent
            radius: 14
            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, control.pressed ? 0.30 : 0.16)
            visible: AppearanceSettings.decorations
        }
        Rectangle {
            anchors.centerIn: parent
            width: 18
            height: 18
            radius: 9
            color: "#F3F8FC"
            border.color: control.visualFocus ? Theme.cyan : Theme.cyan
            border.width: control.visualFocus ? 2 : 1.5
        }
    }

    opacity: enabled ? 1 : 0.45
}
