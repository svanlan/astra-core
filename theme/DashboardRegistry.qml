pragma Singleton
import QtQuick
import Astra

QtObject {
    id: registry
    property int revision: 0
    readonly property var defaults: ["observatory", "ai", "audio", "cinema", "home", "system"]
    property var modules: [
        {key: "observatory", label: "Featured card", file: "ObservatoryWidget"},
        {key: "ai", label: "Assistant", file: "AiWidget"},
        {key: "audio", label: "Now playing", file: "AudioWidget"},
        {key: "cinema", label: "Continue watching", file: "CinemaWidget"},
        {key: "home", label: "Home overview", file: "HomeWidget"},
        {key: "system", label: "Connectivity", file: "SystemWidget"},
        {key: "favorites", label: "Favorites", file: "CommandShortcutsWidget"},
        {key: "quickLights", label: "Quick lighting", file: "CommandShortcutsWidget"},
        {key: "monitor", label: "Camera monitoring", file: "CommandShortcutsWidget"},
        {key: "clock", label: "Clock and date", file: "CommandShortcutsWidget"}
    ]
    property Connections preferences: Connections {
        target: AppearanceSettings
        function onChanged() { registry.revision++ }
    }
    function settings(id) {
        const revisionChanged = revision
        return AppearanceSettings.commandPreferences(id)
    }
    function update(id, key, value) {
        const current = settings(id)
        current[key] = value
        AppearanceSettings.setCommandPreferences(id, current)
    }
    function ordered(id) {
        const current = settings(id)
        const legacy = AppearanceSettings.layoutForTerminal(id)
        const saved = current.widgets ?? [...new Set([...legacy, ...defaults])]
        const keys = saved.includes("observatory")
            ? ["observatory", ...saved.filter(key => key !== "observatory")] : saved
        return keys.map(key => modules.find(module => module.key === key)).filter(Boolean)
    }
    function restore(id) {
        const current = settings(id)
        current.widgets = defaults
        current.favorites = []
        current.quickLights = []
        AppearanceSettings.setCommandPreferences(id, current)
    }
}
