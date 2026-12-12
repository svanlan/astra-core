import QtQuick
import Astra

// Universal tactile press & flash feedback overlay for ASTRA-KIDS buttons, tiles, and cards.
// Gives children immediate, unmistakable visual confirmation on every touch.
Item {
    id: tap
    anchors.fill: parent
    property Item targetItem: parent
    property real activeRadius: parent && parent.radius !== undefined ? parent.radius : 18
    property real pressedScale: 0.92
    property bool tapEnabled: true
    property bool holdGlow: false
    readonly property bool pressed: ma.pressed
    signal tapped()

    // Luminous press highlight + crisp white rim glow
    Rectangle {
        anchors.fill: parent
        radius: tap.activeRadius
        color: Qt.rgba(1, 1, 1, 0.30)
        border.width: 2.5
        border.color: "#FFFFFF"
        opacity: (ma.pressed || flashHold.running) ? 1.0 : 0.0
        Behavior on opacity {
            NumberAnimation { duration: AppearanceSettings.reducedMotion ? 0 : 120 }
        }
    }

    Timer {
        id: flashHold
        interval: 150
        repeat: false
    }

    Connections {
        target: ma
        function onPressedChanged() {
            if (!tap.targetItem || AppearanceSettings.reducedMotion) return
            scaleAnim.stop()
            scaleAnim.to = ma.pressed ? tap.pressedScale : 1.0
            scaleAnim.start()
        }
    }

    NumberAnimation {
        id: scaleAnim
        target: tap.targetItem
        property: "scale"
        duration: 95
        easing.type: Easing.OutQuad
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        enabled: tap.tapEnabled
        onPressed: flashHold.stop()
        onClicked: {
            flashHold.restart()
            tap.tapped()
        }
    }
}
