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
        { key: "daylight", label: "High-Contrast Daylight" },
        { key: "emerald", label: "Matrix Phosphor" },
        { key: "crimson", label: "Red Alert" },
        { key: "synthwave", label: "Outrun 1984" },
        { key: "nordic", label: "Arctic Frost" }
    ]

    readonly property bool isDaylight: preset === "daylight" || preset === "contrast"
    readonly property bool isAmber: preset === "amber"
    readonly property bool isMidnight: preset === "midnight"
    readonly property bool isEmerald: preset === "emerald"
    readonly property bool isCrimson: preset === "crimson"
    readonly property bool isSynthwave: preset === "synthwave"
    readonly property bool isNordic: preset === "nordic"

    // Dramatic per-theme atmospheric backdrop & chrome tokens
    readonly property color bgTop: isDaylight ? "#F1F5FA"
                                 : isAmber ? "#140A04"
                                 : isMidnight ? "#070412"
                                 : isEmerald ? "#020C07"
                                 : isCrimson ? "#120407"
                                 : isSynthwave ? "#0D041C"
                                 : isNordic ? "#131E2B"
                                 : "#040810"
    readonly property color bgMid: isDaylight ? "#E4ECF5"
                                 : isAmber ? "#211106"
                                 : isMidnight ? "#100824"
                                 : isEmerald ? "#05190F"
                                 : isCrimson ? "#1F070C"
                                 : isSynthwave ? "#190730"
                                 : isNordic ? "#1B2A3B"
                                 : "#070E1A"
    readonly property color bgBottom: isDaylight ? "#D4E0EE"
                                    : isAmber ? "#2E1708"
                                    : isMidnight ? "#1B0D36"
                                    : isEmerald ? "#092618"
                                    : isCrimson ? "#2E0A12"
                                    : isSynthwave ? "#2B0B45"
                                    : isNordic ? "#24384E"
                                    : "#0B1424"
    readonly property color chromeBg: isDaylight ? "#FFFFFF"
                                    : isAmber ? "#120903"
                                    : isMidnight ? "#080414"
                                    : isEmerald ? "#020A06"
                                    : isCrimson ? "#100306"
                                    : isSynthwave ? "#0A0316"
                                    : isNordic ? "#101924"
                                    : "#060B12"
    readonly property color auraPrimary: isDaylight ? Qt.rgba(0.0, 0.35, 0.85, 0.14)
                                       : isAmber ? Qt.rgba(1.0, 0.65, 0.18, 0.28)
                                       : isMidnight ? Qt.rgba(0.75, 0.45, 1.0, 0.28)
                                       : isEmerald ? Qt.rgba(0.20, 0.96, 0.64, 0.24)
                                       : isCrimson ? Qt.rgba(1.0, 0.22, 0.36, 0.28)
                                       : isSynthwave ? Qt.rgba(1.0, 0.18, 0.59, 0.30)
                                       : isNordic ? Qt.rgba(0.43, 0.91, 0.72, 0.20)
                                       : Qt.rgba(0.49, 0.89, 0.97, 0.18)
    readonly property color auraSecondary: isDaylight ? Qt.rgba(0.75, 0.40, 0.05, 0.10)
                                         : isAmber ? Qt.rgba(1.0, 0.38, 0.15, 0.18)
                                         : isMidnight ? Qt.rgba(0.95, 0.40, 0.72, 0.18)
                                         : isEmerald ? Qt.rgba(0.64, 0.90, 0.21, 0.14)
                                         : isCrimson ? Qt.rgba(1.0, 0.72, 0.01, 0.16)
                                         : isSynthwave ? Qt.rgba(0.0, 0.96, 0.83, 0.20)
                                         : isNordic ? Qt.rgba(0.75, 0.88, 1.0, 0.14)
                                         : Qt.rgba(0.95, 0.73, 0.43, 0.10)

    // Core HORIZON palette tokens (8 drastically distinct themes)
    readonly property color obsidian: bgTop
    readonly property color midnight: isDaylight ? "#FFFFFF"
                                    : isAmber ? "#211207"
                                    : isMidnight ? "#130B24"
                                    : isEmerald ? "#061C11"
                                    : isCrimson ? "#22080E"
                                    : isSynthwave ? "#1A0833"
                                    : isNordic ? "#1C2C3E"
                                    : "#121F30"
    readonly property color elevated: isDaylight ? "#E8EFF7"
                                    : isAmber ? "#2E1A0B"
                                    : isMidnight ? "#1E1238"
                                    : isEmerald ? "#0B291A"
                                    : isCrimson ? "#300C15"
                                    : isSynthwave ? "#280E4D"
                                    : isNordic ? "#263B52"
                                    : "#1A2B42"
    readonly property color titanium: isDaylight ? "#334155"
                                    : isAmber ? "#E5B887"
                                    : isMidnight ? "#C4B5FD"
                                    : isEmerald ? "#8CE6BD"
                                    : isCrimson ? "#F2A7B3"
                                    : isSynthwave ? "#E9B3FF"
                                    : isNordic ? "#B8D0E6"
                                    : "#B5C5D2"
    // Primary theme accent
    readonly property color glacier: isDaylight ? "#0052CC"
                                   : isAmber ? "#FFB347"
                                   : isMidnight ? "#C084FC"
                                   : isEmerald ? "#34F5A4"
                                   : isCrimson ? "#FF4D6D"
                                   : isSynthwave ? "#FF2E97"
                                   : isNordic ? "#6EE7B7"
                                   : "#80DEF4"
    readonly property color champagne: isDaylight ? "#B45309"
                                     : isAmber ? "#FF7A3D"
                                     : isMidnight ? "#F472B6"
                                     : isEmerald ? "#A3E635"
                                     : isCrimson ? "#FFB703"
                                     : isSynthwave ? "#00F5D4"
                                     : isNordic ? "#E2F1FF"
                                     : "#DFB981"
    readonly property color violet: isDaylight ? "#6D28D9"
                                  : isAmber ? "#FF9F43"
                                  : isMidnight ? "#E879F9"
                                  : isEmerald ? "#2DD4BF"
                                  : isCrimson ? "#FB7185"
                                  : isSynthwave ? "#A855F7"
                                  : isNordic ? "#93C5FD"
                                  : "#A899ED"
    readonly property color critical: isDaylight ? "#DC2626" : "#F87171"
    readonly property color hairline: isDaylight ? "#CBD5E1"
                                    : isAmber ? "#44FFB347"
                                    : isMidnight ? "#40C084FC"
                                    : isEmerald ? "#3834F5A4"
                                    : isCrimson ? "#40FF4D6D"
                                    : isSynthwave ? "#44FF2E97"
                                    : isNordic ? "#38B8D0E6"
                                    : "#24B5C5D2"
    readonly property color darkInk: isDaylight ? "#FFFFFF" : "#080D14"

    // Established semantic tokens & compatibility aliases
    readonly property color background: obsidian
    readonly property color rail: chromeBg
    readonly property color panel: midnight
    readonly property color surface: elevated
    readonly property color border: isDaylight ? "#94A3B8"
                                  : isAmber ? "#6B3E17"
                                  : isMidnight ? "#432874"
                                  : isEmerald ? "#145335"
                                  : isCrimson ? "#69192A"
                                  : isSynthwave ? "#5B1E8C"
                                  : isNordic ? "#3E5975"
                                  : "#2B4058"
    readonly property color controlBorder: isDaylight ? "#64748B"
                                         : isAmber ? "#8C5220"
                                         : isMidnight ? "#6B42B3"
                                         : isEmerald ? "#1F7A4F"
                                         : isCrimson ? "#91233A"
                                         : isSynthwave ? "#842CC4"
                                         : isNordic ? "#56789C"
                                         : "#4A6480"
    readonly property color text: isDaylight ? "#0A1220"
                                : isAmber ? "#FFF4E4"
                                : isMidnight ? "#F7F2FF"
                                : isEmerald ? "#ECFFF5"
                                : isCrimson ? "#FFF0F3"
                                : isSynthwave ? "#FFF0FA"
                                : isNordic ? "#F2F8FF"
                                : "#F1F6FA"
    readonly property color muted: titanium
    readonly property color accent: champagne
    readonly property color accentEdge: isDaylight ? "#B45309"
                                      : isAmber ? "#FF9F43"
                                      : isMidnight ? "#D946EF"
                                      : isEmerald ? "#34F5A4"
                                      : isCrimson ? "#FF4D6D"
                                      : isSynthwave ? "#FF2E97"
                                      : isNordic ? "#6EE7B7"
                                      : "#B8935B"
    readonly property color accentFill: isDaylight ? "#DBEAFE"
                                      : isAmber ? "#4A2609"
                                      : isMidnight ? "#2F1554"
                                      : isEmerald ? "#0C3823"
                                      : isCrimson ? "#450E1B"
                                      : isSynthwave ? "#3D0D5E"
                                      : isNordic ? "#21384D"
                                      : "#2B2418"
    readonly property color cyan: glacier
    readonly property color success: isDaylight ? "#15803D" : "#86EFAC"
    readonly property color warning: champagne
    readonly property color danger: critical
    readonly property color overlay: isDaylight ? "#EBF1F5FA"
                                   : isAmber ? "#EB140A04"
                                   : isMidnight ? "#EB070412"
                                   : isEmerald ? "#EB020C07"
                                   : isCrimson ? "#EB120407"
                                   : isSynthwave ? "#EB0D041C"
                                   : isNordic ? "#EB131E2B"
                                   : "#EB080D14"
    readonly property color phosphor: text
    readonly property color amberText: text
    readonly property color secondary: isDaylight ? "#475569"
                                     : isAmber ? "#B06D32"
                                     : isMidnight ? "#8B5CF6"
                                     : isEmerald ? "#10B981"
                                     : isCrimson ? "#E11D48"
                                     : isSynthwave ? "#EC4899"
                                     : isNordic ? "#60A5FA"
                                     : "#55768D"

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
