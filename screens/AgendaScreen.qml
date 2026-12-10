import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

Item {
    id: agendaScreen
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
        anchors.leftMargin: 30
        anchors.rightMargin: 30
        anchors.topMargin: 22
        anchors.bottomMargin: 16
        spacing: 18

        // Editorial header + window switcher
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                TerminalText {
                    text: "AGENDA & SCHOOL"
                    font.family: Theme.display
                    font.pixelSize: 28
                    font.weight: Font.Light
                    font.letterSpacing: 3.0
                }
                TerminalText {
                    text: Qt.formatDate(new Date(), "dddd · MMMM d") + " · " + (agendaData.timezone || "America/Chicago")
                    font.pixelSize: 14
                    color: Theme.muted
                }
            }

            TerminalButton { text: "Today"; selected: agendaScreen.activeTab === "today"; onClicked: agendaScreen.activeTab = "today" }
            TerminalButton { text: "Tomorrow"; selected: agendaScreen.activeTab === "tomorrow"; onClicked: agendaScreen.activeTab = "tomorrow" }
            TerminalButton { text: "Upcoming"; selected: agendaScreen.activeTab === "upcoming"; onClicked: agendaScreen.activeTab = "upcoming" }
            TerminalButton { text: "Refresh"; subtle: true; glyphName: "refresh"; onClicked: agendaScreen.refreshAgenda() }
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
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: 4
                    radius: 2
                    color: parent.isSchool ? Theme.accent : Theme.cyan
                }

                RowLayout {
                    id: evRow
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 18
                    anchors.topMargin: 12
                    anchors.bottomMargin: 12
                    spacing: 16

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        TerminalText {
                            Layout.fillWidth: true
                            text: modelData.title || ""
                            font.pixelSize: 20
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                        }
                        TerminalText {
                            Layout.fillWidth: true
                            text: [modelData.start_iso || "", modelData.calendar_name || "Calendar", modelData.location || ""].filter(Boolean).join(" · ")
                            font.pixelSize: 13
                            color: Theme.muted
                            elide: Text.ElideRight
                        }
                    }

                    Rectangle {
                        implicitHeight: 28
                        implicitWidth: badgeText.implicitWidth + 20
                        radius: 14
                        color: parent.parent.isSchool ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16) : Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.14)
                        TerminalText {
                            id: badgeText
                            anchors.centerIn: parent
                            text: parent.parent.parent.isSchool ? "SCHOOL" : "CALENDAR"
                            font.pixelSize: 11
                            font.letterSpacing: 1.4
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
                TerminalText {
                    Layout.alignment: Qt.AlignHCenter
                    color: Theme.muted
                    font.pixelSize: 19
                    text: "Schedule clear for this window"
                }
            }
        }
    }
}
