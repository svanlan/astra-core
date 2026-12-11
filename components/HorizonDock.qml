pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Astra

// Refined 2051 HORIZON 5-destination bottom navigation:
// Continuous luminous bar with floating centered ASTRA orb, zero rectangular button boxes.
Rectangle {
    id: dock
    property string activeSection: "command"
    property string astraState: "idle"
    property bool applicationsOpen: false
    property bool dimmed: false

    signal navigate(string sectionKey)
    signal toggleApplications()

    implicitHeight: 74
    color: Theme.chromeBg
    opacity: dimmed ? 0.35 : 1.0

    // Subtle top horizon hairline
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 1
        color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.26)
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
        anchors.leftMargin: 32
        anchors.rightMargin: 32
        spacing: 0

        Repeater {
            model: dock.items
            delegate: Item {
                id: navSlot
                required property var modelData
                readonly property bool isCenter: modelData.id === "astra"
                readonly property bool selected: dock.activeDest === modelData.id
                Layout.fillWidth: true
                Layout.fillHeight: true

                // Dynamic luminous pill wrapping actual icon + label content
                Rectangle {
                    visible: navSlot.selected
                    anchors.centerIn: parent
                    width: Math.max(88, navContent.implicitWidth + 32)
                    height: 44
                    radius: 22
                    color: navSlot.isCenter ? "#26A899ED" : "#1A80DEF4"
                }

                RowLayout {
                    id: navContent
                    anchors.centerIn: parent
                    spacing: 10

                    AstraOrb {
                        visible: navSlot.isCenter
                        compact: true
                        implicitWidth: 38
                        implicitHeight: 38
                        stateName: dock.astraState
                    }

                    Glyph {
                        visible: !navSlot.isCenter
                        name: navSlot.modelData.icon
                        width: 21; height: 21
                        ink: navSlot.selected ? Theme.glacier : "#6D8296"
                    }

                    Text {
                        text: navSlot.modelData.label
                        font.family: navSlot.isCenter ? Theme.display : Theme.sans
                        font.pixelSize: navSlot.isCenter ? 20 : 17
                        font.letterSpacing: navSlot.isCenter ? 1.4 : 0.4
                        font.weight: navSlot.selected || navSlot.isCenter ? Font.DemiBold : Font.Normal
                        color: navSlot.selected ? Theme.text : "#7F95AA"
                    }
                }

                // Luminous indicator line at bottom edge
                Rectangle {
                    visible: navSlot.selected
                    anchors.bottom: parent.bottom
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: navSlot.isCenter ? 48 : 32
                    height: 2.5
                    radius: 2
                    color: navSlot.isCenter ? Theme.violet : Theme.glacier
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (navSlot.modelData.id === "applications") dock.toggleApplications()
                        else dock.navigate(navSlot.modelData.route)
                    }
                }

                Accessible.role: Accessible.Button
                Accessible.name: navSlot.modelData.label + (navSlot.selected ? ", selected" : "")
            }
        }
    }
}
