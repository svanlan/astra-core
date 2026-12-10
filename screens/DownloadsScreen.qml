pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

ScreenPage {
    id: screen
    heading: ""
    description: ""
    readonly property var core: VoiceController.core
    property string viewMode: "queue" // "queue" | "add"
    property string arrService: "radarr" // "radarr" | "sonarr"
    property string monitorMode: "all"
    property var statusData: ({})
    property var cachedTorrents: []
    property var cachedTransfer: ({})
    property bool hasCachedQueue: false
    property bool staleQueue: false
    property string lastSuccessTime: ""
    property var optionsData: ({radarr: {}, sonarr: {}})
    property var lookupItems: []
    property string actionFeedback: ""
    property bool loadingQueue: false
    property bool loadingLookup: false

    readonly property var displayedTorrents: statusData?.status === "ok"
        ? (statusData?.torrents || [])
        : (staleQueue ? cachedTorrents : [])
    readonly property var displayedTransfer: statusData?.status === "ok"
        ? (statusData?.transfer || ({}))
        : (staleQueue ? cachedTransfer : ({}))
    readonly property bool queueFailed: !!statusData?.status && statusData.status !== "ok"

    function formatBytes(bytes) {
        const b = Number(bytes)
        if (!isFinite(b) || b < 0) return "—"
        if (b < 1024) return b + " B"
        if (b < 1048576) return (b / 1024).toFixed(1) + " KB"
        if (b < 1073741824) return (b / 1048576).toFixed(1) + " MB"
        return (b / 1073741824).toFixed(2) + " GB"
    }

    function formatEta(seconds) {
        const s = Number(seconds)
        if (!isFinite(s) || s < 0 || s >= 8640000) return "∞"
        if (s < 60) return s + "s"
        if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s"
        const h = Math.floor(s / 3600)
        const m = Math.floor((s % 3600) / 60)
        return h + "h " + m + "m"
    }

    function refreshAll() {
        if (!core.connected) return
        loadingQueue = true
        core.fetchDownloads()
        core.fetchDownloadOptions("radarr")
        core.fetchDownloadOptions("sonarr")
    }

    function runLookup() {
        if (!core.connected || !searchField.text.trim()) return
        loadingLookup = true
        actionFeedback = ""
        core.lookupDownloadMedia(arrService, searchField.text.trim())
    }

    Component.onCompleted: refreshAll()
    onVisibleChanged: if (visible) refreshAll()

    Timer {
        interval: 3000
        repeat: true
        running: screen.visible && screen.core.connected && screen.viewMode === "queue"
        onTriggered: screen.core.fetchDownloads()
    }

    Connections {
        target: screen.core
        ignoreUnknownSignals: true
        function onConnectionChanged() { if (screen.core.connected) screen.refreshAll() }
        function onDownloadsReady(data) {
            screen.loadingQueue = false
            const next = data || ({})
            screen.statusData = next
            if (next.status === "ok") {
                screen.cachedTorrents = next.torrents || []
                screen.cachedTransfer = next.transfer || ({})
                screen.hasCachedQueue = true
                screen.staleQueue = false
                screen.lastSuccessTime = Qt.formatTime(new Date(), "hh:mm:ss")
            } else if (screen.hasCachedQueue) {
                screen.staleQueue = true
            }
        }
        function onDownloadOptionsReady(service, opts) {
            const copy = Object.assign({}, screen.optionsData)
            copy[service] = opts || ({})
            screen.optionsData = copy
        }
        function onDownloadLookupReady(service, data) {
            if (service !== screen.arrService) return
            screen.loadingLookup = false
            screen.lookupItems = data?.items || []
            if (data?.status === "unavailable" && data?.message) screen.actionFeedback = data.message
        }
        function onDownloadActionReady(ok, message) {
            screen.actionFeedback = message || (ok ? "Done." : "Request failed.")
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap

        StatusTag {
            readonly property string vpnState: screen.statusData?.vpn?.status || "unknown"
            readonly property bool vpnVerified: screen.statusData?.vpn?.verified === true
            text: !screen.core.connected ? "CORE OFFLINE"
                : vpnVerified ? "VPN PROTECTED"
                : vpnState === "degraded" || vpnState === "offline" ? "VPN " + vpnState.toUpperCase()
                : "VPN UNVERIFIED"
            indicator: !screen.core.connected ? Theme.warning
                : vpnVerified ? Theme.success
                : (vpnState === "degraded" || vpnState === "offline") ? Theme.danger : Theme.warning
        }

        TerminalText {
            Layout.fillWidth: true
            micro: true
            elide: Text.ElideRight
            color: screen.staleQueue ? Theme.warning : Theme.muted
            text: {
                const tr = screen.displayedTransfer || ({})
                const dl = tr.dl_speed !== undefined ? screen.formatBytes(tr.dl_speed) + "/s" : "—"
                const ul = tr.up_speed !== undefined ? screen.formatBytes(tr.up_speed) + "/s" : "—"
                const free = tr.free_space >= 0 ? screen.formatBytes(tr.free_space) + " free" : ""
                const prefix = screen.staleQueue ? ("STALE (" + screen.lastSuccessTime + ") · ") : ""
                return prefix + "↓ " + dl + "  ·  ↑ " + ul + (free ? "  ·  " + free : "")
            }
        }

        TerminalButton {
            text: "Queue (" + screen.displayedTorrents.length + ")"
            selected: screen.viewMode === "queue"
            onClicked: screen.viewMode = "queue"
        }

        TerminalButton {
            text: "Add Media"
            selected: screen.viewMode === "add"
            onClicked: screen.viewMode = "add"
        }

        IconControl {
            glyphName: "refresh"
            Accessible.name: "Refresh downloads"
            enabled: screen.core.connected
            onClicked: screen.refreshAll()
        }
    }

    TerminalText {
        Layout.fillWidth: true
        visible: !!screen.actionFeedback || (screen.queueFailed && !!screen.statusData?.message)
        text: screen.actionFeedback || (screen.statusData?.message + (screen.staleQueue ? " Showing cached queue from " + screen.lastSuccessTime + "." : "")) || ""
        color: Theme.warning
        wrapMode: Text.Wrap
        micro: true
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: screen.viewMode === "queue"
        spacing: Theme.small

        TerminalText {
            Layout.fillWidth: true
            visible: screen.displayedTorrents.length === 0
            text: screen.loadingQueue ? "Loading qBittorrent transfers…"
                : screen.queueFailed ? (screen.statusData?.message || "qBittorrent queue unavailable.")
                : "Queue is empty (0 transfers in qBittorrent)."
            color: screen.queueFailed ? Theme.warning : Theme.muted
        }

        Repeater {
            model: screen.displayedTorrents
            delegate: Panel {
                id: torrentCard
                required property var modelData
                readonly property string st: modelData.state || "unknown"
                readonly property string stLabel: (modelData.state_label || st).toUpperCase()
                readonly property bool isStopped: st.indexOf("paused") === 0 || st.indexOf("stopped") === 0
                readonly property bool isErrored: st === "error" || st === "missingFiles"
                Layout.fillWidth: true
                padding: 10

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalText {
                            Layout.fillWidth: true
                            text: torrentCard.modelData.name || "Unnamed transfer"
                            font.family: Theme.display
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                        }
                        StatusTag {
                            text: torrentCard.stLabel
                            indicator: torrentCard.isErrored ? Theme.danger
                                : torrentCard.isStopped ? Theme.muted
                                : torrentCard.modelData.progress >= 100 ? Theme.success : Theme.cyan
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 6
                        radius: 3
                        color: Theme.background
                        border.color: Theme.border
                        Rectangle {
                            width: Math.max(0, Math.min(1, (torrentCard.modelData.progress || 0) / 100)) * parent.width
                            height: parent.height
                            radius: 3
                            color: torrentCard.isErrored ? Theme.danger
                                : torrentCard.modelData.progress >= 100 ? Theme.success : Theme.accent
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.small
                        TerminalText {
                            Layout.fillWidth: true
                            micro: true
                            color: torrentCard.isErrored ? Theme.warning : Theme.muted
                            elide: Text.ElideRight
                            text: (torrentCard.modelData.progress || 0) + "%  ·  "
                                + screen.formatBytes(torrentCard.modelData.downloaded) + " / " + screen.formatBytes(torrentCard.modelData.size)
                                + (torrentCard.modelData.dlspeed > 0 ? "  ·  ↓ " + screen.formatBytes(torrentCard.modelData.dlspeed) + "/s" : "")
                                + (torrentCard.modelData.upspeed > 0 ? "  ·  ↑ " + screen.formatBytes(torrentCard.modelData.upspeed) + "/s" : "")
                                + (torrentCard.modelData.progress < 100 && !torrentCard.isStopped ? "  ·  ETA " + screen.formatEta(torrentCard.modelData.eta) : "")
                                + (torrentCard.modelData.error ? "  ·  " + torrentCard.modelData.error : "")
                        }
                        TerminalButton {
                            text: torrentCard.isStopped ? "Start" : "Stop"
                            onClicked: screen.core.controlTorrent(
                                torrentCard.modelData.hash,
                                torrentCard.isStopped
                                    ? (torrentCard.st.indexOf("stopped") === 0 ? "start" : "resume")
                                    : (torrentCard.st.indexOf("stopped") === 0 || torrentCard.st === "downloading" || torrentCard.st === "stalledDL" || torrentCard.st === "uploading" || torrentCard.st === "stalledUP" ? "stop" : "pause")
                            )
                        }
                        TerminalButton {
                            text: "Recheck"
                            subtle: true
                            onClicked: screen.core.controlTorrent(torrentCard.modelData.hash, "recheck")
                        }
                    }
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: screen.viewMode === "add"
        spacing: Theme.gap

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.small

            TerminalButton {
                text: "Movies (Radarr)"
                selected: screen.arrService === "radarr"
                onClicked: { screen.arrService = "radarr"; screen.lookupItems = []; screen.actionFeedback = "" }
            }
            TerminalButton {
                text: "TV Shows (Sonarr)"
                selected: screen.arrService === "sonarr"
                onClicked: { screen.arrService = "sonarr"; screen.lookupItems = []; screen.actionFeedback = "" }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.small
            TerminalField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: screen.arrService === "radarr" ? "Search movies…" : "Search TV shows…"
                Accessible.name: "Search media to download"
                onAccepted: screen.runLookup()
            }
            TerminalButton {
                text: screen.loadingLookup ? "Searching…" : "Search"
                primary: true
                enabled: screen.core.connected && !screen.loadingLookup
                onClicked: screen.runLookup()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.small
            readonly property var svcOpts: screen.optionsData[screen.arrService] || ({})
            readonly property var profiles: svcOpts.profiles || []
            readonly property var folders: svcOpts.folders || []

            TerminalSelect {
                id: profilePicker
                Layout.fillWidth: true
                Accessible.name: "Quality profile"
                model: parent.profiles.length ? parent.profiles.map(p => p.name) : ["Default profile unavailable"]
            }
            TerminalSelect {
                id: folderPicker
                Layout.fillWidth: true
                Accessible.name: "Root folder"
                model: parent.folders.length ? parent.folders.map(f => f.path) : ["Default folder unavailable"]
            }
            TerminalSelect {
                id: monitorPicker
                visible: screen.arrService === "sonarr"
                Accessible.name: "Episode monitor mode"
                model: ["All seasons", "Future only", "Latest season"]
                onActivated: index => screen.monitorMode = ["all", "future", "latest"][index]
            }
        }

        Repeater {
            model: screen.lookupItems
            delegate: Panel {
                id: resultCard
                required property var modelData
                readonly property var svcOpts: screen.optionsData[screen.arrService] || ({})
                readonly property var profiles: svcOpts.profiles || []
                readonly property var folders: svcOpts.folders || []
                Layout.fillWidth: true
                padding: 10

                RowLayout {
                    anchors.fill: parent
                    spacing: Theme.gap

                    Rectangle {
                        Layout.preferredWidth: 56
                        Layout.preferredHeight: 84
                        radius: 4
                        color: Theme.background
                        border.color: Theme.border
                        clip: true
                        Image {
                            anchors.fill: parent
                            source: resultCard.modelData.poster || ""
                            fillMode: Image.PreserveAspectCrop
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        RowLayout {
                            Layout.fillWidth: true
                            TerminalText {
                                Layout.fillWidth: true
                                text: resultCard.modelData.title + (resultCard.modelData.year ? " (" + resultCard.modelData.year + ")" : "")
                                font.family: Theme.display
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                            StatusTag {
                                visible: resultCard.modelData.in_library === true
                                text: "IN LIBRARY"
                                indicator: Theme.success
                            }
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: resultCard.modelData.overview || "No description available."
                            color: Theme.muted
                            micro: true
                            wrapMode: Text.Wrap
                            maximumLineCount: 3
                            elide: Text.ElideRight
                        }
                    }

                    TerminalButton {
                        text: resultCard.modelData.in_library ? "Added" : "Download"
                        primary: !resultCard.modelData.in_library
                        enabled: screen.core.connected && !resultCard.modelData.in_library
                            && resultCard.profiles.length > 0 && resultCard.folders.length > 0
                        onClicked: {
                            const prof = resultCard.profiles[Math.max(0, profilePicker.currentIndex)]
                            const fold = resultCard.folders[Math.max(0, folderPicker.currentIndex)]
                            screen.core.addDownloadMedia(screen.arrService, {
                                id: resultCard.modelData.id,
                                title: resultCard.modelData.title,
                                quality_profile_id: prof.id,
                                root_folder_path: fold.path,
                                monitor: screen.monitorMode
                            })
                        }
                    }
                }
            }
        }
    }
}
