import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

ScrollView {
    id: page
    default property alias sections: body.data
    required property string heading
    property string description
    property int inset: width < 700 ? 16 : 26

    Accessible.name: heading
    focus: true
    background: Rectangle { color: Theme.background }
    clip: true
    contentWidth: availableWidth
    contentHeight: body.implicitHeight + 2 * inset
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    ColumnLayout {
        id: body
        x: page.inset
        y: page.inset
        width: Math.max(0, page.availableWidth - 2 * page.inset)
        spacing: Theme.gap

        ColumnLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: 4
            spacing: 5
            visible: page.heading !== ""
            TerminalText {
                Layout.fillWidth: true
                text: page.heading
                font.pixelSize: (page.width < 650 ? 28 : 35) * Theme.textScale
                font.weight: Font.Bold
                elide: Text.ElideRight
            }
            TerminalText {
                Layout.fillWidth: true
                text: page.description
                visible: text !== ""
                color: Theme.muted
                wrapMode: Text.WordWrap
            }
        }
    }
}
