import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// HORIZON 2051 custom checkbox / checkable pill (zero unstyled native Qt CheckBox).
AbstractButton {
    id: control
    checkable: true
    implicitHeight: Math.max(Theme.touch, row.implicitHeight + 16)
    implicitWidth: Math.max(Theme.touch, row.implicitWidth + 24)
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checked: checked

    background: Rectangle {
        radius: 12
        color: control.checked
               ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
               : Qt.rgba(1, 1, 1, 0.04)
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.cyan
                    : control.checked ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                    : Qt.rgba(1, 1, 1, 0.12)
    }

    contentItem: RowLayout {
        id: row
        spacing: 10
        Rectangle {
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            radius: 6
            color: control.checked ? Theme.cyan : "transparent"
            border.width: 1.5
            border.color: control.checked ? Theme.cyan : Theme.muted
            Text {
                anchors.centerIn: parent
                visible: control.checked
                text: "✓"
                font.pixelSize: 13
                font.weight: Font.Bold
                color: "#050A12"
            }
        }
        TerminalText {
            visible: control.text !== ""
            text: control.text
            color: control.checked ? Theme.text : Theme.muted
            font.weight: control.checked ? Font.DemiBold : Font.Medium
        }
    }
}
