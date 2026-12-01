pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Item {
    id: header
    required property var core
    property string section: "COMMAND"
    property real brandWidth: 250
    property bool compact: width < 720
    signal assistantRequested
    signal searchRequested
    signal settingsRequested
    signal displayRequested
    signal homeRequested
    implicitHeight: Theme.touch + (compact ? 8 : 14)
    readonly property bool microphoneActive: VoiceController.recording || VoiceController.handsFree.active
    Canvas {
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c=getContext("2d");c.reset();const w=width,h=height,b=header.brandWidth
            const g=c.createLinearGradient(0,0,0,h)
            g.addColorStop(0,"#20313B");g.addColorStop(0.08,"#0D171D");g.addColorStop(0.5,"#03080C");g.addColorStop(1,"#081218")
            c.beginPath();c.roundedRect(1,1,w-2,h-2,11,11);c.fillStyle=g;c.fill();c.strokeStyle="#47606F";c.lineWidth=1.4;c.stroke()
            c.beginPath();c.moveTo(10,4);c.lineTo(b+22,4);c.lineTo(b-13,h-4);c.lineTo(10,h-4)
            c.strokeStyle="#ABC0C7";c.lineWidth=1.5;c.stroke()
            c.beginPath();c.moveTo(b+27,6);c.lineTo(b-7,h-6);c.strokeStyle="#1D3746";c.lineWidth=2;c.stroke()
            c.beginPath();c.moveTo(b+40,3);c.lineTo(w-20,3);c.strokeStyle="#213842";c.lineWidth=1;c.stroke()
        }
    }
    AbstractButton {
        width: header.brandWidth-10; height: parent.height
        leftPadding: 7
        Accessible.name: "ASTRA command screen"
        onClicked: header.homeRequested()
        contentItem: RowLayout {
            anchors.centerIn: parent
            spacing: 8
            Glyph { Layout.preferredWidth: header.compact ? 32 : 40; Layout.preferredHeight: header.compact ? 32 : 40; name: "mark"; ink: Theme.accent }
            Text { visible: !header.compact; text:"ASTRA"; font.family: Theme.display; font.pixelSize: 41; font.letterSpacing: 3; color: Theme.text }
        }
    }
    RowLayout {
        anchors.left: parent.left; anchors.leftMargin: header.brandWidth+18
        anchors.right: parent.right; anchors.rightMargin: header.compact ? 8 : 18
        anchors.top: parent.top; anchors.bottom: parent.bottom
        spacing: header.compact ? 4 : 12
        TerminalText { Layout.fillWidth: true; text: header.section; font.pixelSize: header.compact ? 21 : 26; font.weight: Font.DemiBold; elide: Text.ElideRight }
        IconControl {
            objectName: "compactAiLauncher"
            glyphName: "voice"
            Accessible.name: "Open compact AI"
            Accessible.description: header.microphoneActive ? "Microphone active" : "Microphone inactive"
            onClicked: header.assistantRequested()
            Rectangle {
                objectName: "microphoneStatusDot"
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 6
                width: 8; height: 8; radius: 4
                color: header.microphoneActive ? Theme.success : Theme.muted
                Accessible.ignored: true
            }
        }
        Button {
            id: outputButton
            readonly property var media: VoiceController.media
            readonly property var devices: media.outputs || []
            readonly property int activeIndex: media.outputIndex
            readonly property string activeName: (activeIndex >= 0 && activeIndex < devices.length)
                ? devices[activeIndex] : "Audio Output"
            readonly property bool isBluetooth: /bluetooth|bt|headset|speaker|airpods|buds|jbl|bose|sony|anker|soundcore/i.test(activeName)
            implicitHeight: Theme.touch - 8
            implicitWidth: header.compact ? Theme.touch - 4 : Math.min(170, btRow.implicitWidth + 18)
            hoverEnabled: true
            Accessible.name: "Select Bluetooth or audio output: " + activeName
            onClicked: outputPopup.visible ? outputPopup.close() : outputPopup.open()
            background: Rectangle {
                radius: 8
                color: outputButton.down || outputPopup.visible ? "#18303D" : (outputButton.isBluetooth ? "#0C2736" : "#0B161D")
                border.color: outputButton.isBluetooth || outputPopup.visible ? Theme.cyan : "#3A5463"
            }
            contentItem: RowLayout {
                id: btRow
                anchors.centerIn: parent
                spacing: 5
                Glyph {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16
                    name: "bluetooth"
                    ink: outputButton.isBluetooth ? Theme.cyan : Theme.text
                }
                TerminalText {
                    visible: !header.compact
                    Layout.maximumWidth: 120
                    text: outputButton.activeName
                    font.pixelSize: 13
                    color: outputButton.isBluetooth ? Theme.cyan : Theme.text
                    elide: Text.ElideRight
                }
            }
            Popup {
                id: outputPopup
                x: Math.min(0, outputButton.width - width)
                y: outputButton.height + 6
                width: 280
                padding: 10
                modal: true
                focus: true
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
                background: Rectangle {
                    radius: 11
                    color: "#09151C"
                    border.color: Theme.cyan
                }
                contentItem: ColumnLayout {
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Glyph { width: 16; height: 16; name: "bluetooth"; ink: Theme.cyan }
                        TerminalText {
                            Layout.fillWidth: true
                            text: "Audio Output"
                            font.family: Theme.display
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#1C3542" }
                    Repeater {
                        model: outputButton.devices
                        delegate: Rectangle {
                            id: devRow
                            required property string modelData
                            required property int index
                            readonly property bool selected: index === outputButton.activeIndex
                            Layout.fillWidth: true
                            implicitHeight: 40
                            radius: 7
                            color: devMouse.pressed ? "#1C3542" : selected ? "#0E2D3D" : "transparent"
                            border.color: selected ? Theme.cyan : "transparent"
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                spacing: 8
                                Rectangle {
                                    width: 8; height: 8; radius: 4
                                    color: devRow.selected ? Theme.cyan : Theme.muted
                                }
                                TerminalText {
                                    Layout.fillWidth: true
                                    text: devRow.modelData
                                    font.pixelSize: 14
                                    color: devRow.selected ? Theme.cyan : Theme.text
                                    elide: Text.ElideRight
                                }
                            }
                            MouseArea {
                                id: devMouse
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    outputButton.media.selectOutput(devRow.index)
                                    outputPopup.close()
                                }
                            }
                        }
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        visible: outputButton.devices.length === 0
                        text: "No audio output devices found."
                        color: Theme.muted
                        font.pixelSize: 13
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        text: "Connect paired Bluetooth speakers in Android Settings if not listed."
                        color: Theme.muted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
        TerminalButton {
            text: header.compact ? "" : "Search"
            glyphName: "search"
            Accessible.name: "Global search"
            onClicked: header.searchRequested()
        }
        IconControl { glyphName: "settings"; Accessible.name: "Open settings"; onClicked: header.settingsRequested() }
        TerminalText { visible: header.width>=1100; text: header.core.terminalName.toUpperCase(); font.pixelSize: 16; color: Theme.muted; Layout.maximumWidth: 160; elide: Text.ElideRight }
        Rectangle {
            implicitWidth: stateLabel.implicitWidth+18; implicitHeight: 25
            color: header.core.connected ? "#06301D" : "#3A240B"
            border.color: header.core.connected ? "#20C86D" : "#DB9E4B"; radius: 9
            TerminalText { id: stateLabel; anchors.centerIn: parent; text: header.core.connected ? "ONLINE" : "OFFLINE"; font.pixelSize: 16; font.weight: Font.DemiBold; color: header.core.connected ? "#39F59A" : Theme.warning }
        }
        Rectangle { visible: header.width>=850; width: 1; Layout.preferredHeight: 34; color: "#263A45" }
        RowLayout {
            visible: tabletStatus.batteryPercent >= 0
            spacing: 4
            readonly property color ink: tabletStatus.batteryPercent <= 15 ? "#FF505F"
                : tabletStatus.batteryPercent <= 25 ? "#FF9E42" : Theme.success
            Accessible.role: Accessible.Button
            Accessible.name: qsTr("Battery %1 percent, %2").arg(tabletStatus.batteryPercent)
                .arg(tabletStatus.charging ? qsTr("charging") : qsTr("not charging"))
            Accessible.onPressAction: header.displayRequested()
            TapHandler { onTapped: header.displayRequested() }
            Rectangle {
                Layout.preferredWidth: 24; Layout.preferredHeight: 14
                color: "transparent"; radius: 3; border.width: 1; border.color: parent.ink
                Rectangle {
                    anchors.left: parent.left; anchors.leftMargin: 3; anchors.verticalCenter: parent.verticalCenter
                    width: Math.round(18 * tabletStatus.batteryPercent / 100); height: 8; radius: 1
                    color: parent.parent.ink
                }
                Rectangle {
                    anchors.left: parent.right; anchors.verticalCenter: parent.verticalCenter
                    width: 3; height: 6; radius: 1; color: parent.parent.ink
                }
                Text {
                    visible: tabletStatus.charging; anchors.centerIn: parent; text: "⚡"
                    color: Theme.text; font.pixelSize: 13; font.weight: Font.Bold
                }
            }
            TerminalText {
                leftPadding: 3
                text: tabletStatus.batteryPercent + "%"; font.pixelSize: header.compact ? 13 : 16; color: parent.ink
                Accessible.ignored: true
            }
        }
        ColumnLayout {
            visible: header.width >= 760
            spacing: -2
            Text { text: tabletStatus.timeText; font.family: Theme.sans; font.pixelSize: header.compact ? 25 : 32; color: Theme.text; Layout.alignment: Qt.AlignRight }
            TerminalText { visible: !header.compact; text: tabletStatus.dateText; font.pixelSize: 13; font.letterSpacing: 1; color: Theme.muted; Layout.alignment: Qt.AlignRight }
        }
    }
}
