pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

TerminalDialog {
    id: editor
    objectName: "commandEditor"
    required property var core
    required property var routes
    readonly property string terminal: core.terminalId || "local"
    readonly property var prefs: DashboardRegistry.settings(terminal)
    readonly property var enabledKeys: DashboardRegistry.ordered(terminal).map(module => module.key)
    readonly property var lights: Array.from(core.home?.areas || []).reduce((all, area) => all.concat(Array.from(area.lights || [])), [])
    readonly property var cameras: core.cameras?.cameras || []
    modal: true
    title: "Customize COMMAND"
    standardButtons: Dialog.Close
    anchors.centerIn: Overlay.overlay
    width: Math.min(parent.width - 24, 720)
    height: Math.min(parent.height - 24, 720)
    onOpened: if (core.connected) core.refreshCameras()

    readonly property int firstMovable: enabledKeys[0] === "observatory" ? 1 : 0
    function move(key, delta) {
        const items = enabledKeys.slice()
        const from = items.indexOf(key)
        if (from < firstMovable || from + delta < firstMovable || from + delta >= items.length) return
        items.splice(from, 1)
        items.splice(from + delta, 0, key)
        DashboardRegistry.update(terminal, "widgets", items)
        contentItem.Accessible.announce("Moved widget to position " + (from + delta + 1), Accessible.Polite)
        Qt.callLater(() => {
            const row = widgetRows.itemAt(from + delta)
            if (row) (delta < 0 && row.moveUp.enabled ? row.moveUp
                : delta > 0 && row.moveDown.enabled ? row.moveDown : row.visibilitySwitch).forceActiveFocus()
        })
    }
    function enableWidget(key) {
        if (!enabledKeys.includes(key)) DashboardRegistry.update(terminal, "widgets", [...enabledKeys, key])
    }
    function toggle(field, key, maximum, widget) {
        const saved = prefs[field] || []
        if (saved.includes(key)) DashboardRegistry.update(terminal, field, saved.filter(value => value !== key))
        else if (saved.length < maximum) {
            DashboardRegistry.update(terminal, field, [...saved, key])
            enableWidget(widget)
        }
    }

    contentItem: ScrollView {
        id: scroll
        contentWidth: availableWidth
        clip: true
        ColumnLayout {
            width: scroll.availableWidth
            spacing: Theme.small
            TerminalText { text: "Widget visibility and order" }
            Repeater {
                id: widgetRows
                model: [...editor.enabledKeys, ...DashboardRegistry.modules.map(module => module.key)
                    .filter(key => !editor.enabledKeys.includes(key))]
                delegate: ColumnLayout {
                    id: row
                    required property string modelData
                    property alias moveUp: up
                    property alias moveDown: down
                    property alias visibilitySwitch: visibleSwitch
                    readonly property int position: editor.enabledKeys.indexOf(modelData)
                    readonly property string label: DashboardRegistry.modules.find(module => module.key === modelData)?.label || ""
                    Layout.fillWidth: true
                    spacing: 2
                    ToggleRow {
                        id: visibleSwitch
                        Layout.fillWidth: true
                        text: row.label + (row.modelData === "observatory" ? " · Main slot" : "")
                        checked: row.position >= 0
                        onToggled: {
                            if (checked) editor.enableWidget(row.modelData)
                            else DashboardRegistry.update(editor.terminal, "widgets", editor.enabledKeys.filter(key => key !== row.modelData))
                        }
                    }
                    RowLayout {
                        visible: row.position >= editor.firstMovable && row.modelData !== "observatory"
                        TerminalButton {
                            id: up
                            text: "Move up"
                            Accessible.name: "Move " + row.label + " up"
                            enabled: row.position > editor.firstMovable
                            onClicked: editor.move(row.modelData, -1)
                        }
                        TerminalButton {
                            id: down
                            text: "Move down"
                            Accessible.name: "Move " + row.label + " down"
                            enabled: row.position + 1 < editor.enabledKeys.length
                            onClicked: editor.move(row.modelData, 1)
                        }
                    }
                }
            }
            TerminalText { text: "Featured card" }
            TerminalSelect {
                Layout.fillWidth: true
                Accessible.name: "Featured card mode"
                readonly property var modes: ["plex", "camera", "home"]
                model: ["Plex Continue Watching", "Tapo Camera", "Home Overview"]
                currentIndex: modes.indexOf(editor.core.featuredMode)
                onActivated: index => { editor.core.featuredMode = modes[index]; editor.enableWidget("observatory") }
            }
            TerminalSelect {
                Layout.fillWidth: true
                visible: editor.core.featuredMode === "camera"
                Accessible.name: "Featured camera"
                model: ["Choose a camera", ...editor.cameras.map(camera => camera.name)]
                currentIndex: editor.cameras.findIndex(camera => camera.id === editor.core.homeCamera) + 1
                onActivated: index => editor.core.homeCamera = index ? editor.cameras[index - 1].id : ""
            }
            TerminalText { text: "Favorites · Up to 4 destinations" }
            Repeater {
                model: editor.routes.sections.filter(route => route.key !== "command")
                delegate: ToggleRow {
                    required property var modelData
                    readonly property var saved: editor.prefs.favorites || []
                    Layout.fillWidth: true
                    text: modelData.label
                    checked: saved.includes(modelData.key)
                    enabled: checked || saved.length < 4
                    onToggled: editor.toggle("favorites", modelData.key, 4, "favorites")
                }
            }
            TerminalText { text: "Quick lighting · Up to 3 lights" }
            TerminalSelect {
                Layout.fillWidth: true
                Accessible.name: "Add quick lighting control"
                readonly property var choices: editor.lights.filter(light => !(editor.prefs.quickLights || []).includes(light.entity_id))
                enabled: choices.length > 0 && (editor.prefs.quickLights || []).length < 3
                model: ["Choose a light", ...choices.map(light => light.name)]
                onActivated: index => {
                    if (index > 0) editor.toggle("quickLights", choices[index - 1].entity_id, 3, "quickLights")
                    currentIndex = 0
                }
            }
            Repeater {
                model: editor.prefs.quickLights || []
                delegate: TerminalButton {
                    required property string modelData
                    text: "Remove " + (editor.lights.find(light => light.entity_id === modelData)?.name || modelData)
                    onClicked: editor.toggle("quickLights", modelData, 3, "quickLights")
                }
            }
            TerminalButton { text: "Restore default dashboard"; onClicked: DashboardRegistry.restore(editor.terminal) }
        }
    }
}
