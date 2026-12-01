import QtQuick
import QtQuick.Layouts
import Astra
DashboardWidget {
    id: tile
    heading: "OBSERVATORY"
    padding: 1
    showHeading: false
    readonly property var image: (core.observatory?.items || [])[0] || ({})
    readonly property bool player: ["youtube","sequence"].includes(media.current.engine)
    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        implicitHeight: 340
        Rectangle { anchors.fill: parent; color: "#030708"; radius: 12 }
        ObservationImage {
            anchors.fill: parent; anchors.margins: 1
            core: tile.core
            mediaKey: tile.image.full || tile.image.thumbnail || ""
            decodeWidth: 1200
            imageFillMode: Image.PreserveAspectCrop
            visible: !tile.player && !!mediaKey
        }
        MediaSurface { objectName: "commandObservationSurface"; anchors.fill: parent; anchors.bottomMargin: metadataPanel.height; visible: tile.player; media: tile.media; core: tile.core }
        TerminalText {
            anchors.centerIn: parent; width: parent.width-40
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
            visible: !tile.player && !tile.image.id
            text: tile.core.observatoryBusy ? "Loading observations…" : "No observation loaded"
            color: Theme.muted
        }
        Rectangle {
            id: metadataPanel
            objectName: "commandObservationMetadata"
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: info.implicitHeight+20
            gradient: Gradient { GradientStop {position:0;color:tile.player?"#F0040B10":"#10030A10"} GradientStop {position:0.35;color:"#CA030A10"} GradientStop {position:1;color:"#FA02070B"} }
            ColumnLayout {
                id: info
                anchors.fill: parent; anchors.margins: 10; anchors.rightMargin: 60; spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    TerminalText { Layout.fillWidth: true; text: "OBSERVATORY"; font.weight: Font.DemiBold; font.pixelSize: 23 }
                }
                TerminalText { Layout.fillWidth: true; text: tile.player ? tile.media.current.title || "" : tile.image.title || "No source selected"; elide: Text.ElideRight }
                TerminalText { Layout.fillWidth: true; text: tile.player ? tile.media.current.classification + " / " + tile.media.state : (tile.image.stale ? "CACHED / " : "") + (tile.image.time_label || tile.core.observatoryStatus); elide: Text.ElideRight; font.pixelSize: 16; color: Theme.muted }
                TerminalText { Layout.fillWidth: true; text: tile.player ? tile.media.current.credits || "" : tile.image.credits || ""; elide: Text.ElideRight; font.pixelSize: 16; color: Theme.muted; visible: text !== "" }
            }
            IconControl { anchors.right: parent.right; anchors.rightMargin: 8; anchors.top: parent.top; anchors.topMargin: 4; glyphName: "expand"; Accessible.name: tile.player ? "Expand active observation player" : "Open Observatory"; onClicked: tile.player ? tile.expandRequested() : tile.navigate("media") }

        }
        Canvas {
            anchors.fill: parent
            Accessible.ignored: true
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                const c=getContext("2d");c.reset();const w=width,h=height,r=12
                c.fillStyle=Theme.background
                for(let corner=0;corner<4;corner++){
                    c.save();c.translate(corner%2?w:0,corner>1?h:0);c.scale(corner%2?-1:1,corner>1?-1:1)
                    c.beginPath();c.moveTo(0,0);c.lineTo(r,0);c.quadraticCurveTo(0,0,0,r);c.closePath();c.fill();c.restore()
                }
                c.beginPath();c.roundedRect(0.75,0.75,w-1.5,h-1.5,r,r);c.strokeStyle="#5A7A89";c.lineWidth=1.5;c.stroke()
            }
        }

    }
}
