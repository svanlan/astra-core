pragma Singleton
import QtQuick
import Astra

QtObject {
    readonly property color background: "#030708"
    readonly property color rail: "#070D10"
    readonly property color panel: "#09141A"
    readonly property color surface: "#132229"
    readonly property color border: "#354A52"
    readonly property color controlBorder: "#70869A"
    readonly property color text: "#E7EEF1"
    readonly property color muted: "#ACBEC7"
    readonly property color accent: "#FFAC45"
    readonly property color accentEdge: "#C98543"
    readonly property color accentFill: "#38200D"
    readonly property color cyan: "#57DDDA"
    readonly property color success: "#89D6B4"
    readonly property color warning: "#FFCB7D"
    readonly property color danger: "#FF9E9E"
    readonly property color overlay: "#E6090E14"
    // Compatibility aliases keep established feature components on the shared palette.
    readonly property color phosphor: text
    readonly property color amberText: text
    readonly property color secondary: "#55768D"
    property FontLoader interfaceFont: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-Regular.ttf") }
    property FontLoader interfaceBold: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-Medium.ttf") }
    property FontLoader identityFont: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-SemiBold.ttf") }
    readonly property string sans: interfaceFont.status === FontLoader.Ready ? interfaceFont.name : "sans-serif"
    readonly property string display: identityFont.status === FontLoader.Ready ? identityFont.name : sans
    readonly property string mono: Qt.platform.os === "osx" ? "Menlo" : "monospace"
    readonly property real textScale: AppearanceSettings.largeText ? 1.2 : 1
    readonly property int body: Math.round(21 * textScale)
    readonly property int caption: Math.round(17 * textScale)
    readonly property int title: Math.round(28 * textScale)
    readonly property int touch: AppearanceSettings.largeText ? 56 : 48
    readonly property int gap: 10
    readonly property int padding: 14
    readonly property int small: 8
    readonly property int mediumBreakpoint: 720
    readonly property int wideBreakpoint: 1100
    readonly property bool motion: !AppearanceSettings.reducedMotion && !AppearanceSettings.systemReducedMotion
    readonly property int fast: motion ? 120 : 0
    readonly property int transition: motion ? 190 : 0
}
