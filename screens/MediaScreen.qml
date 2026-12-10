pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

// PROJECT HORIZON — Deep-Space & Earth Observation Deck
// Full-bleed atmospheric imagery, smooth Ken Burns drift, animated orbital HUD telemetry,
// and a sleek glowing filmstrip gallery.
Item {
    id: screen
    property string initialCategory: "All sources"
    onInitialCategoryChanged: categoryChoice.currentIndex = Math.max(0, ["All sources", "Earth", "Space", "Favorites"].indexOf(initialCategory))
    property var core: VoiceController.core
    signal liveRequested
    signal observationRequested(var observation)

    readonly property var entries: core.observatory.items || []
    readonly property var sources: core.observatory.sources || []
    readonly property var favorites: core.observationFavorites
    readonly property string category: categoryChoice.currentText
    readonly property var sourceChoices: [{ id: "all", name: "All providers" }].concat(sources.filter(
        source => category !== "Earth" && category !== "Space" || source.category === category))
    readonly property string selectedSource: sourceChoices[sourceChoice.currentIndex]?.id || "all"
    readonly property var visibleItems: (category === "Favorites" ? favorites.map(saved => entries.find(entry => entry.id === saved.id) || Object.assign({}, saved, {stale: true})) : entries).filter(
        entry => (category !== "Earth" && category !== "Space" || entry.category === category)
               && (selectedSource === "all" || entry.source === selectedSource))
    function favorite(id: string): bool { return favorites.some(entry => entry.id === id) }

    Component.onCompleted: {
        categoryChoice.currentIndex = Math.max(0, ["All sources", "Earth", "Space", "Favorites"].indexOf(initialCategory))
        core.watchObservatory(true)
    }
    Component.onDestruction: core.watchObservatory(false)

    property int selection: 0
    readonly property var current: visibleItems[selection] || ({})
    onVisibleItemsChanged: selection = 0

    // Deep cosmic backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#030710" }
            GradientStop { position: 0.5; color: "#060D1A" }
            GradientStop { position: 1.0; color: "#0A1324" }
        }
    }

    // Hidden compatibility combo box for category test hooks
    TerminalSelect {
        id: categoryChoice
        objectName: "observationCategory"
        visible: false
        model: ["All Sources", "Earth", "Space", "Favorites"]
        onCurrentIndexChanged: sourceChoice.currentIndex = 0
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24
        anchors.topMargin: 14; anchors.bottomMargin: 14
        spacing: 12

        // Top editorial Observatory header + category pills + provider filter + Live Feeds
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            // Animated mini orbital telemetry badge
            Item {
                width: 34; height: 34
                Rectangle {
                    anchors.centerIn: parent; width: 32; height: 32; radius: 16
                    color: "transparent"; border.width: 1; border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.45)
                }
                Item {
                    anchors.centerIn: parent; width: 32; height: 32
                    Rectangle {
                        width: 6; height: 6; radius: 3; color: Theme.cyan
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.top: parent.top; anchors.topMargin: -3
                    }
                    RotationAnimation on rotation {
                        running: Theme.motion && screen.visible
                        from: 0; to: 360; duration: 9000; loops: Animation.Infinite
                    }
                }
                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Theme.champagne }
            }

            ColumnLayout {
                spacing: 0
                TerminalText {
                    text: "OBSERVATORY"
                    font.family: Theme.display; font.pixelSize: 20; font.weight: Font.Medium; font.letterSpacing: 2.6
                }
                TerminalText {
                    text: "DEEP SPACE & EARTH TELEMETRY"
                    font.pixelSize: 10; font.letterSpacing: 1.8; color: Theme.cyan
                }
            }

            // Sleek pill category tabs
            RowLayout {
                spacing: 6
                Layout.leftMargin: 10
                Repeater {
                    model: ["All sources", "Earth", "Space", "Favorites"]
                    delegate: Rectangle {
                        id: catPill
                        required property string modelData
                        required property int index
                        readonly property bool active: categoryChoice.currentIndex === index
                        height: 34; implicitWidth: catLbl.implicitWidth + 24; radius: 17
                        color: active ? Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.22) : Qt.rgba(1, 1, 1, 0.04)
                        border.width: 1; border.color: active ? Theme.cyan : Qt.rgba(1, 1, 1, 0.10)
                        TerminalText {
                            id: catLbl; anchors.centerIn: parent
                            text: catPill.modelData
                            font.pixelSize: 13; font.weight: catPill.active ? Font.DemiBold : Font.Normal
                            color: catPill.active ? Theme.cyan : Theme.titanium
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: categoryChoice.currentIndex = catPill.index }
                    }
                }
            }

            Item { Layout.fillWidth: true }

            TerminalSelect {
                id: sourceChoice
                objectName: "observationSource"
                Layout.preferredWidth: 185
                Accessible.name: "Observation provider"
                model: screen.sourceChoices.map(source => source.name)
            }

            TerminalButton {
                text: "Live Feeds"
                primary: true
                onClicked: screen.liveRequested()
            }

            TerminalButton {
                glyphName: "refresh"
                text: "Sync"
                subtle: true
                enabled: !screen.core.observatoryBusy
                onClicked: screen.core.refreshObservatory()
            }
        }

        TerminalText {
            Layout.fillWidth: true
            visible: !!screen.sourceChoices[sourceChoice.currentIndex]?.error
            text: screen.sourceChoices[sourceChoice.currentIndex]?.error || ""
            color: Theme.warning; wrapMode: Text.Wrap
        }

        // Main Cinematic Viewport (left 76%) + Glowing Filmstrip Gallery (right 24%)
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // Full-bleed Hero Observation Stage with Ken Burns drift & atmospheric HUD
            Rectangle {
                id: heroViewport
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 22
                clip: true
                color: "#02050B"
                border.width: 1
                border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.34)

                // Hero image with subtle slow Ken Burns scale drift
                ObservationImage {
                    id: heroImg
                    anchors.fill: parent
                    core: screen.core
                    mediaKey: screen.current.full || ""
                    decodeWidth: 1600
                    SequentialAnimation on scale {
                        running: Theme.motion && screen.visible && screen.current.full !== undefined
                        loops: Animation.Infinite
                        NumberAnimation { from: 1.0; to: 1.06; duration: 18000; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.06; to: 1.0; duration: 18000; easing.type: Easing.InOutSine }
                    }
                }

                // Subtle HUD reticle corner markers
                Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 16; width: 20; height: 2; color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65) }
                Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 16; width: 2; height: 20; color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65) }
                Rectangle { anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 16; width: 20; height: 2; color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65) }
                Rectangle { anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 16; width: 2; height: 20; color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.65) }

                // Top floating telemetry pill
                RowLayout {
                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                    anchors.margins: 22; spacing: 8

                    Rectangle {
                        height: 30; implicitWidth: kindLbl.implicitWidth + 24; radius: 15
                        color: Qt.rgba(0.02, 0.05, 0.10, 0.80)
                        border.width: 1; border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.45)
                        TerminalText {
                            id: kindLbl; anchors.centerIn: parent
                            text: ((screen.current.stale ? "CACHED · " : "") + (screen.current.kind || screen.current.category || "OBSERVATION")).toUpperCase()
                            font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.4; color: Theme.cyan
                        }
                    }

                    Rectangle {
                        visible: !!(screen.current.time_label)
                        height: 30; implicitWidth: timeLbl.implicitWidth + 22; radius: 15
                        color: Qt.rgba(0.02, 0.05, 0.10, 0.78)
                        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
                        TerminalText {
                            id: timeLbl; anchors.centerIn: parent
                            text: screen.current.time_label || ""
                            font.family: Theme.mono; font.pixelSize: 11; color: Theme.titanium
                        }
                    }

                    Item { Layout.fillWidth: true }

                    Rectangle {
                        height: 30; implicitWidth: countLbl.implicitWidth + 22; radius: 15
                        color: Qt.rgba(0.02, 0.05, 0.10, 0.80)
                        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
                        TerminalText {
                            id: countLbl; anchors.centerIn: parent
                            text: screen.visibleItems.length ? ((screen.selection + 1) + " / " + screen.visibleItems.length) : "0 / 0"
                            font.family: Theme.mono; font.pixelSize: 12; color: Theme.champagne
                        }
                    }
                }

                // Bottom cinematic gradient scrim with editorial title, credit & direct controls
                Rectangle {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    height: 156
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "transparent" }
                        GradientStop { position: 0.45; color: Qt.rgba(0.02, 0.04, 0.09, 0.78) }
                        GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.96) }
                    }

                    RowLayout {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                        anchors.margins: 20; spacing: 16

                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 4
                            TerminalText {
                                Layout.fillWidth: true
                                text: screen.current.title || "No observations available"
                                font.family: Theme.display; font.pixelSize: 26; font.weight: Font.Medium
                                maximumLineCount: 2; elide: Text.ElideRight; wrapMode: Text.Wrap
                            }
                            TerminalText {
                                Layout.fillWidth: true
                                text: screen.current.credits || screen.core.observatoryStatus || ""
                                color: Theme.titanium; font.pixelSize: 13
                                maximumLineCount: 2; elide: Text.ElideRight; wrapMode: Text.Wrap
                                visible: text !== ""
                            }
                        }

                        RowLayout {
                            Layout.alignment: Qt.AlignBottom
                            spacing: 8
                            TerminalButton { glyphName: "previous"; Accessible.name: "Previous observation"; enabled: screen.selection > 0; onClicked: screen.selection-- }
                            TerminalButton { glyphName: "next"; Accessible.name: "Next observation"; enabled: screen.selection + 1 < screen.visibleItems.length; onClicked: screen.selection++ }
                            TerminalButton {
                                text: screen.favorite(screen.current.id) ? "Saved" : "Save"
                                selected: screen.favorite(screen.current.id)
                                enabled: !!screen.current.id
                                onClicked: screen.core.favoriteObservation(screen.current)
                            }
                            TerminalButton {
                                glyphName: "expand"
                                text: "Fullscreen"
                                primary: true
                                Accessible.name: "Open fullscreen observation"
                                enabled: !!screen.current.id
                                onClicked: screen.observationRequested(screen.current)
                            }
                        }
                    }
                }
            }

            // Right Visual Filmstrip Gallery
            GridView {
                id: gallery
                objectName: "observationGallery"
                Layout.preferredWidth: screen.width < 750 ? 150 : 230
                Layout.fillHeight: true
                clip: true
                cellWidth: width
                cellHeight: 146
                model: screen.visibleItems
                ScrollBar.vertical: ScrollBar {}
                delegate: AbstractButton {
                    id: card
                    required property var modelData
                    required property int index
                    objectName: "observationCard" + index
                    width: gallery.cellWidth
                    height: gallery.cellHeight - 10
                    padding: 0
                    readonly property bool chosen: screen.selection === index
                    Accessible.name: modelData.title + ". " + modelData.time_label
                    onClicked: { screen.selection = index; screen.observationRequested(modelData) }
                    background: Rectangle {
                        radius: 14
                        clip: true
                        color: "#060C16"
                        border.width: card.chosen || card.activeFocus ? 2 : 1
                        border.color: card.chosen || card.activeFocus ? Theme.cyan : Qt.rgba(1, 1, 1, 0.12)
                    }
                    contentItem: Item {
                        anchors.fill: parent
                        ObservationImage {
                            objectName: "observationThumbnail" + card.index
                            anchors.fill: parent
                            anchors.margins: 2
                            core: screen.core
                            mediaKey: card.modelData.thumbnail || ""
                        }
                        Rectangle {
                            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                            anchors.margins: 2; height: 42; radius: 12
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "transparent" }
                                GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.04, 0.08, 0.92) }
                            }
                            TerminalText {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                anchors.margins: 8
                                text: card.modelData.title || ""
                                font.pixelSize: 12; font.weight: card.chosen ? Font.DemiBold : Font.Normal
                                color: card.chosen ? Theme.cyan : Theme.text
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }
    }
}
