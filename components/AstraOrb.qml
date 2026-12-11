pragma ComponentBehavior: Bound
import QtQuick
import Astra

// PROJECT HORIZON — Living 2051 Neural / Orbital Intelligence Presence for ASTRA
// Fire HD 10 / Android 9 GPU-safe (pure Qt Quick transforms & lightweight gradients).
// Always smoothly animated in idle (planetary/orbital telemetry), accelerating & shifting
// energy across listening | reasoning | speaking | executing | alert states.
Item {
    id: orb
    property string stateName: "idle"
    property bool compact: false
    property real level: 0.0

    implicitWidth: compact ? 44 : 124
    implicitHeight: compact ? 44 : 124

    readonly property bool isIdle: stateName === "idle" || stateName === "" || stateName === "offline"
    readonly property color primaryColor: stateName === "alert" ? Theme.critical
                                        : stateName === "executing" ? Theme.champagne
                                        : stateName === "reasoning" ? Theme.violet
                                        : stateName === "speaking" ? Theme.cyan
                                        : stateName === "offline" ? Theme.muted
                                        : Theme.glacier
    readonly property color secondaryColor: stateName === "alert" ? Theme.champagne
                                          : stateName === "speaking" ? Theme.violet
                                          : stateName === "listening" ? Theme.champagne
                                          : stateName === "reasoning" ? Theme.cyan
                                          : Theme.violet
    readonly property color tertiaryColor: stateName === "alert" ? Theme.critical : Theme.champagne
    readonly property string statusText: stateName === "listening" ? "Listening"
                                       : stateName === "reasoning" ? "Reasoning"
                                       : stateName === "speaking" ? "Speaking"
                                       : stateName === "executing" ? "Executing"
                                       : stateName === "alert" ? "Alert"
                                       : stateName === "offline" ? "Offline"
                                       : "Ready"

    Accessible.role: Accessible.Indicator
    Accessible.name: "ASTRA status: " + statusText

    // 1. Soft atmospheric radial aura behind the orbital system
    Rectangle {
        id: aura
        anchors.centerIn: parent
        width: parent.width * 1.12
        height: parent.height * 1.12
        radius: width / 2
        color: Qt.rgba(orb.primaryColor.r, orb.primaryColor.g, orb.primaryColor.b, orb.isIdle ? 0.14 : 0.28)
        scale: 1.0 + Math.min(0.18, orb.level * 0.22)
        Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutQuad } }
        Behavior on color { ColorAnimation { duration: 350 } }

        SequentialAnimation on opacity {
            running: Theme.motion && orb.visible
            loops: Animation.Infinite
            NumberAnimation {
                to: orb.isIdle ? 0.85 : 1.0
                duration: orb.isIdle ? 2400 : orb.stateName === "alert" ? 380 : 750
                easing.type: Easing.InOutSine
            }
            NumberAnimation {
                to: orb.isIdle ? 0.35 : 0.55
                duration: orb.isIdle ? 2400 : orb.stateName === "alert" ? 380 : 750
                easing.type: Easing.InOutSine
            }
        }
    }

    // 2. Expanding radar/sonar pulse ring (active or gentle idle heartbeat)
    Rectangle {
        id: pulseWave
        anchors.centerIn: parent
        width: parent.width * 0.58
        height: width
        radius: width / 2
        color: "transparent"
        border.width: orb.compact ? 1 : 1.5
        border.color: orb.primaryColor
        visible: Theme.motion && orb.visible && orb.stateName !== "offline"

        ParallelAnimation {
            running: pulseWave.visible
            loops: Animation.Infinite
            NumberAnimation {
                target: pulseWave; property: "scale"
                from: 0.72; to: orb.isIdle ? 1.58 : 1.85
                duration: orb.isIdle ? 3600 : orb.stateName === "alert" ? 700 : 1250
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: pulseWave; property: "opacity"
                from: orb.isIdle ? 0.42 : 0.78; to: 0.0
                duration: orb.isIdle ? 3600 : orb.stateName === "alert" ? 700 : 1250
                easing.type: Easing.OutQuad
            }
        }
    }

    // 3. Outer planetary orbital ring (slow clockwise orbit with 2 glowing nodes)
    Item {
        id: outerOrbit
        anchors.centerIn: parent
        width: parent.width * 0.96
        height: width

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "transparent"
            border.width: orb.compact ? 1 : 1.5
            border.color: Qt.rgba(orb.primaryColor.r, orb.primaryColor.g, orb.primaryColor.b, orb.isIdle ? 0.34 : 0.65)
        }
        // Primary satellite node
        Rectangle {
            width: orb.compact ? 5 : 8; height: width; radius: width / 2
            color: orb.primaryColor
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top; anchors.topMargin: -height / 2
            Rectangle {
                anchors.centerIn: parent; width: parent.width * 2.1; height: width; radius: width / 2
                color: Qt.rgba(orb.primaryColor.r, orb.primaryColor.g, orb.primaryColor.b, 0.28)
            }
        }
        // Opposite micro-satellite node
        Rectangle {
            visible: !orb.compact
            width: 5; height: 5; radius: 2.5
            color: orb.tertiaryColor
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: -height / 2
        }

        RotationAnimation on rotation {
            running: Theme.motion && orb.visible && orb.stateName !== "offline"
            from: 0; to: 360
            duration: orb.stateName === "reasoning" ? 3200
                    : orb.stateName === "executing" ? 2200
                    : orb.stateName === "listening" || orb.stateName === "speaking" ? 4800
                    : 14000
            loops: Animation.Infinite
        }
    }

    // 4. Mid counter-rotating inclined elliptical orbital ring
    Item {
        id: midOrbit
        anchors.centerIn: parent
        width: parent.width * 0.78
        height: width
        transform: Scale { origin.x: midOrbit.width / 2; origin.y: midOrbit.height / 2; xScale: 1.0; yScale: 0.72 }

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "transparent"
            border.width: orb.compact ? 1.2 : 2.0
            border.color: Qt.rgba(orb.secondaryColor.r, orb.secondaryColor.g, orb.secondaryColor.b, orb.isIdle ? 0.48 : 0.85)
        }
        Rectangle {
            width: orb.compact ? 4 : 7; height: width; radius: width / 2
            color: orb.secondaryColor
            anchors.verticalCenter: parent.verticalCenter
            anchors.right: parent.right; anchors.rightMargin: -width / 2
        }

        RotationAnimation on rotation {
            running: Theme.motion && orb.visible && orb.stateName !== "offline"
            from: 360; to: 0
            duration: orb.stateName === "reasoning" ? 2100
                    : orb.stateName === "executing" ? 1500
                    : orb.stateName === "listening" || orb.stateName === "speaking" ? 3100
                    : 9200
            loops: Animation.Infinite
        }
    }

    // 5. Inner fast gyroscopic ring
    Item {
        id: innerOrbit
        visible: !orb.compact
        anchors.centerIn: parent
        width: parent.width * 0.56
        height: width
        transform: Scale { origin.x: innerOrbit.width / 2; origin.y: innerOrbit.height / 2; xScale: 0.76; yScale: 1.0 }

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "transparent"
            border.width: 1.5
            border.color: Qt.rgba(orb.tertiaryColor.r, orb.tertiaryColor.g, orb.tertiaryColor.b, orb.isIdle ? 0.36 : 0.76)
        }
        Rectangle {
            width: 5; height: 5; radius: 2.5
            color: Theme.text
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top; anchors.topMargin: -height / 2
        }

        RotationAnimation on rotation {
            running: Theme.motion && orb.visible && !orb.compact && orb.stateName !== "offline"
            from: 0; to: 360
            duration: orb.stateName === "reasoning" ? 1600
                    : orb.stateName === "speaking" ? 2000
                    : 6400
            loops: Animation.Infinite
        }
    }

    // 6. Luminous breathing core + specular nucleus
    Rectangle {
        id: coreSphere
        anchors.centerIn: parent
        width: parent.width * (orb.compact ? 0.42 : 0.34)
        height: width
        radius: width / 2
        color: orb.primaryColor
        scale: 1.0 + Math.min(0.24, orb.level * 0.28)
        Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutQuad } }
        Behavior on color { ColorAnimation { duration: 300 } }

        SequentialAnimation on opacity {
            running: Theme.motion && orb.visible
            loops: Animation.Infinite
            NumberAnimation { to: 1.0; duration: orb.isIdle ? 1900 : 520; easing.type: Easing.InOutSine }
            NumberAnimation { to: 0.72; duration: orb.isIdle ? 1900 : 520; easing.type: Easing.InOutSine }
        }

        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.54
            height: width
            radius: width / 2
            color: Theme.text
            opacity: 0.92
        }
    }
}
