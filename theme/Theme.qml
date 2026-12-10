pragma Singleton
import QtQuick
import QtCore as Core
import Astra

QtObject {
    id: theme

    property Core.Settings themePrefs: Core.Settings {
        category: "HorizonTheme"
        // "obsidian" (default) | "amber" | "midnight" | "contrast"
        property string preset: "obsidian"
        // "atomic" | "heliopause" | "deepspace" | "chronograph" | "minimal"
        property string ambientTheme: "atomic"
        property int ambientRotationMinutes: 0
        property bool ambientShowSeconds: false
        property bool ambientShowContext: true
    }

    property string preset: themePrefs.preset
    onPresetChanged: if (themePrefs.preset !== preset) themePrefs.preset = preset
    property string ambientTheme: themePrefs.ambientTheme
    onAmbientThemeChanged: if (themePrefs.ambientTheme !== ambientTheme) themePrefs.ambientTheme = ambientTheme
    property int ambientRotationMinutes: themePrefs.ambientRotationMinutes
    onAmbientRotationMinutesChanged: if (themePrefs.ambientRotationMinutes !== ambientRotationMinutes) themePrefs.ambientRotationMinutes = ambientRotationMinutes
    property bool ambientShowSeconds: themePrefs.ambientShowSeconds
    onAmbientShowSecondsChanged: if (themePrefs.ambientShowSeconds !== ambientShowSeconds) themePrefs.ambientShowSeconds = ambientShowSeconds
    property bool ambientShowContext: themePrefs.ambientShowContext
    onAmbientShowContextChanged: if (themePrefs.ambientShowContext !== ambientShowContext) themePrefs.ambientShowContext = ambientShowContext
    readonly property var ambientThemes: [
        { key: "atomic", label: "Atomic Age" },
        { key: "heliopause", label: "Heliopause" },
        { key: "deepspace", label: "Deep Space" },
        { key: "chronograph", label: "Chronograph" },
        { key: "minimal", label: "Minimal" }
    ]

    property Core.Settings homePrefs: Core.Settings {
        category: "HorizonHome"
        // "guardian" (featured live camera) | "intelligence" (ASTRA focal) | "surveillance" (multi-camera)
        property string layout: "guardian"
        // "live" (active HLS preview) | "snapshot" (low-power snapshot refresh)
        property string cameraMode: "live"
        property bool showRooms: true
        property bool showBriefing: true
        property bool showFavorites: true
        property string favorites: "clock,agenda,cinema,audio"
        property string pinnedLightsJson: "[]"
    }

    property string homeLayout: homePrefs.layout
    onHomeLayoutChanged: if (homePrefs.layout !== homeLayout) homePrefs.layout = homeLayout
    readonly property var homeLayouts: [
        { key: "intelligence", label: "Intelligence View" },
        { key: "guardian", label: "Guardian (Camera) View" },
        { key: "entertainment", label: "Entertainment & Environment" },
        { key: "surveillance", label: "Surveillance View" }
    ]
    property string homeCameraMode: homePrefs.cameraMode
    onHomeCameraModeChanged: if (homePrefs.cameraMode !== homeCameraMode) homePrefs.cameraMode = homeCameraMode
    property bool homeShowRooms: homePrefs.showRooms
    onHomeShowRoomsChanged: if (homePrefs.showRooms !== homeShowRooms) homePrefs.showRooms = homeShowRooms
    property bool homeShowBriefing: homePrefs.showBriefing
    onHomeShowBriefingChanged: if (homePrefs.showBriefing !== homeShowBriefing) homePrefs.showBriefing = homeShowBriefing
    property bool homeShowFavorites: homePrefs.showFavorites
    onHomeShowFavoritesChanged: if (homePrefs.showFavorites !== homeShowFavorites) homePrefs.showFavorites = homeShowFavorites
    property string homeFavorites: homePrefs.favorites
    onHomeFavoritesChanged: if (homePrefs.favorites !== homeFavorites) homePrefs.favorites = homeFavorites
    property string homePinnedLightsJson: homePrefs.pinnedLightsJson
    onHomePinnedLightsJsonChanged: if (homePrefs.pinnedLightsJson !== homePinnedLightsJson) homePrefs.pinnedLightsJson = homePinnedLightsJson
    readonly property var presets: [
        { key: "obsidian", label: "Horizon Obsidian" },
        { key: "amber", label: "Starship Amber" },
        { key: "midnight", label: "Midnight Minimal" },
        { key: "contrast", label: "High-Contrast Daylight" }
    ]

    // Core HORIZON palette tokens (WCAG 2.2 AA/AAA contrast-verified)
    readonly property color obsidian: preset === "contrast" ? "#000000"
                                    : preset === "midnight" ? "#04070B"
                                    : preset === "amber" ? "#070A0D"
                                    : "#080D14"
    readonly property color midnight: preset === "contrast" ? "#0D1117"
                                    : preset === "midnight" ? "#0A121D"
                                    : preset === "amber" ? "#0D151B"
                                    : "#121F30"
    readonly property color elevated: preset === "contrast" ? "#161B22"
                                    : preset === "midnight" ? "#101B2B"
                                    : preset === "amber" ? "#15232C"
                                    : "#1A2B42"
    readonly property color titanium: preset === "contrast" ? "#E2E8F0"
                                    : preset === "midnight" ? "#94A3B8"
                                    : "#B5C5D2"
    readonly property color glacier: preset === "amber" ? "#5CE1E6"
                                   : preset === "contrast" ? "#7CE8FF"
                                   : "#80DEF4"
    readonly property color champagne: preset === "amber" ? "#F5A623"
                                     : preset === "contrast" ? "#FFD166"
                                     : "#DFB981"
    readonly property color violet: preset === "amber" ? "#B4A4F4"
                                  : preset === "contrast" ? "#C4B5FD"
                                  : "#A899ED"
    readonly property color critical: "#F87171"
    readonly property color hairline: preset === "contrast" ? "#64748B" : "#24B5C5D2"
    readonly property color darkInk: "#080D14"

    // Established semantic tokens & compatibility aliases (preserves all existing screens)
    readonly property color background: obsidian
    readonly property color rail: preset === "contrast" ? "#05070A" : "#0A121C"
    readonly property color panel: midnight
    readonly property color surface: elevated
    readonly property color border: preset === "contrast" ? "#94A3B8" : "#2B4058"
    readonly property color controlBorder: preset === "contrast" ? "#CBD5E1" : "#4A6480"
    readonly property color text: preset === "contrast" ? "#FFFFFF" : "#F1F6FA"
    readonly property color muted: titanium
    readonly property color accent: champagne
    readonly property color accentEdge: preset === "amber" ? "#C98543" : "#B8935B"
    readonly property color accentFill: preset === "amber" ? "#38200D" : "#2B2418"
    readonly property color cyan: glacier
    readonly property color success: "#86EFAC"
    readonly property color warning: champagne
    readonly property color danger: critical
    readonly property color overlay: "#EB080D14"
    readonly property color phosphor: text
    readonly property color amberText: text
    readonly property color secondary: "#55768D"

    // Typography (Rajdhani bundled technical sans with tabular numerals for telemetry/time)
    property FontLoader interfaceFont: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-Regular.ttf") }
    property FontLoader interfaceBold: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-Medium.ttf") }
    property FontLoader identityFont: FontLoader { source: Qt.resolvedUrl("../assets/fonts/Rajdhani-SemiBold.ttf") }
    readonly property string sans: interfaceFont.status === FontLoader.Ready ? interfaceFont.name : "sans-serif"
    readonly property string display: identityFont.status === FontLoader.Ready ? identityFont.name : sans
    readonly property string mono: Qt.platform.os === "osx" ? "Menlo" : "monospace"

    readonly property real textScale: AppearanceSettings.largeText ? 1.2 : 1.0
    readonly property int body: Math.round(20 * textScale)
    readonly property int caption: Math.round(16 * textScale)
    readonly property int title: Math.round(28 * textScale)
    readonly property int touch: AppearanceSettings.largeText ? 60 : 56
    readonly property int gap: 12
    readonly property int padding: 16
    readonly property int small: 8
    readonly property int radius: 16
    readonly property int radiusLg: 22
    readonly property int mediumBreakpoint: 720
    readonly property int wideBreakpoint: 1100
    readonly property bool motion: !AppearanceSettings.reducedMotion && !AppearanceSettings.systemReducedMotion
    readonly property int fast: motion ? 120 : 0
    readonly property int transition: motion ? 200 : 0
}
