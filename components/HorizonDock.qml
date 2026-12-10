pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// Fixed, non-scrolling 5-destination HORIZON bottom navigation dock with ASTRA centered.
Rectangle {
    id: dock
    property string activeSection: "command"
    property string astraState: "idle"
    property bool applicationsOpen: false
    property bool dimmed: false

    signal navigate(string sectionKey)
    signal toggleApplications()

    implicitHeight: 78
    color: Theme.rail
    opacity: dimmed ? 0.55 : 1.0

    // Top specular hairline
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 1
        color: Theme.hairline
    }

    readonly property string activeDest: {
        if (applicationsOpen) return "applications"
        if (activeSection === "command") return "home"
        if (activeSection === "lighting" || activeSection === "cameras") return "environment"
        if (activeSection === "voice") return "astra"
        if (activeSection === "cinema" || activeSection === "audio") return "entertainment"
        return "applications"
    }

    readonly property var items: [
        { id: "home", label: "Home", icon: "home", route: "command" },
        { id: "environment", label: "Environment", icon: "light", route: "lighting" },
        { id: "astra", label: "ASTRA", icon: "voice", route: "voice" },
        { id: "entertainment", label: "Entertainment", icon: "media", route: "cinema" },
        { id: "applications", label: "Applications", icon: "devices", route: "applications" }
    ]

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        spacing: 8

        Repeater {
            model: dock.items
            delegate: Item {
                id: navSlot
                required property var modelData
                readonly property bool isCenter: modelData.id === "astra"
                readonly property bool selected: dock.activeDest === modelData.id
                Layout.fillWidth: true
                Layout.fillHeight: true

                Rectangle {
                    anchors.centerIn: parent
                    width: Math.min(parent.width - 8, navSlot.isCenter ? 168 : 156)
                    height: 60
                    radius: navSlot.isCenter ? 30 : 16
                    color: navSlot.selected ? Theme.elevated : "transparent"
                    border.width: navSlot.selected ? 1.5 : 0
                    border.color: navSlot.isCenter ? Theme.violet : Theme.glacier

                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 10

                        AstraOrb {
                            visible: navSlot.isCenter
                            compact: true
                            implicitWidth: 34
                            implicitHeight: 34
                            stateName: dock.astraState
                        }

                        Glyph {
                            visible: !navSlot.isCenter
                            name: navSlot.modelData.icon
                            width: 22; height: 22
                            ink: navSlot.selected ? Theme.glacier : Theme.titanium
                        }

                        Text {
                            text: navSlot.modelData.label
                            font.family: navSlot.isCenter ? Theme.display : Theme.sans
                            font.pixelSize: navSlot.isCenter ? 19 : 17
                            font.weight: navSlot.selected || navSlot.isCenter ? Font.DemiBold : Font.Medium
                            color: navSlot.selected ? Theme.text : Theme.titanium
                        }
                    }

                    // Active bottom accent bar
                    Rectangle {
                        visible: navSlot.selected && !navSlot.isCenter
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 40
                        height: 3
                        radius: 2
                        color: Theme.glacier
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (navSlot.modelData.id === "applications") {
                                dock.toggleApplications()
                            } else {
                                dock.navigate(navSlot.modelData.route)
                            }
                        }
                    }
                }

                Accessible.role: Accessible.Button
                Accessible.name: navSlot.modelData.label + (navSlot.selected ? ", selected" : "")
            }
        }
    }
}
