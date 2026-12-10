import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

ScreenPage {
    id: agendaScreen
    heading: "AGENDA"

    property var agendaData: ({})
    property string activeTab: "today"

    function refreshAgenda() {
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

    readonly property var visibleEvents: activeTab === "today"
        ? (agendaData.today_events || [])
        : activeTab === "tomorrow"
            ? (agendaData.tomorrow_events || [])
            : (agendaData.upcoming_events || [])

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            TerminalText {
                Layout.fillWidth: true
                text: "ASTRA AGENDA · " + (agendaData.timezone || "America/Chicago")
                font.family: Theme.display
                font.pixelSize: 22
                color: Theme.cyan
            }
            TerminalButton { text: "Today"; selected: activeTab === "today"; onClicked: activeTab = "today" }
            TerminalButton { text: "Tomorrow"; selected: activeTab === "tomorrow"; onClicked: activeTab = "tomorrow" }
            TerminalButton { text: "Upcoming"; selected: activeTab === "upcoming"; onClicked: activeTab = "upcoming" }
            TerminalButton { text: "Refresh"; onClicked: refreshAgenda() }
        }

        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 8
            model: visibleEvents
            delegate: Rectangle {
                required property var modelData
                width: ListView.view.width
                height: 68
                radius: 8
                color: Theme.panel
                border.color: modelData.source === "school" ? Theme.warning : Theme.cyan
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        TerminalText { text: modelData.title || ""; font.pixelSize: 18; color: Theme.text }
                        TerminalText {
                            text: (modelData.start_iso || "") + " · " + (modelData.calendar_name || "Calendar")
                                + (modelData.location ? " · " + modelData.location : "")
                            font.pixelSize: 13
                            color: Theme.muted
                        }
                    }
                    StatusTag {
                        text: modelData.source === "school" ? "SCHOOL" : "CALENDAR"
                        indicator: modelData.source === "school" ? Theme.warning : Theme.cyan
                    }
                }
            }
            TerminalText {
                anchors.centerIn: parent
                visible: visibleEvents.length === 0
                color: Theme.muted
                font.pixelSize: 18
                text: "No events scheduled for this window."
            }
        }
    }
}
