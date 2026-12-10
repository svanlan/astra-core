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

    property string queueFilter: ""
    property string expandedHash: ""

    readonly property var filteredTorrents: {
        const q = queueFilter.trim().toLowerCase()
        if (!q) return displayedTorrents
        return displayedTorrents.filter(t => String(t.name || "").toLowerCase().indexOf(q) >= 0)
    }
    readonly property int downloadingCount: displayedTorrents.filter(t => String(t.state || "").toLowerCase().indexOf("dl") >= 0 || String(t.state || "").toLowerCase().indexOf("download") >= 0).length
    readonly property int uploadingCount: displayedTorrents.filter(t => String(t.state || "").toLowerCase().indexOf("up") >= 0 || String(t.state || "").toLowerCase().indexOf("seed") >= 0).length

    function cleanMediaTitle(raw) {
        const s = String(raw || "Unnamed transfer")
        const mEp = s.match(/^(.+?)[.\s_-]+(S\d{1,2}E\d{1,2})/i)
        if (mEp) return mEp[1].replace(/[._]+/g, " ").trim() + " — " + mEp[2].toUpperCase()
        const mYr = s.match(/^(.+?)[.\s_-]+((?:19|20)\d{2})\b/)
        if (mYr) return mYr[1].replace(/[._]+/g, " ").trim() + " (" + mYr[2] + ")"
        return s.replace(/[._]+/g, " ").trim()
    }

    function mediaBadges(item) {
        const raw = String(item?.name || "")
        const out = []
        if (/2160p|4k/i.test(raw)) out.push("4K")
        else if (/1080p/i.test(raw)) out.push("1080p")
        if (/hdr|dv|dolby/i.test(raw)) out.push("HDR")
        if (/hevc|x265|h265/i.test(raw)) out.push("HEVC")
        if (/web-?dl/i.test(raw)) out.push("WEB-DL")
        else if (/bluray|remux/i.test(raw)) out.push("BluRay")
        if (item?.size > 0) out.push(formatBytes(item.size))
        return out
    }

    // ==================== TRANSFER CONTROL HEADER ====================
    RowLayout {
        Layout.fillWidth: true
        spacing: 14

        Rectangle {
            Layout.preferredWidth: 44; Layout.preferredHeight: 44; radius: 22
            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
            border.width: 1.5; border.color: Theme.cyan
            Glyph { anchors.centerIn: parent; width: 20; height: 20; name: "queue"; ink: Theme.cyan }
        }

        TerminalText {
            text: "TRANSFER CONTROL"
            font.family: Theme.display
            font.pixelSize: 26
            font.weight: Font.Light
            font.letterSpacing: 3.0
        }

        Rectangle {
            readonly property string vpnState: screen.statusData?.vpn?.status || "unknown"
            readonly property bool vpnVerified: screen.statusData?.vpn?.verified === true
            implicitHeight: 32
            implicitWidth: vpnRow.implicitWidth + 24
            radius: 16
            color: !screen.core.connected ? Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.14)
                 : vpnVerified ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.14)
                 : Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.14)
            border.width: 1
            border.color: !screen.core.connected ? Theme.warning
                        : vpnVerified ? Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.6)
                        : Theme.warning
            RowLayout {
                id: vpnRow
                anchors.centerIn: parent
                spacing: 7
                Rectangle {
                    width: 8; height: 8; radius: 4
                    color: !screen.core.connected ? Theme.warning : parent.parent.vpnVerified ? Theme.success : Theme.warning
                }
                TerminalText {
                    text: !screen.core.connected ? "CORE OFFLINE"
                        : parent.parent.vpnVerified ? "VPN PROTECTED"
                        : parent.parent.vpnState === "degraded" || parent.parent.vpnState === "offline"
                          ? ("VPN " + parent.parent.vpnState.toUpperCase()) : "VPN UNVERIFIED"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.2
                    color: !screen.core.connected ? Theme.warning : parent.parent.vpnVerified ? Theme.success : Theme.warning
                }
            }
        }

        Item { Layout.fillWidth: true }

        IconControl {
            glyphName: "refresh"
            Accessible.name: "Refresh downloads"
            enabled: screen.core.connected
            onClicked: screen.refreshAll()
        }
    }

    // ==================== 3-TILE TELEMETRY STRIP ====================
    RowLayout {
        Layout.fillWidth: true
        spacing: 14

        // DOWNLINK
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 96; radius: 16
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1; border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
            RowLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    TerminalText { text: "↓  DOWNLINK"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.cyan }
                    TerminalText {
                        text: screen.displayedTransfer?.dl_speed !== undefined ? (screen.formatBytes(screen.displayedTransfer.dl_speed) + "/s") : "—"
                        font.family: Theme.mono; font.pixelSize: 28; font.weight: Font.DemiBold
                    }
                }
                Row {
                    spacing: 4; Layout.alignment: Qt.AlignBottom
                    Repeater {
                        model: [0.35, 0.55, 0.45, 0.85, 0.70, 0.95, 0.65]
                        delegate: Rectangle {
                            required property real modelData
                            width: 6; height: Math.max(8, modelData * 44); radius: 3
                            anchors.bottom: parent.bottom
                            color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.55)
                        }
                    }
                }
            }
        }

        // UPLINK
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 96; radius: 16
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1; border.color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.28)
            RowLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    TerminalText { text: "↑  UPLINK"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.violet }
                    TerminalText {
                        text: screen.displayedTransfer?.up_speed !== undefined ? (screen.formatBytes(screen.displayedTransfer.up_speed) + "/s") : "—"
                        font.family: Theme.mono; font.pixelSize: 28; font.weight: Font.DemiBold
                    }
                }
                Row {
                    spacing: 4; Layout.alignment: Qt.AlignBottom
                    Repeater {
                        model: [0.25, 0.40, 0.30, 0.60, 0.80, 0.50, 0.35]
                        delegate: Rectangle {
                            required property real modelData
                            width: 6; height: Math.max(8, modelData * 44); radius: 3
                            anchors.bottom: parent.bottom
                            color: Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.55)
                        }
                    }
                }
            }
        }

        // ACTIVE TRANSFERS
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 96; radius: 16
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
            RowLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    TerminalText { text: "ACTIVE TRANSFERS"; font.pixelSize: 11; font.letterSpacing: 1.8; color: Theme.muted }
                    RowLayout {
                        spacing: 12
                        TerminalText {
                            text: String(screen.displayedTorrents.length)
                            font.family: Theme.mono; font.pixelSize: 30; font.weight: Font.Bold
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: screen.downloadingCount + " Downloading · " + screen.uploadingCount + " Uploading"
                            font.pixelSize: 12; color: Theme.muted; elide: Text.ElideRight
                        }
                    }
                }
                Rectangle {
                    width: 44; height: 44; radius: 22
                    color: "transparent"
                    border.width: 3
                    border.color: screen.displayedTorrents.length > 0 ? Theme.cyan : Qt.rgba(1, 1, 1, 0.14)
                }
            }
        }
    }

    // ==================== MODE TABS + SEARCH ====================
    RowLayout {
        Layout.fillWidth: true
        spacing: 10

        TerminalButton {
            text: "Active (" + screen.displayedTorrents.length + ")"
            selected: screen.viewMode === "queue"
            onClicked: screen.viewMode = "queue"
        }
        TerminalButton {
            text: "Add Media (Radarr / Sonarr)"
            selected: screen.viewMode === "add"
            onClicked: screen.viewMode = "add"
        }
        Item { Layout.fillWidth: true }
        TerminalField {
            visible: screen.viewMode === "queue"
            Layout.preferredWidth: 260
            placeholderText: "Filter transfers..."
            Accessible.name: "Filter active transfers"
            text: screen.queueFilter
            onTextChanged: screen.queueFilter = text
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

    // ==================== ACTIVE TRANSFERS LIST ====================
    ColumnLayout {
        Layout.fillWidth: true
        visible: screen.viewMode === "queue"
        spacing: 12

        TerminalText {
            Layout.fillWidth: true
            visible: screen.filteredTorrents.length === 0
            text: screen.loadingQueue ? "Loading qBittorrent transfers…"
                : screen.queueFailed ? (screen.statusData?.message || "qBittorrent queue unavailable.")
                : "No active transfers in qBittorrent."
            color: screen.queueFailed ? Theme.warning : Theme.muted
        }

        Repeater {
            model: screen.filteredTorrents
            delegate: Rectangle {
                id: torrentCard
                required property var modelData
                readonly property string st: modelData.state || "unknown"
                readonly property bool isStopped: st.indexOf("paused") === 0 || st.indexOf("stopped") === 0
                readonly property bool isErrored: st === "error" || st === "missingFiles"
                readonly property bool isUploading: st.indexOf("up") >= 0 || st.indexOf("seed") >= 0
                readonly property real pct: Math.max(0, Math.min(100, Number(modelData.progress || 0)))
                readonly property bool expanded: screen.expandedHash === modelData.hash

                Layout.fillWidth: true
                implicitHeight: cardRow.implicitHeight + 28
                radius: 16
                color: Qt.rgba(1, 1, 1, 0.035)
                border.width: 1
                border.color: isErrored ? Qt.rgba(Theme.danger.r, Theme.danger.g, Theme.danger.b, 0.45)
                            : isUploading ? Qt.rgba(Theme.violet.r, Theme.violet.g, Theme.violet.b, 0.30)
                            : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.24)

                RowLayout {
                    id: cardRow
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 16

                    // Media artwork thumbnail or clean monogram
                    Rectangle {
                        Layout.preferredWidth: 74
                        Layout.preferredHeight: 96
                        radius: 10
                        clip: true
                        color: "#070E18"
                        border.color: Qt.rgba(1, 1, 1, 0.12)

                        Image {
                            anchors.fill: parent
                            source: torrentCard.modelData.artwork_url || ""
                            fillMode: Image.PreserveAspectCrop
                            visible: source !== ""
                            asynchronous: true
                        }
                        ColumnLayout {
                            anchors.centerIn: parent
                            visible: !(torrentCard.modelData.artwork_url || "")
                            spacing: 4
                            Glyph { Layout.alignment: Qt.AlignHCenter; width: 24; height: 24; name: "cinema"; ink: torrentCard.isUploading ? Theme.violet : Theme.cyan }
                            TerminalText {
                                Layout.alignment: Qt.AlignHCenter
                                text: torrentCard.isUploading ? "SEED" : "DL"
                                font.pixelSize: 10; font.letterSpacing: 1.4; color: Theme.muted
                            }
                        }
                    }

                    // Title, badges, luminous progress bar, telemetry
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 7

                        TerminalText {
                            Layout.fillWidth: true
                            text: screen.cleanMediaTitle(torrentCard.modelData.name)
                            font.family: Theme.display
                            font.pixelSize: 20
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            Repeater {
                                model: screen.mediaBadges(torrentCard.modelData)
                                delegate: Rectangle {
                                    required property string modelData
                                    height: 22; width: bTxt.implicitWidth + 14; radius: 6
                                    color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.10)
                                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.28)
                                    TerminalText { id: bTxt; anchors.centerIn: parent; text: modelData; font.pixelSize: 11; color: Theme.cyan }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12
                            HorizonProgressBar {
                                Layout.fillWidth: true
                                progress: torrentCard.pct / 100.0
                                startColor: torrentCard.isErrored ? Theme.danger : torrentCard.isUploading ? Theme.violet : Theme.cyan
                                endColor: torrentCard.isErrored ? Theme.warning : torrentCard.isUploading ? Theme.accent : Theme.violet
                            }
                            TerminalText {
                                text: Math.round(torrentCard.pct) + "%"
                                font.family: Theme.mono
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                color: torrentCard.isUploading ? Theme.violet : Theme.cyan
                            }
                        }

                        TerminalText {
                            Layout.fillWidth: true
                            font.pixelSize: 13
                            color: torrentCard.isErrored ? Theme.warning : Theme.muted
                            elide: Text.ElideRight
                            text: [
                                torrentCard.modelData.dlspeed > 0 ? ("↓ " + screen.formatBytes(torrentCard.modelData.dlspeed) + "/s") : "",
                                torrentCard.modelData.upspeed > 0 ? ("↑ " + screen.formatBytes(torrentCard.modelData.upspeed) + "/s") : "",
                                (torrentCard.modelData.downloaded > 0 ? screen.formatBytes(torrentCard.modelData.downloaded) + " of " : "") + screen.formatBytes(torrentCard.modelData.size),
                                (torrentCard.pct < 100 && !torrentCard.isStopped ? "ETA " + screen.formatEta(torrentCard.modelData.eta) : (torrentCard.modelData.state_label || torrentCard.st).toUpperCase())
                            ].filter(Boolean).join("  ·  ")
                        }

                        // Expandable raw filename + recheck details
                        TerminalText {
                            visible: torrentCard.expanded
                            Layout.fillWidth: true
                            text: "Source: " + (torrentCard.modelData.name || "")
                            font.family: Theme.mono
                            font.pixelSize: 11
                            color: Theme.muted
                            wrapMode: Text.WrapAnywhere
                        }
                    }

                    // Circular Pause/Resume & Secondary Action
                    RowLayout {
                        spacing: 8
                        Rectangle {
                            width: 48; height: 48; radius: 14
                            color: Qt.rgba(torrentCard.isUploading ? Theme.violet.r : Theme.cyan.r,
                                           torrentCard.isUploading ? Theme.violet.g : Theme.cyan.g,
                                           torrentCard.isUploading ? Theme.violet.b : Theme.cyan.b, 0.14)
                            border.width: 1.5
                            border.color: torrentCard.isUploading ? Theme.violet : Theme.cyan
                            Glyph {
                                anchors.centerIn: parent
                                width: 20; height: 20
                                name: torrentCard.isStopped ? "play" : "pause"
                                ink: torrentCard.isUploading ? Theme.violet : Theme.cyan
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: screen.core.controlTorrent(
                                    torrentCard.modelData.hash,
                                    torrentCard.isStopped
                                        ? (torrentCard.st.indexOf("stopped") === 0 ? "start" : "resume")
                                        : (torrentCard.st.indexOf("stopped") === 0 || torrentCard.st === "downloading" || torrentCard.st === "stalledDL" || torrentCard.st === "uploading" || torrentCard.st === "stalledUP" ? "stop" : "pause")
                                )
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: (torrentCard.isStopped ? "Resume " : "Pause ") + screen.cleanMediaTitle(torrentCard.modelData.name)
                        }
                        TerminalButton {
                            text: torrentCard.expanded ? "Less" : "Details"
                            subtle: true
                            onClicked: screen.expandedHash = torrentCard.expanded ? "" : torrentCard.modelData.hash
                        }
                        TerminalButton {
                            visible: torrentCard.expanded
                            text: "Recheck"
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
