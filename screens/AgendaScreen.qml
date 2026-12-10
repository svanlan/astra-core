import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

Item {
    id: agendaScreen
    property var agendaData: ({})
    property string activeTab: "today"

    function refreshAgenda() {
        if (!VoiceController.core.address) return
        const xhr = new XMLHttpRequest()
        xhr.open("GET", VoiceController.core.address + "/v1/agenda")
        xhr.onreadystatechange = function() {
            if (xhr.readyState === XMLHttpRequest.DONE && xhr.status === 200) {
                try { agendaData = JSON.parse(xhr.responseText) } catch (e) {}
            }
        }
        xhr.send()
    }

    Component.onCompleted: refreshAgenda()

    readonly property var schoolInfo: activeTab === "tomorrow" ? (agendaData.school_tomorrow || null) : (agendaData.school_today || null)
    readonly property var visibleEvents: activeTab === "today"
        ? (agendaData.today_events || [])
        : activeTab === "tomorrow"
            ? (agendaData.tomorrow_events || [])
            : (agendaData.upcoming_events || [])

    function schoolStatusLabel(s) {
        if (!s) return "School data unavailable"
        if (s.closure) return "NO SCHOOL · " + (s.closure.title || "Closure")
        if (s.classification === "weekend") return "Weekend · No School"
        if (s.classification === "early_dismissal") return "Early Dismissal" + (s.early_dismissal?.title ? " · " + s.early_dismissal.title : "")
        if (s.has_school === true) return "Regular School Day"
        return "Schedule Unverified"
    }

    // Continuous atmospheric Obsidian backdrop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.background }
            GradientStop { position: 1.0; color: "#050912" }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 30; anchors.rightMargin: 30
        anchors.topMargin: 20; anchors.bottomMargin: 16
        spacing: 16

        // Editorial header + window switcher
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true; spacing: 3
                TerminalText { text: "AGENDA & SCHOOL"; font.family: Theme.display; font.pixelSize: 28; font.weight: Font.Light; font.letterSpacing: 3.0 }
                TerminalText { text: Qt.formatDate(new Date(), "dddd · MMMM d") + " · " + (agendaData.timezone || "America/Chicago"); font.pixelSize: 14; color: Theme.muted }
            }
            TerminalButton { text: "Today"; selected: agendaScreen.activeTab === "today"; onClicked: agendaScreen.activeTab = "today" }
            TerminalButton { text: "Tomorrow"; selected: agendaScreen.activeTab === "tomorrow"; onClicked: agendaScreen.activeTab = "tomorrow" }
            TerminalButton { text: "Upcoming"; selected: agendaScreen.activeTab === "upcoming"; onClicked: agendaScreen.activeTab = "upcoming" }
            TerminalButton { text: "Refresh"; subtle: true; glyphName: "refresh"; onClicked: agendaScreen.refreshAgenda() }
        }

        // Central Primary School (District 51) Intelligence Card
        Rectangle {
            Layout.fillWidth: true
            visible: agendaScreen.schoolInfo !== null
            implicitHeight: schoolCol.implicitHeight + 28
            radius: 16
            color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.07)
            border.width: 1
            border.color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.36)

            ColumnLayout {
                id: schoolCol
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        TerminalText {
                            text: "CENTRAL PRIMARY SCHOOL · DISTRICT 51 (WASHINGTON, IL)"
                            font.pixelSize: 11; font.letterSpacing: 1.6; color: Theme.accent
                        }
                        TerminalText {
                            text: agendaScreen.schoolStatusLabel(agendaScreen.schoolInfo)
                            font.family: Theme.display; font.pixelSize: 22; font.weight: Font.DemiBold
                        }
                    }
                    Rectangle {
                        implicitHeight: 26; implicitWidth: freshTxt.implicitWidth + 18; radius: 13
                        readonly property bool stale: (agendaScreen.schoolInfo?.stale_sources || []).length > 0
                        color: stale ? Qt.rgba(Theme.warning.r, Theme.warning.g, Theme.warning.b, 0.16) : Qt.rgba(Theme.success.r, Theme.success.g, Theme.success.b, 0.16)
                        border.color: stale ? Theme.warning : Theme.success
                        TerminalText {
                            id: freshTxt; anchors.centerIn: parent
                            text: parent.stale ? "PARTIAL SYNC" : "VERIFIED"
                            font.pixelSize: 11; font.letterSpacing: 1.2
                            color: parent.stale ? Theme.warning : Theme.success
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 24

                    ColumnLayout {
                        spacing: 2
                        TerminalText { text: "START / DISMISSAL"; font.pixelSize: 10; font.letterSpacing: 1.4; color: Theme.muted }
                        TerminalText {
                            text: agendaScreen.schoolInfo?.has_school
                                  ? ((agendaScreen.schoolInfo.start_time || "8:20 AM") + " – " + (agendaScreen.schoolInfo.dismissal_time || "3:05 PM"))
                                  : "No classes scheduled"
                            font.pixelSize: 16; font.weight: Font.Medium; color: Theme.text
                        }
                    }

                    Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 34; color: Qt.rgba(1, 1, 1, 0.10) }

                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        TerminalText { text: "SCHOOL LUNCH MENU"; font.pixelSize: 10; font.letterSpacing: 1.4; color: Theme.muted }
                        TerminalText {
                            Layout.fillWidth: true
                            text: agendaScreen.schoolInfo?.lunch_menu || "Lunch menu not published for this date"
                            font.pixelSize: 15
                            color: agendaScreen.schoolInfo?.lunch_menu ? Theme.text : Theme.muted
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }

        // Hairline schedule timeline
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 12
            model: agendaScreen.visibleEvents
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: Rectangle {
                required property var modelData
                readonly property bool isSchool: modelData.source === "school"
                width: ListView.view.width
                height: Math.max(76, evRow.implicitHeight + 24)
                radius: 14
                color: isSchool ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.07) : Qt.rgba(1, 1, 1, 0.03)
                border.color: isSchool ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.32) : Qt.rgba(1, 1, 1, 0.08)

                Rectangle {
                    anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                    width: 4; radius: 2
                    color: parent.isSchool ? Theme.accent : Theme.cyan
                }

                RowLayout {
                    id: evRow
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 18; anchors.topMargin: 12; anchors.bottomMargin: 12
                    spacing: 16

                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 4
                        TerminalText { Layout.fillWidth: true; text: modelData.title || ""; font.pixelSize: 20; font.weight: Font.Medium; elide: Text.ElideRight }
                        TerminalText {
                            Layout.fillWidth: true
                            text: [modelData.start_iso || "", modelData.calendar_name || "Calendar", modelData.location || ""].filter(Boolean).join(" · ")
                            font.pixelSize: 13; color: Theme.muted; elide: Text.ElideRight
                        }
                    }

                    Rectangle {
                        implicitHeight: 28; implicitWidth: badgeText.implicitWidth + 20; radius: 14
                        color: parent.parent.isSchool ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16) : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                        TerminalText {
                            id: badgeText; anchors.centerIn: parent
                            text: parent.parent.parent.isSchool ? "SCHOOL" : "CALENDAR"
                            font.pixelSize: 11; font.letterSpacing: 1.4
                            color: parent.parent.parent.isSchool ? Theme.accent : Theme.cyan
                        }
                    }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent
                visible: agendaScreen.visibleEvents.length === 0
                spacing: 8
                Glyph { Layout.alignment: Qt.AlignHCenter; width: 40; height: 40; name: "orbit"; ink: Theme.muted }
                TerminalText { Layout.alignment: Qt.AlignHCenter; color: Theme.muted; font.pixelSize: 19; text: "No calendar events scheduled for this window" }
            }
        }
    }
}
