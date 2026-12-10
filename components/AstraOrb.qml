pragma ComponentBehavior: Bound
import QtQuick
import Astra

// Fire HD 10 / Android 9 GPU-safe animated visual identity for ASTRA.
// Supports 6 operational states: idle | listening | reasoning | speaking | executing | alert
Item {
    id: orb
    property string stateName: "idle"
    property bool compact: false
    property real level: 0.0

    implicitWidth: compact ? 44 : 116
    implicitHeight: compact ? 44 : 116

    readonly property color primaryColor: stateName === "alert" ? Theme.critical
                                        : stateName === "executing" ? Theme.champagne
                                        : stateName === "reasoning" ? Theme.violet
                                        : Theme.glacier
    readonly property color secondaryColor: stateName === "alert" ? Theme.champagne
                                          : stateName === "speaking" ? Theme.violet
                                          : stateName === "listening" ? Theme.glacier
                                          : Theme.violet
    readonly property string statusText: stateName === "listening" ? "Listening"
                                       : stateName === "reasoning" ? "Thinking"
                                       : stateName === "speaking" ? "Speaking"
                                       : stateName === "executing" ? "Running action"
                                       : stateName === "alert" ? "Alert"
                                       : "Ready"

    Accessible.role: Accessible.Indicator
    Accessible.name: "ASTRA status: " + statusText

    // Outer breathing halo
    Rectangle {
        id: outerHalo
        anchors.centerIn: parent
        width: parent.width
        height: parent.height
        radius: width / 2
        color: "transparent"
        border.width: orb.compact ? 1.5 : 2
        border.color: orb.primaryColor
        opacity: orb.stateName === "idle" ? 0.36 : 0.72
        scale: 1.0 + Math.min(0.14, orb.level * 0.14)

        SequentialAnimation on opacity {
            running: Theme.motion && orb.visible
            loops: Animation.Infinite
            NumberAnimation {
                to: orb.stateName === "idle" ? 0.58 : 0.95
                duration: orb.stateName === "idle" ? 2800 : orb.stateName === "alert" ? 450 : 900
                easing.type: Easing.InOutSine
            }
            NumberAnimation {
                to: orb.stateName === "idle" ? 0.24 : 0.42
                duration: orb.stateName === "idle" ? 2800 : orb.stateName === "alert" ? 450 : 900
                easing.type: Easing.InOutSine
            }
        }
    }

    // Middle orbital ring
    Rectangle {
        id: midRing
        anchors.centerIn: parent
        width: parent.width * 0.76
        height: parent.height * 0.76
        radius: width / 2
        color: "transparent"
        border.width: orb.compact ? 1.5 : 2.5
        border.color: orb.secondaryColor
        opacity: orb.stateName === "reasoning" || orb.stateName === "speaking" ? 0.85 : 0.52

        Rectangle {
            width: orb.compact ? 5 : 8
            height: width
            radius: width / 2
            color: orb.primaryColor
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            anchors.topMargin: -height / 2
        }

        RotationAnimation on rotation {
            running: Theme.motion && orb.visible && orb.stateName !== "idle"
            from: 0; to: 360
            duration: orb.stateName === "reasoning" ? 1800 : orb.stateName === "executing" ? 1200 : 3200
            loops: Animation.Infinite
        }
    }

    // Luminous geometric core
    Rectangle {
        anchors.centerIn: parent
        width: parent.width * 0.44
        height: parent.height * 0.44
        radius: width / 2
        color: orb.primaryColor
        opacity: orb.stateName === "idle" ? 0.82 : 0.96
    }

    Rectangle {
        anchors.centerIn: parent
        width: parent.width * 0.22
        height: parent.height * 0.22
        radius: width / 2
        color: Theme.text
        opacity: 0.9
    }
}
