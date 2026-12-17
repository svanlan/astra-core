pragma ComponentBehavior: Bound
import QtCore
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

Item {
    id: guide
    signal play(var item, int position)
    property bool visibleGuide: false
    property bool suspended: false
    property string liveId: ""
    property string liveKey: ""
    property double liveStart: 0
    property double liveOffset: 0
    property string selectedKey: ""
    property double selection: 0
    property var rows: []
    property var titles: ({})
    property double skew: 0
    property double now: Date.now()
    property int shift: 0
    property string pending: ""
    property string notice: ""
    property bool busy: false
    property bool starred: false
    readonly property string path: "/v1/media/plex/channels"
    readonly property var core: VoiceController.core
    readonly property var filtered: rows.filter(r => (!starred || prefs.stars.includes(r.key))
        && (!search.text || (r.number + " " + r.name).toLowerCase().includes(search.text.toLowerCase())))
    readonly property var selected: filtered.find(r => r.key === selectedKey) || filtered[0]
    readonly property var slot: selected?.slots.find(s => s.start === selection && s.end > now)
        || selected?.slots.find(s => s.end > now)
    readonly property var title: slot ? titles[slot.id] : null
    readonly property double origin: Math.floor(now / 1800000) * 1800000 + shift * 1800000
    readonly property real rail: Math.min(210, width * 0.24)
    readonly property real unit: (width - rail) / 5400000
    Settings {
        id: prefs
        category: "Channels"
        property var stars: []
    }
    function clock(ms) { return Qt.formatTime(new Date(ms), "h:mm AP") }
    function refresh() {
        if (busy) return
        busy = true
        core.fetchCinema(path)
    }
    function command(action) {
        pending = action
        notice = ""
        if (action.startsWith("tune:")) { starred = false; search.clear() }
        refresh()
    }
    function livePosition() { return Math.max(1, Date.now() + skew - liveStart + liveOffset) }
    function tune(row) {
        const current = row?.slots.find(s => s.start <= now && now < s.end)
        if (!current) { notice = "Waiting for the next listing"; refresh(); return }
        selectedKey = liveKey = row.key
        selection = 0
        liveId = current.id
        liveStart = current.start
        liveOffset = current.offset
        play(Object.assign({}, titles[current.id], {broadcast: true}), livePosition())
    }
    function surf(delta) {
        if (!filtered.length) { notice = "No channels match"; return }
        const i = filtered.findIndex(r => r.key === (liveKey || selectedKey))
        tune(filtered[(Math.max(0, i) + delta + filtered.length) % filtered.length])
    }
    function dispatch(action) {
        if (action.startsWith("tune:")) {
            const name = action.slice(5).replace(/[^a-z0-9]/g, "")
            const row = rows.find(r => String(r.number) === name || r.name.toLowerCase().replace(/[^a-z0-9]/g, "") === name)
            if (row) tune(row)
            else notice = "Channel unavailable"
        } else if (action === "next") {
            const next = selected?.slots.find(s => s.start > now)
            if (next) { selection = next.start; shift = Math.min(3, Math.floor((selection-now)/1800000)) }
        } else if (action === "tv") {
            shift = 0
            selection = 0
        } else if (action === "over" && title) {
            liveKey = ""
            play(Object.assign({}, title, {broadcast:true}), 0)
        } else if (action) surf(action === "previous channel" ? -1 : 1)
        list.positionViewAtIndex(Math.max(0, filtered.findIndex(r => r.key === selectedKey)), ListView.Contain)
    }
    Connections {
        target: guide.core
        function onCinemaPageReady(path, data) {
            if (path !== guide.path) return
            guide.busy = false
            if (guide.core.kidsMode) return
            if (data.status === "loading") { retry.restart(); return }
            guide.notice = data.status === "ok" ? "" : "Plex unavailable · Tap Now to retry"
            if (!data.channels) { guide.pending = ""; return }
            guide.skew = data.now - Date.now()
            guide.now = data.now
            guide.titles = data.titles
            const oldIndex = list.contentY
            guide.rows = data.channels
            if (!guide.pending) {
                list.forceLayout()
                list.contentY = Math.min(oldIndex, Math.max(0, list.contentHeight-list.height))
            }
            const action = guide.pending
            guide.pending = ""
            if (action) guide.dispatch(action)
            if (guide.liveKey && !guide.rows.some(r => r.key === guide.liveKey)) {
                guide.liveKey = ""
                guide.stopLive()
            }
        }
    }
    signal stopLive()
    Timer { id: retry; interval: 3000; onTriggered: if (guide.visible || guide.liveKey) guide.refresh() }
    Timer { interval: 120000; repeat: true; running: guide.visible || !!guide.liveKey; onTriggered: guide.refresh() }
    Timer {
        interval: 1000
        repeat: true
        running: guide.visible || !!guide.liveKey
        onTriggered: {
            guide.now = Date.now() + guide.skew
            if (!guide.liveKey || guide.suspended || Qt.application.state !== Qt.ApplicationActive) return
            const row = guide.rows.find(r => r.key === guide.liveKey)
            const current = row?.slots.find(s => s.start <= guide.now && s.end > guide.now)
            if (current && (current.start !== guide.liveStart || current.id !== guide.liveId)) guide.tune(row)
            else if (!current && !retry.running && !guide.busy) retry.restart()
        }
    }
    ColumnLayout {
        anchors.fill: parent
        spacing: 6
        RowLayout {
            Layout.fillWidth: true
            TerminalText { text: "CHANNELS"; technical: true; color: Theme.accent; font.bold: true }
            TextField {
                id: search
                Layout.fillWidth: true
                Layout.minimumWidth: 80
                Layout.preferredHeight: Theme.touch
                placeholderText: "Filter by name or number"
                placeholderTextColor: Theme.muted
                color: Theme.text
                background: Rectangle { color: Theme.panel; border.color: Theme.border; radius: 8 }
            }
            TerminalButton { text: "★ Favorites"; selected: guide.starred; onClicked: guide.starred = !guide.starred }
            TerminalButton { text: "‹ 30m"; enabled: guide.shift > 0; onClicked: guide.shift-- }
            TerminalButton { text: guide.busy ? "Loading…" : "Now"; onClicked: guide.command("tv") }
            TerminalButton { text: "30m ›"; enabled: guide.shift < 3; onClicked: guide.shift++ }
        }
        TerminalText { visible: !!guide.notice; text: guide.notice; color: Theme.warning }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(178, Math.max(122, guide.height * 0.32))
            radius: 12
            color: Theme.panel
            visible: !!guide.title
            RowLayout {
                anchors.fill: parent
                anchors.margins: 9
                spacing: 14
                Image {
                    id: cover
                    Layout.preferredWidth: parent.height * 0.75
                    Layout.fillHeight: true
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    property string path: guide.title?.artwork_url || ""
                    onPathChanged: { source = ""; if (path) guide.core.fetchCinemaArtwork(path) }
                    Connections {
                        target: guide.core
                        function onCinemaArtworkReady(path, url) { if (path === cover.path) cover.source = url }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    TerminalText {
                        Layout.fillWidth: true
                        font.bold: true
                        font.pixelSize: Theme.body * 1.28
                        elide: Text.ElideRight
                        text: guide.title?.name || ""
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        color: Theme.accent
                        text: guide.title ? [guide.selected.name, guide.title.year, guide.title.rating,
                            Math.ceil(guide.title.duration/60000) + " min", guide.clock(guide.slot.start),
                            guide.slot.start <= guide.now ? Math.ceil((guide.slot.end-guide.now)/60000) + " min left" : "Upcoming"].filter(Boolean).join("   ·   ") : ""
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        wrapMode: Text.WordWrap
                        elide: Text.ElideRight
                        clip: true
                        micro: true
                        text: guide.title?.summary || ""
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        height: 4
                        color: Theme.border
                        Rectangle {
                            height: 4
                            color: Theme.accent
                            width: guide.slot ? parent.width * Math.max(0, Math.min(1,
                                (guide.now-guide.slot.start)/(guide.slot.end-guide.slot.start))) : 0
                        }
                    }
                }
                ColumnLayout {
                    TerminalButton { Layout.fillWidth: true; primary: true; text: "Watch live"; onClicked: guide.tune(guide.selected) }
                    TerminalButton {
                        Layout.fillWidth: true
                        text: guide.slot && guide.slot.start <= guide.now ? "Restart" : "On demand"
                        onClicked: { guide.liveKey = ""; guide.play(Object.assign({}, guide.title, {broadcast:true}), 0) }
                    }
                }
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 24
            TerminalText { text: "●  " + guide.clock(guide.now); color: Theme.accent; technical: true }
            Repeater {
                model: 3
                TerminalText {
                    required property int index
                    x: guide.rail + index*1800000*guide.unit
                    text: guide.clock(guide.origin + index*1800000)
                    technical: true
                    micro: true
                }
            }
        }
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 4
            model: guide.filtered
            ScrollBar.vertical: ScrollBar {}
            TerminalText {
                anchors.centerIn: parent
                visible: !list.count
                text: guide.busy || retry.running ? "Building the Plex guide…" : "No channels available · Check filters or refresh Now"
            }
            delegate: Item {
                id: line
                required property var modelData
                width: list.width
                height: Math.max(64, Theme.touch + 10)
                Rectangle {
                    width: guide.rail - 4
                    height: parent.height
                    radius: 8
                    color: Theme.surface
                    RowLayout {
                        anchors.fill: parent
                        spacing: 3
                        TerminalButton {
                            readonly property bool liked: prefs.stars.includes(line.modelData.key)
                            text: liked ? "★" : "☆"
                            selected: liked
                            Accessible.name: "Favorite " + line.modelData.name
                            onClicked: prefs.stars = liked ? prefs.stars.filter(k => k !== line.modelData.key) : prefs.stars.concat([line.modelData.key])
                        }
                        Image {
                            visible: !!line.modelData.logo
                            source: line.modelData.logo
                            Layout.preferredWidth: 32
                            Layout.preferredHeight: 32
                            fillMode: Image.PreserveAspectFit
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: line.modelData.number + "\n" + line.modelData.name
                            elide: Text.ElideRight
                            maximumLineCount: 2
                            font.bold: true
                            TapHandler { onTapped: guide.tune(line.modelData) }
                        }
                    }
                }
                Item {
                    x: guide.rail
                    width: parent.width-x
                    height: parent.height
                    clip: true
                    Repeater {
                        model: line.modelData.slots
                        Rectangle {
                            id: cell
                            required property var modelData
                            readonly property bool picked: guide.selected?.key === line.modelData.key && guide.slot?.start === modelData.start
                            x: Math.max(0, (modelData.start-guide.origin)*guide.unit)
                            width: Math.max(0, Math.min(line.width-guide.rail, (modelData.end-guide.origin)*guide.unit)-x-3)
                            height: line.height
                            visible: width > 0
                            radius: 8
                            clip: true
                            color: picked ? Theme.auraSecondary : Theme.panel
                            border.color: picked ? Theme.accent : Theme.hairline
                            TerminalText {
                                anchors.fill: parent
                                anchors.margins: 8
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                                maximumLineCount: 2
                                wrapMode: Text.WordWrap
                                text: guide.titles[cell.modelData.id]?.name || ""
                            }
                            TapHandler {
                                onTapped: { guide.selectedKey = line.modelData.key; guide.selection = cell.modelData.start }
                            }
                        }
                    }
                }
            }
        }
    }
    Rectangle {
        visible: guide.shift === 0 && list.count > 0
        color: Theme.accent
        opacity: 0.78
        x: guide.rail + (guide.now-guide.origin)*guide.unit
        width: 2
        y: list.y
        height: list.height
    }
}
