import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

ScrollView {
    id: page
    default property alias sections: body.data
    required property string heading
    property string description
    property int inset: width < 700 ? 18 : 28

    Accessible.name: heading
    focus: true
    background: Rectangle {
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.background }
            GradientStop { position: 1.0; color: "#050912" }
        }
    }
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
            Layout.bottomMargin: 6
            spacing: 4
            visible: page.heading !== ""
            TerminalText {
                Layout.fillWidth: true
                text: page.heading
                font.pixelSize: (page.width < 650 ? 28 : 34) * Theme.textScale
                font.weight: Font.Light
                font.letterSpacing: 1.0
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
