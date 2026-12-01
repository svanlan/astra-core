import QtQuick
import Astra

Rectangle {
    id: artwork
    required property CatalogEntry entry
    color: Theme.rail
    clip: true

    OrbitDisplay {
        anchors.fill: parent
        visible: artwork.entry.artwork.toString() === ""
        ink: Qt.darker(artwork.entry.tint, 2.5)
    }
    Glyph {
        anchors.centerIn: parent
        width: Math.min(parent.height * 0.39, 104)
        height: width
        visible: artwork.entry.artwork.toString() === ""
        name: artwork.entry.iconName
        ink: artwork.entry.tint
    }
    Image {
        anchors.fill: parent
        visible: source.toString() !== ""
        source: artwork.entry.artwork
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.color: Theme.border
    }
}
