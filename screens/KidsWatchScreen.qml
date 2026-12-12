import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: watch
    required property var core
    required property var profile
    property var approvedPlex: []
    property bool overlayBlocking: false
    property string activeTab: "youtube" // youtube | plex
    property bool justSynced: false
    property bool wasBusy: false
    readonly property bool isRefreshing: Boolean(core && core.juniorBusy)
    signal backRequested()
    signal openPlexItemRequested(var item)

    onIsRefreshingChanged: {
        if (wasBusy && !isRefreshing) {
            justSynced = true
            syncedReset.restart()
        }
        wasBusy = isRefreshing
    }

    Timer {
        id: syncedReset
        interval: 1800
        onTriggered: watch.justSynced = false
    }

    radius: 24
    color: Qt.rgba(0.05, 0.08, 0.20, 0.88)
    border.width: 1.8
    border.color: activeTab === "youtube" ? Qt.rgba(0.97, 0.44, 0.44, 0.55) : Qt.rgba(0.38, 0.65, 0.98, 0.55)

    readonly property bool youtubeLiveActive: visible && activeTab === "youtube" && !overlayBlocking

    readonly property var displayPlexItems: {
        if (approvedPlex && approvedPlex.length > 0) return approvedPlex
        const libs = (profile && profile.approved_plex_libraries) || []
        const catalog = (core && core.mediaCatalog) ? core.mediaCatalog : ({})
        const items = catalog.items || catalog.recent || catalog.movies || []
        if (!Array.isArray(items) || libs.length === 0) return []
        const lower = libs.map(x => String(x || "").toLowerCase())
        return items.filter(it => {
            const lib = String(it.library || it.section || it.library_title || "").toLowerCase()
            return lib && lower.some(l => lib.indexOf(l) >= 0)
        }).slice(0, 24)
    }

    onVisibleChanged: {
        if (visible && core && core.refreshJuniorState) core.refreshJuniorState()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== WATCH HEADER & TAB SWITCHER ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            // YouTube Tab
            Rectangle {
                implicitHeight: 44; implicitWidth: 162; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0.0; color: watch.activeTab === "youtube" ? "#EF4444" : Qt.rgba(1, 1, 1, 0.09) }
                    GradientStop { position: 1.0; color: watch.activeTab === "youtube" ? "#B91C1C" : Qt.rgba(1, 1, 1, 0.05) }
                }
                border.width: watch.activeTab === "youtube" ? 2 : 1
                border.color: watch.activeTab === "youtube" ? "#FCA5A5" : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    anchors.centerIn: parent; spacing: 8
                    Text { text: "▶"; color: "#FFFFFF"; font.pixelSize: 16; font.bold: true }
                    Text { text: "YouTube"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                }
                KidsTapFeedback { onTapped: watch.activeTab = "youtube" }
                Accessible.role: Accessible.Button; Accessible.name: "YouTube"
            }

            // Approved Plex Tab
            Rectangle {
                implicitHeight: 44; implicitWidth: 214; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0.0; color: watch.activeTab === "plex" ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.09) }
                    GradientStop { position: 1.0; color: watch.activeTab === "plex" ? "#1D4ED8" : Qt.rgba(1, 1, 1, 0.05) }
                }
                border.width: watch.activeTab === "plex" ? 2 : 1
                border.color: watch.activeTab === "plex" ? "#93C5FD" : Qt.rgba(1, 1, 1, 0.20)
                RowLayout {
                    anchors.centerIn: parent; spacing: 8
                    Text { text: "🎬"; font.pixelSize: 17 }
                    Text {
                        text: "Plex" + (watch.displayPlexItems.length > 0 ? (" (" + watch.displayPlexItems.length + ")") : "")
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true
                    }
                }
                KidsTapFeedback {
                    onTapped: {
                        watch.activeTab = "plex"
                        if (watch.core && watch.core.refreshJuniorState) watch.core.refreshJuniorState(false)
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Approved Plex"
            }

            Item { Layout.fillWidth: true }

            // Inline YouTube Browser Controls
            RowLayout {
                visible: watch.activeTab === "youtube"
                spacing: 8

                Repeater {
                    model: [
                        { label: "←", tip: "Back", act: "back" },
                        { label: "→", tip: "Forward", act: "forward" },
                        { label: "⌂ Home", tip: "YouTube Home", act: "home" },
                        { label: "↻", tip: "Reload", act: "reload" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        implicitHeight: 38
                        implicitWidth: Math.max(44, navLbl.implicitWidth + 24)
                        radius: 19
                        color: Qt.rgba(1, 1, 1, 0.11)
                        border.width: 1; border.color: Qt.rgba(0.80, 0.90, 1.0, 0.28)
                        Text { id: navLbl; anchors.centerIn: parent; text: modelData.label; color: "#FFFFFF"; font.pixelSize: 15; font.bold: true }
                        KidsTapFeedback {
                            onTapped: {
                                if (modelData.act === "back") ytView.goBack()
                                else if (modelData.act === "forward") ytView.goForward()
                                else if (modelData.act === "home") ytView.goHome()
                                else if (modelData.act === "reload") ytView.reload()
                            }
                        }
                        Accessible.role: Accessible.Button; Accessible.name: modelData.tip
                    }
                }

                Rectangle {
                    implicitHeight: 38; implicitWidth: 122; radius: 19
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "#4F46E5" }
                        GradientStop { position: 1.0; color: "#EC4899" }
                    }
                    border.width: 1.5; border.color: "#FDE68A"
                    Text { anchors.centerIn: parent; text: "⛶ Fullscreen"; color: "#FFFFFF"; font.pixelSize: 13; font.bold: true }
                    KidsTapFeedback { onTapped: ytView.enterFullscreen() }
                }
            }

            // Plex Refresh Button (with clear active syncing & synced states!)
            Rectangle {
                visible: watch.activeTab === "plex"
                implicitHeight: 40; implicitWidth: 128; radius: 20
                gradient: Gradient {
                    GradientStop {
                        position: 0.0
                        color: watch.isRefreshing ? "#0284C7" : watch.justSynced ? "#16A34A" : "#2563EB"
                    }
                    GradientStop {
                        position: 1.0
                        color: watch.isRefreshing ? "#0369A1" : watch.justSynced ? "#15803D" : "#1E40AF"
                    }
                }
                border.width: 1.8
                border.color: watch.isRefreshing ? "#7DD3FC" : watch.justSynced ? "#86EFAC" : "#93C5FD"
                Text {
                    anchors.centerIn: parent
                    text: watch.isRefreshing ? "↻ Syncing…" : watch.justSynced ? "✓ Updated" : "↻ Refresh"
                    color: "#FFFFFF"; font.pixelSize: 14; font.bold: true
                }
                KidsTapFeedback {
                    onTapped: {
                        watch.justSynced = false
                        watch.wasBusy = true
                        if (watch.core && watch.core.refreshJuniorState) watch.core.refreshJuniorState(true)
                    }
                }
                Accessible.role: Accessible.Button; Accessible.name: "Refresh Approved Plex"
            }
        }

        // ==================== STAGE CONTENT ====================
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // ---- 1. LIVE IN-WINDOW SIGNED-IN YOUTUBE STAGE ----
            Rectangle {
                anchors.fill: parent
                visible: watch.activeTab === "youtube"
                radius: 18
                color: "#090D18"
                border.width: 1.5
                border.color: Qt.rgba(0.97, 0.44, 0.44, 0.35)

                // Background preview / loading state (native Android WebView renders directly on top)
                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 12
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 92; height: 64; radius: 18
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#EF4444" }
                            GradientStop { position: 1.0; color: "#B91C1C" }
                        }
                        Text { anchors.centerIn: parent; text: "▶"; color: "#FFFFFF"; font.pixelSize: 32; font.bold: true }
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "YouTube In-Window Player"
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: Qt.platform.os === "android"
                            ? "Loading signed-in YouTube right inside ASTRA-KIDS..."
                            : "Live signed-in YouTube WebView renders directly in this frame on Android tablets."
                        color: "#9BB5D9"; font.pixelSize: 14
                    }
                }

                // Native Android Embedded WebView synced to exact QML viewport coordinates
                EmbeddedYouTube {
                    id: ytView
                    anchors.fill: parent
                    anchors.margins: 2
                    active: watch.youtubeLiveActive
                    initialUrl: "https://www.youtube.com/"
                }
            }

            // ---- 2. APPROVED PLEX MOVIES & TV SHOWS POSTER SHELF ----
            Item {
                anchors.fill: parent
                visible: watch.activeTab === "plex"

                GridView {
                    id: plexGrid
                    anchors.fill: parent
                    clip: true
                    visible: watch.displayPlexItems.length > 0
                    readonly property int cols: Math.max(3, Math.floor(width / 205))
                    cellWidth: Math.floor(width / cols)
                    cellHeight: 276
                    model: watch.displayPlexItems

                    delegate: Item {
                        required property var modelData
                        required property int index
                        width: plexGrid.cellWidth - 12
                        height: plexGrid.cellHeight - 12
                        readonly property string resolvedPoster: {
                            const raw = modelData.poster_url || modelData.artwork_url || ""
                            return (raw && watch.core && watch.core.juniorFullUrl) ? watch.core.juniorFullUrl(raw) : ""
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 18
                            color: "#111A36"
                            border.width: 1.8
                            border.color: Qt.rgba(0.45, 0.72, 1.0, 0.45)

                            // Gradient fallback behind poster
                            Rectangle {
                                anchors.fill: parent; anchors.margins: 1.5; radius: 16
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: index % 3 === 0 ? "#1D4ED8" : index % 3 === 1 ? "#6D28D9" : "#0F766E" }
                                    GradientStop { position: 1.0; color: "#0B1026" }
                                }
                            }

                            // Real Plex Poster Artwork
                            Image {
                                id: posterImg
                                anchors.fill: parent; anchors.margins: 2
                                visible: resolvedPoster.length > 0 && status === Image.Ready
                                source: resolvedPoster
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                smooth: true
                            }

                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.top: parent.top; anchors.topMargin: 56
                                visible: !(resolvedPoster.length > 0 && posterImg.status === Image.Ready)
                                text: String(modelData.kind || "").toLowerCase() === "show" ? "📺" : "🎬"
                                font.pixelSize: 52
                            }

                            // Top-right Type / Year Pill
                            Rectangle {
                                anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 10
                                implicitHeight: 24; implicitWidth: kindTxt.implicitWidth + 16; radius: 12
                                color: Qt.rgba(0.04, 0.07, 0.18, 0.84)
                                border.width: 1; border.color: Qt.rgba(0.60, 0.82, 1.0, 0.40)
                                Text {
                                    id: kindTxt; anchors.centerIn: parent
                                    text: (String(modelData.kind || "movie").toLowerCase() === "show" ? "TV SHOW" : "MOVIE")
                                          + (modelData.year ? (" · " + modelData.year) : "")
                                    color: "#93C5FD"; font.pixelSize: 10; font.bold: true
                                }
                            }

                            // Bottom Scrim + Title + Play Hint
                            Rectangle {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                anchors.margins: 1.5
                                height: 84; radius: 16
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.0) }
                                    GradientStop { position: 0.42; color: Qt.rgba(0.03, 0.05, 0.14, 0.86) }
                                    GradientStop { position: 1.0; color: Qt.rgba(0.03, 0.05, 0.14, 0.96) }
                                }
                                ColumnLayout {
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                    anchors.leftMargin: 12; anchors.rightMargin: 12; anchors.bottomMargin: 10
                                    spacing: 2
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.title || modelData.name || "Movie"
                                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true
                                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                    }
                                    Text {
                                        text: "▶ Tap to Watch"
                                        color: "#60A5FA"; font.pixelSize: 11; font.bold: true
                                    }
                                }
                            }

                            KidsTapFeedback {
                                pressedScale: 0.94
                                onTapped: watch.openPlexItemRequested(modelData)
                            }
                        }
                    }
                }

                // Friendly Empty State
                ColumnLayout {
                    anchors.centerIn: parent
                    width: Math.min(540, parent.width * 0.82)
                    visible: watch.displayPlexItems.length === 0
                    spacing: 12
                    Text { Layout.alignment: Qt.AlignHCenter; text: "🎬"; font.pixelSize: 56 }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "No Approved Plex Movies or Shows Yet"
                        color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 24; font.bold: true
                    }
                    Text {
                        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                        text: "Open NEXUS → ASTRA-KIDS (JUNIOR) → Approved Plex Movies & Shows to search your Plex library and approve favorites for " + String((watch.profile && watch.profile.child_name) || "Jensen") + "."
                        color: "#A9C4E4"; font.pixelSize: 15; wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
