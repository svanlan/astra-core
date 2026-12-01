pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

TerminalDialog {
    id: search
    objectName: "globalSearch"
    required property var core
    required property var routes
    signal resultChosen(var result)
    property Item returnFocus: null
    readonly property string term: query.text.trim().toLowerCase()
    readonly property var aliases: ({
        command:"dashboard customize widgets favorites",
        voice:"intelligence ai conversation voice assistant",
        cinema:"entertainment plex movies tv show search playback",
        audio:"entertainment music radio now playing",
        lighting:"home home assistant rooms lights lamps",
        cameras:"security tapo motion sound monitoring live video",
        media:"space telescope imagery weather satellite",
        devices:"terminal devices",
        settings:"preferences configuration"
    })
    readonly property var settings: [
        {label:"Terminal name and room", page:0, terms:"general profile assignment"},
        {label:"Core connection", page:1, terms:"address token network"},
        {label:"Appearance", page:2, terms:"theme decoration color"},
        {label:"Home Screen", page:3, terms:"featured camera dashboard sound monitoring"},
        {label:"AI Core", page:4, terms:"voice assistant model memory"},
        {label:"Media", page:5, terms:"plex cinema"},
        {label:"Audio", page:6, terms:"sound output input microphone"},
        {label:"Accessibility", page:7, terms:"text scale reduced motion"},
        {label:"About", page:8, terms:"version"}
    ]
    function resultsFor(value) {
        const pinned = DashboardRegistry.settings(core.terminalId || "local").favorites || []
        const pages = routes.sections.map(route => ({label:route.label, category:pinned.includes(route.key) ? "Favorite" : "Destination", route:route.key, terms:aliases[route.key] || ""}))
        if (!value) return [...pages.filter(row => row.category === "Favorite"), ...pages.filter(row => row.category !== "Favorite")]
        const words = value.split(/\s+/)
        const cameraRows = (core.cameras?.cameras || []).map(camera => ({
            label:camera.name, category:"Camera", route:"cameras", camera:camera.id, terms:"security live camera " + camera.id
        }))
        const homeRows = []
        for (const area of (core.home?.areas || [])) {
            const room = area.id || "__unassigned"
            homeRows.push({label:area.name, category:"Room", route:"lighting", room:room, terms:"home lighting"})
            for (const light of (area.lights || []))
                homeRows.push({label:light.name, category:"Light · " + area.name,
                    route:"lighting", room:room, light:light.entity_id, terms:light.entity_id})
        }
        const quick = DashboardRegistry.settings(core.terminalId || "local").quickLights || []
        return [...pages, ...settings.map(row => ({label:row.label, page:row.page, terms:row.terms, category:"Settings", route:"settings"})),
            ...cameraRows, ...homeRows.map(row => {
                if (quick.includes(row.light)) row.category = "Quick light · " + row.category
                return row
            })]
            .filter(row => words.every(word => (row.label + " " + row.category + " " + row.terms).toLowerCase().includes(word)))
            .slice(0, 30)
    }
    readonly property var results: resultsFor(term)
    title: "Search ASTRA"
    modal: true
    standardButtons: Dialog.Close
    anchors.centerIn: Overlay.overlay
    width: Math.min(parent.width - 24, 690)
    height: Math.min(parent.height - 24, 650)
    onOpened: {
        query.clear()
        query.forceActiveFocus()
        if (core.connected) core.refreshCameras()
    }
    onClosed: if (returnFocus?.visible) returnFocus.forceActiveFocus()
    function choose(row) {
        if (!row) return
        returnFocus = null
        close()
        resultChosen(row)
    }
    contentItem: ColumnLayout {
        TerminalField {
            id: query
            objectName: "globalSearchQuery"
            Layout.fillWidth: true
            maximumLength: 120
            placeholderText: "Destinations, settings, cameras or lights"
            Accessible.name: "Search ASTRA"
            onAccepted: search.choose(search.results[0])
        }
        TerminalText {
            id: status
            Layout.fillWidth: true
            text: search.results.length ? search.results.length + " results" :
                search.core.connected ? "No matching results" : "No matches · Core offline"
            onTextChanged: announceDelay.restart()
        }
        Timer {
            id: announceDelay
            interval: 250
            onTriggered: if (search.visible) status.Accessible.announce(status.text, Accessible.Polite)
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: scroll.availableWidth
                spacing: Theme.small
                Repeater {
                    model: search.results
                    delegate: TerminalButton {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label + " · " + modelData.category
                        alignLeft: true
                        onClicked: search.choose(modelData)
                    }
                }
            }
        }
    }
}
