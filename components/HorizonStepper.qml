import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// HORIZON 2051 integrated vertical numeric stepper drum with tap-to-step,
// press-and-hold repeat, vertical swipe, wheel scroll, and direct numeric entry.
Item {
    id: root
    property int value: 0
    property int from: 0
    property int to: 59
    property string unitLabel: ""
    property bool activeGlow: false
    property bool editable: true
    property int padDigits: 2

    implicitWidth: 108
    implicitHeight: 164

    Accessible.role: Accessible.SpinBox
    Accessible.name: (unitLabel || "Value") + " " + value

    function setValue(next) {
        const range = to - from + 1
        let v = Math.round(next)
        if (v > to) v = from + ((v - from) % range)
        if (v < from) v = to - ((from - v - 1) % range)
        value = Math.max(from, Math.min(to, v))
    }

    function formatted(v) {
        const s = String(v)
        return padDigits > 1 && s.length < padDigits ? ("0".repeat(padDigits - s.length) + s) : s
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 6

        // Up chevron control
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            radius: 10
            color: upArea.pressed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22) : Qt.rgba(1, 1, 1, 0.04)
            border.width: 1
            border.color: upArea.pressed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.08)

            Text {
                anchors.centerIn: parent
                text: "⌃"
                font.pixelSize: 22
                color: upArea.pressed ? Theme.cyan : Theme.text
            }
            Timer {
                id: upRepeat
                interval: 110
                repeat: true
                onTriggered: root.setValue(root.value + 1)
            }
            MouseArea {
                id: upArea
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.setValue(root.value + 1)
                onPressAndHold: upRepeat.start()
                onReleased: upRepeat.stop()
                onCanceled: upRepeat.stop()
            }
        }

        // Center illuminated digit drum (supports direct numeric typing + vertical swipe + wheel)
        Rectangle {
            id: drum
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 14
            color: (root.activeGlow || digitInput.activeFocus)
                   ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.12)
                   : Qt.rgba(1, 1, 1, 0.045)
            border.width: (root.activeGlow || digitInput.activeFocus) ? 1.5 : 1
            border.color: (root.activeGlow || digitInput.activeFocus)
                          ? Theme.cyan
                          : Qt.rgba(1, 1, 1, 0.11)

            // Vertical swipe & wheel support
            property real dragStartY: 0
            property int dragStartVal: 0

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.SizeVerCursor
                onPressed: mouse => {
                    drum.dragStartY = mouse.y
                    drum.dragStartVal = root.value
                }
                onPositionChanged: mouse => {
                    const deltaSteps = Math.round((drum.dragStartY - mouse.y) / 18)
                    if (deltaSteps !== 0) root.setValue(drum.dragStartVal + deltaSteps)
                }
                onClicked: if (root.editable) { digitInput.forceActiveFocus(); digitInput.selectAll() }
                onWheel: wheel => {
                    root.setValue(root.value + (wheel.angleDelta.y > 0 ? 1 : -1))
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 6
                spacing: 0

                TextInput {
                    id: digitInput
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    enabled: root.editable
                    text: root.formatted(root.value)
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    font.family: Theme.mono
                    font.pixelSize: 40
                    font.weight: Font.Bold
                    color: (root.activeGlow || activeFocus) ? "#FFFFFF" : Theme.text
                    selectionColor: Theme.cyan
                    selectedTextColor: "#050A12"
                    maximumLength: 2
                    inputMethodHints: Qt.ImhDigitsOnly
                    validator: IntValidator { bottom: root.from; top: root.to }
                    onEditingFinished: {
                        const parsed = parseInt(text, 10)
                        if (!isNaN(parsed)) root.setValue(parsed)
                        text = root.formatted(root.value)
                    }
                    Connections {
                        target: root
                        function onValueChanged() {
                            if (!digitInput.activeFocus) digitInput.text = root.formatted(root.value)
                        }
                    }
                }

                TerminalText {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.bottomMargin: 4
                    visible: root.unitLabel !== ""
                    text: root.unitLabel
                    font.pixelSize: 10
                    font.letterSpacing: 1.6
                    color: (root.activeGlow || digitInput.activeFocus) ? Theme.cyan : Theme.muted
                }
            }
        }

        // Down chevron control
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            radius: 10
            color: downArea.pressed ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22) : Qt.rgba(1, 1, 1, 0.04)
            border.width: 1
            border.color: downArea.pressed ? Theme.cyan : Qt.rgba(1, 1, 1, 0.08)

            Text {
                anchors.centerIn: parent
                text: "⌄"
                font.pixelSize: 22
                color: downArea.pressed ? Theme.cyan : Theme.text
            }
            Timer {
                id: downRepeat
                interval: 110
                repeat: true
                onTriggered: root.setValue(root.value - 1)
            }
            MouseArea {
                id: downArea
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.setValue(root.value - 1)
                onPressAndHold: downRepeat.start()
                onReleased: downRepeat.stop()
                onCanceled: downRepeat.stop()
            }
        }
    }
}
