pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

ColumnLayout {
    id: shelf
    required property string title
    required property list<int> indices
    spacing: 10

    TerminalText { text: shelf.title; font.pixelSize: 18; font.weight: Font.DemiBold }

    Flickable {
        id: strip
        Layout.fillWidth: true
        Layout.preferredHeight: cards.implicitHeight
        contentWidth: cards.implicitWidth
        contentHeight: cards.implicitHeight
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        RowLayout {
            id: cards
            spacing: 8
            Repeater {
                model: shelf.indices
                delegate: ColumnLayout {
                    id: card
                    required property int modelData
                    readonly property CatalogEntry entry: MockState.media.catalog[modelData]
                    readonly property bool selected: MockState.media.index === modelData
                    width: Math.max(142, Math.min(234, (strip.width - 8) / 2))
                    spacing: 0
                    Artwork {
                        Layout.preferredWidth: card.width
                        Layout.preferredHeight: Math.round(card.width * 0.52)
                        entry: card.entry

                        TapHandler {
                            onTapped: MockState.media.select(card.modelData)
                        }
                    }
                    TerminalButton {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: card.entry.title
                        selected: card.selected
                        alignLeft: true
                        onClicked: MockState.media.select(card.modelData)
                    }
                }
            }
        }
    }
}
