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
        color: ambient.themeKey === "minimal" ? "#030508" : "#060B12"
    }

    // Bundled Heliopause fine-art backdrop (zero paid dependencies)
    Image {
        anchors.fill: parent
        visible: ambient.themeKey === "heliopause"
        source: visible ? Qt.resolvedUrl("../assets/heliopause.jpg") : ""
        fillMode: Image.PreserveAspectCrop
        opacity: ambient.nightDim ? 0.35 : 0.72
        asynchronous: true
    }

    // Lightweight GPU-safe procedural artwork for Atomic Age / Deep Space / Chronograph
    Canvas {
        id: artCanvas
        anchors.fill: parent
        visible: ambient.themeKey === "atomic" || ambient.themeKey === "deepspace" || ambient.themeKey === "chronograph"
        opacity: ambient.nightDim ? 0.45 : 0.92
        property string activeKey: ambient.themeKey
        onActiveKeyChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, h = height
            if (w <= 0 || h <= 0) return

            // Background atmospheric gradient (keeps upper-left 45% calm dark safe-zone!)
            const bg = ctx.createLinearGradient(0, 0, w, h)
            if (activeKey === "atomic") {
                bg.addColorStop(0.0, "#060B13")
                bg.addColorStop(0.55, "#0B1626")
                bg.addColorStop(1.0, "#1A2535")
            } else if (activeKey === "deepspace") {
                bg.addColorStop(0.0, "#050811")
                bg.addColorStop(0.6, "#101830")
                bg.addColorStop(1.0, "#1E1A36")
            } else {
                bg.addColorStop(0.0, "#070B10")
                bg.addColorStop(1.0, "#101B29")
            }
            ctx.fillStyle = bg
            ctx.fillRect(0, 0, w, h)

            if (activeKey === "atomic" || activeKey === "deepspace") {
                // Focal planet & orbital arcs positioned in lower-right (preserving upper-left safe zone)
                const px = w * 0.72, py = h * 0.56, pr = Math.min(w, h) * 0.20
                // Soft ambient halo
                const glow = ctx.createRadialGradient(px, py, pr * 0.4, px, py, pr * 2.2)
                glow.addColorStop(0.0, activeKey === "atomic" ? "rgba(223,185,129,0.28)" : "rgba(168,153,237,0.32)")
                glow.addColorStop(0.5, "rgba(128,222,244,0.10)")
                glow.addColorStop(1.0, "rgba(6,11,18,0.0)")
                ctx.fillStyle = glow
                ctx.fillRect(0, 0, w, h)

                // Geometric orbital arcs
                ctx.strokeStyle = activeKey === "atomic" ? "rgba(128,222,244,0.38)" : "rgba(168,153,237,0.35)"
                ctx.lineWidth = 1.6
                for (let i = 1; i <= 3; i++) {
                    ctx.beginPath()
                    ctx.ellipse(px - pr * (1.2 + i * 0.45), py - pr * (0.38 + i * 0.14),
                                pr * (2.4 + i * 0.9), pr * (0.76 + i * 0.28))
                    ctx.stroke()
                }

                // Planet sphere
                const pGrad = ctx.createLinearGradient(px - pr, py - pr, px + pr, py + pr)
                if (activeKey === "atomic") {
                    pGrad.addColorStop(0.0, "#DFB981")
                    pGrad.addColorStop(0.55, "#6E5D46")
                    pGrad.addColorStop(1.0, "#121F30")
                } else {
                    pGrad.addColorStop(0.0, "#80DEF4")
                    pGrad.addColorStop(0.5, "#3E4A89")
                    pGrad.addColorStop(1.0, "#0A1020")
                }
                ctx.fillStyle = pGrad
                ctx.beginPath()
                ctx.arc(px, py, pr, 0, Math.PI * 2)
                ctx.fill()

                // Subtle starfield in right half
                ctx.fillStyle = "rgba(241,246,250,0.65)"
                const stars = [[0.58,0.18,2],[0.82,0.14,2.5],[0.91,0.28,1.8],[0.64,0.26,1.5],[0.88,0.78,2],[0.54,0.82,1.6],[0.76,0.88,2.2]]
                for (const s of stars) {
                    ctx.beginPath()
                    ctx.arc(w * s[0], h * s[1], s[2], 0, Math.PI * 2)
                    ctx.fill()
                }
            } else if (activeKey === "chronograph") {
                // Precision horological concentric tick dial on right half
                const cx = w * 0.72, cy = h * 0.50, r = Math.min(w, h) * 0.34
                ctx.strokeStyle = "rgba(181,197,210,0.22)"
                ctx.lineWidth = 1.5
                ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                ctx.beginPath(); ctx.arc(cx, cy, r * 0.76, 0, Math.PI * 2); ctx.stroke()
                for (let t = 0; t < 60; t++) {
                    const ang = (t / 60) * Math.PI * 2 - Math.PI / 2
                    const major = t % 5 === 0
                    const r1 = r * (major ? 0.88 : 0.94), r2 = r
                    ctx.strokeStyle = major ? "rgba(223,185,129,0.75)" : "rgba(128,222,244,0.3)"
                    ctx.lineWidth = major ? 2.4 : 1.0
                    ctx.beginPath()
                    ctx.moveTo(cx + Math.cos(ang) * r1, cy + Math.sin(ang) * r1)
                    ctx.lineTo(cx + Math.cos(ang) * r2, cy + Math.sin(ang) * r2)
                    ctx.stroke()
                }
            }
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
