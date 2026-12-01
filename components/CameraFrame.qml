import QtQuick
import QtQuick.Layouts
import Astra

Rectangle {
    id: frame
    required property int cameraIndex
    property bool selected: false
    color: Theme.rail
    border.color: selected ? Theme.accentEdge : Theme.border
    clip: true

    OrbitDisplay {
        anchors.fill: parent
        anchors.margins: 1
        opacity: 0.46
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: frame.width < 210 ? 9 : 14
        spacing: 4
        RowLayout {
            Layout.fillWidth: true
            TerminalText {
                Layout.fillWidth: true
                micro: true
                text: "CAM 0" + (frame.cameraIndex + 1)
            }
            StatusTag { text: "SIMULATED"; indicator: Theme.accent }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Glyph {
                anchors.centerIn: parent
                name: "camera"
                width: Math.min(parent.height, 42)
                height: width
                ink: Theme.secondary
            }
        }
        TerminalText {
            Layout.fillWidth: true
            text: MockState.cameras[frame.cameraIndex]
            elide: Text.ElideRight
            font.weight: Font.DemiBold
        }
    }

    Rectangle {
        visible: frame.selected
        width: 3
        height: parent.height
        color: Theme.accent
    }
}
