pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Button {
    id: control
    property string glyphName: ""
    property color swatch: "transparent"
    property bool selected: false
    property bool primary: false
    property bool subtle: false
    property bool alignLeft: false
    property bool illuminated: selected || primary

    padding: 8
    leftPadding: 16
    rightPadding: 16
    implicitHeight: Math.max(Theme.touch, implicitContentHeight + 16)
    implicitWidth: Math.max(Theme.touch, implicitContentWidth + leftPadding + rightPadding)
    hoverEnabled: true
    Accessible.name: text
    Accessible.description: selected ? "Selected" : ""
    font.family: Theme.sans
    font.pixelSize: Theme.body
    font.weight: illuminated ? Font.DemiBold : Font.Medium

    readonly property color ink: !enabled ? Theme.muted
                               : primary ? "#050B11"
                               : selected ? Theme.cyan
                               : down ? "#FFFFFF"
                               : Theme.text

    contentItem: RowLayout {
        spacing: 9
        Item { Layout.fillWidth: true; visible: !control.alignLeft }
        Glyph {
            visible: control.glyphName !== ""
            Layout.preferredWidth: 21
            Layout.preferredHeight: 21
            name: control.glyphName
            ink: control.ink
        }
        Rectangle {
            visible: control.swatch.a !== 0
            width: 10
            height: 10
            color: control.swatch
            radius: 5
        }
        Text {
            Layout.fillWidth: control.alignLeft
            text: control.text
            visible: text !== ""
            font: control.font
            color: control.ink
            elide: Text.ElideRight
        }
        Item { Layout.fillWidth: true; visible: !control.alignLeft }
    }

    background: Rectangle {
        radius: 12
        visible: !control.subtle || control.illuminated || control.down || control.hovered || control.visualFocus
        color: control.primary
               ? (control.down ? Qt.darker(Theme.cyan, 1.15) : Theme.cyan)
               : control.selected
                 ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, control.down ? 0.22 : 0.14)
                 : control.down
                   ? Qt.rgba(1, 1, 1, 0.12)
                   : control.hovered
                     ? Qt.rgba(1, 1, 1, 0.08)
                     : Qt.rgba(1, 1, 1, 0.04)
        border.width: control.visualFocus ? 2 : (control.selected ? 1.5 : 1)
        border.color: control.visualFocus
                      ? Theme.cyan
                      : control.primary
                        ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.9)
                        : control.selected
                          ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                          : Qt.rgba(1, 1, 1, control.hovered ? 0.16 : 0.09)

        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
    }

    opacity: enabled ? 1 : 0.45
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
}
