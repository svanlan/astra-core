import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

Rectangle {
    id: overlay
    property var payload: null
    readonly property bool open: payload !== null && payload !== undefined && Object.keys(payload).length > 0
    signal closed()

    visible: open
    color: "#E8050814"
    z: 85

    function show(visPayload) {
        if (!visPayload || !visPayload.type) return
        payload = visPayload
    }
    function dismiss() {
        payload = null
        closed()
    }
    function handleVoiceCookingCommand(cmd) {
        if (!open || payload?.type !== "recipe" || !recipeLoader.item) return false
        const low = String(cmd || "").toLowerCase()
        if (low.includes("next step")) { recipeLoader.item.nextStep(); return true }
        if (low.includes("previous step") || low.includes("last step")) { recipeLoader.item.prevStep(); return true }
        if (low.includes("double")) { recipeLoader.item.setScale(2.0); return true }
        if (low.includes("half")) { recipeLoader.item.setScale(0.5); return true }
        if (low.includes("close")) { dismiss(); return true }
        return false
    }

    Loader {
        id: recipeLoader
        anchors.fill: parent
        anchors.margins: 16
        active: overlay.open && overlay.payload?.type === "recipe"
        sourceComponent: Component {
            RecipeViewer {
                recipe: overlay.payload?.content || ({})
                onCloseRequested: overlay.dismiss()
            }
        }
    }

    Rectangle {
        visible: overlay.open && overlay.payload?.type !== "recipe"
        anchors.fill: parent
        anchors.margins: 28
        radius: 20
        color: "#09101B"
        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.32)
        border.width: 1

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    TerminalText {
                        text: overlay.payload?.title || "ASTRA Visual Response"
                        font.family: Theme.display
                        font.pixelSize: 28
                        color: Theme.cyan
                    }
                    TerminalText {
                        text: (overlay.payload?.subtitle || "") + (overlay.payload?.source ? (" · " + overlay.payload.source) : "")
                        font.pixelSize: 14
                        color: Theme.muted
                    }
                }
                TerminalButton { text: "Close"; onClicked: overlay.dismiss() }
            }

            Flickable {
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentHeight: contentCol.implicitHeight
                clip: true

                ColumnLayout {
                    id: contentCol
                    width: parent.width
                    spacing: 10

                    TerminalText {
                        visible: !!overlay.payload?.content?.summary
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        font.pixelSize: 20
                        text: overlay.payload?.content?.summary || ""
                    }

                    Repeater {
                        model: overlay.payload?.content?.today_events
                            || overlay.payload?.content?.calendar_events
                            || overlay.payload?.content?.events
                            || overlay.payload?.content?.items
                            || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: Math.max(54, evCol.implicitHeight + 16)
                            radius: 8
                            color: Theme.surface
                            border.color: modelData.source === "school" ? Theme.warning : Theme.border
                            ColumnLayout {
                                id: evCol
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 2
                                TerminalText {
                                    text: modelData.title || ""
                                    font.pixelSize: 18
                                    color: Theme.text
                                }
                                TerminalText {
                                    text: (modelData.start_iso || modelData.event_date || modelData.detail || "")
                                        + (modelData.calendar_name ? " · " + modelData.calendar_name : "")
                                        + (modelData.location ? " · " + modelData.location : "")
                                    font.pixelSize: 13
                                    color: Theme.muted
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
