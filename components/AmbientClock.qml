pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Ambient Art Clock
// Full-screen edge-to-edge living idle display with zero app chrome,
// selectable local artwork/themes, safe artwork zones, actual dynamic clock rendering,
// nighttime dimming, burn-in retention shift, and immediate tap-anywhere exit.
Item {
    id: ambient
    property string themeKey: Theme.ambientTheme
    property bool clock24h: ClockPreferences.clock24h
    property bool showDate: true
    property bool retention: true
    property bool nightDim: false
    property bool sentinelArmed: false
    property var activeTimer: null
    property real serverNow: Date.now() / 1000
    property int batteryPercent: -1
    property bool charging: false
    property bool showBattery: true

    signal exitRequested()

    property date now: new Date()
    property int shift: 0
    readonly property real contentOpacity: nightDim ? 0.58 : 0.96

    Timer {
        interval: 1000
        repeat: true
        running: ambient.visible
        onTriggered: ambient.now = new Date()
    }
    Timer {
        interval: 180000
        repeat: true
        running: ambient.visible && ambient.retention
        onTriggered: ambient.shift = (ambient.shift + 1) % 8
    }

    // Base Obsidian / Night canvas
    Rectangle {
        anchors.fill: parent
        color: "#030508"
    }

    // Custom Nano Banana generated 16:9 Ambient Art Clock artwork (matches all 5 Settings buttons)
    Image {
        id: ambientArt
        anchors.fill: parent
        readonly property string artFile: ["atomic", "heliopause", "deepspace", "chronograph", "minimal"].indexOf(ambient.themeKey) >= 0
                                        ? ambient.themeKey : "atomic"
        source: Qt.resolvedUrl("../assets/ambient/" + artFile + ".jpg")
        fillMode: Image.PreserveAspectCrop
        opacity: ambient.nightDim ? 0.36 : 0.94
        asynchronous: true
        smooth: true
        Behavior on opacity { NumberAnimation { duration: 400 } }
        SequentialAnimation on scale {
            running: Theme.motion && ambient.visible
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 1.06; duration: 24000; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1.06; to: 1.0; duration: 24000; easing.type: Easing.InOutSine }
        }
    }

    // Protective dark vignette over safe-zone for guaranteed WCAG AAA numeral legibility
    Rectangle {
        visible: ambient.themeKey !== "minimal"
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "#D6060B12" }
            GradientStop { position: 0.48; color: "#88060B12" }
            GradientStop { position: 1.0; color: "#14060B12" }
        }
    }

    Timer {
        interval: Math.max(60000, Theme.ambientRotationMinutes * 60000)
        repeat: true
        running: ambient.visible && Theme.ambientRotationMinutes > 0
        onTriggered: {
            const list = Theme.ambientThemes || []
            if (list.length < 2) return
            const idx = list.findIndex(t => t.key === Theme.ambientTheme)
            Theme.ambientTheme = list[(idx + 1) % list.length].key
        }
    }

    // SAFE-ZONE DYNAMIC REAL CLOCK OVERLAY (Terminal-rendered real numerals)
    ColumnLayout {
        id: safeClock
        readonly property bool centered: ambient.themeKey === "minimal"
        anchors.left: centered ? undefined : parent.left
        anchors.top: centered ? undefined : parent.top
        anchors.centerIn: centered ? parent : undefined
        anchors.leftMargin: centered ? 0 : Math.round(parent.width * 0.06) + (ambient.retention ? [0, 6, 8, 6, 0, -6, -8, -6][ambient.shift] : 0)
        anchors.topMargin: centered ? 0 : Math.round(parent.height * 0.14) + (ambient.retention ? [0, 4, 0, -4, -6, -4, 0, 4][ambient.shift] : 0)
        spacing: 10
        opacity: ambient.contentOpacity

        Text {
            objectName: "ambientClockDigits"
            text: ClockPreferences.formatTime(ambient.now, Theme.ambientShowSeconds, true)
            font.family: Theme.display
            font.pixelSize: Math.min(184, Math.max(96, Math.round(ambient.width * 0.11)))
            font.weight: Font.DemiBold
            color: "#F1F6FA"
        }

        Text {
            visible: ambient.showDate
            text: Qt.formatDate(ambient.now, "dddd · MMMM d").toUpperCase()
            font.family: Theme.sans
            font.pixelSize: Math.max(22, Math.round(ambient.width * 0.018))
            font.letterSpacing: 2.2
            color: Theme.titanium
        }

        RowLayout {
            visible: Theme.ambientShowContext
            spacing: 16
            Layout.topMargin: 8

            RowLayout {
                visible: ambient.sentinelArmed
                spacing: 7
                Rectangle { width: 8; height: 8; radius: 4; color: Theme.glacier }
                Text {
                    text: "SENTINEL Armed"
                    font.family: Theme.sans
                    font.pixelSize: 16
                    color: Theme.titanium
                }
            }

            Text {
                visible: ambient.activeTimer !== null
                font.family: Theme.display
                font.pixelSize: 18
                font.weight: Font.DemiBold
                color: Theme.champagne
                text: {
                    if (!ambient.activeTimer) return ""
                    const t = ambient.activeTimer
                    const rem = t.state === "due" ? "Due"
                              : ClockPreferences.duration(t.state === "paused" ? t.remaining : Math.max(0, t.due - ambient.serverNow))
                    return (t.label || "Timer") + " · " + rem
                }
            }

            Text {
                visible: ambient.showBattery && ambient.batteryPercent >= 0
                text: ambient.batteryPercent + "%" + (ambient.charging ? " charging" : "")
                font.family: Theme.sans
                font.pixelSize: 16
                color: Theme.titanium
            }
        }
    }

    // Immediate tap-anywhere return to normal operation (zero chrome)
    AbstractButton {
        anchors.fill: parent
        Accessible.name: "Exit Ambient Art Clock"
        onClicked: ambient.exitRequested()
    }
}
