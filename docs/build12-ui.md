# ASTRA 0.7.5 / Android build 12

This pass replaces the underlying visual controls, not just screen positions or colors.
The [user-supplied reference](design-reference.png) is retained separately from app resources and is the target for header/rail proportions, typography,
rounded black surfaces, edge illumination, amber selection and icon transport controls.
No slogans or inspirational copy are used.

## Implemented

- Bundled Rajdhani regular/medium/semibold, replacing platform-default typography.
  Original unmodified font binaries and [SIL OFL license](https://github.com/google/fonts/blob/main/ofl/rajdhani/OFL.txt)
  are under assets/fonts and included in the APK. Fonts do not require Internet access.
- New ConsoleHeader with an angled brand divider, real terminal/connection state and clock.
  The visible rail has the eight reference sections; terminal details remain in Settings.
- InstrumentFrame is a new static Canvas bezel: rounded corners, layered dark gradients,
  cool edge highlights and an inset rim. TerminalButton uses a separate amber-lit selected
  face and bevel; IconControl supplies unboxed/round transport actions. Fields, selectors,
  sliders and switches use the new surfaces. No blur or continuously animated lighting.
- Command uses measured proportions: preview/right column about 56.5/43.5; bottom row
  about 38/32/30. Content cannot resize those regions. Smaller screens/larger text stack
  the modules and scroll. Public imagery is cropped for the home preview; gallery views
  retain the full image. A native video surface reserves separate space for controls.
- Audio has an artwork/player stage and horizontal real-source strip. Queue, favorite,
  output selection, source links, repeat and shuffle remain connected to MediaController.
  Unavailable sources retain accessible provider links without pretending to play.
- Live Observatory now has a player and source rail. Image galleries retain their selected
  image/thumbnail layout, timestamps, favorite and fullscreen controls.
- Room controls use actual room/device counts, light icons, power toggles and commit-on-
  release brightness sliders. Device expansion and existing allowlisted commands remain.
- AI replies use message surfaces. A new modal listening overlay is driven by the actual
  recording state and microphone amplitude. Stop and Cancel call existing voice actions.
  No random waveform or fabricated processing steps.
- Settings uses the same side-rail selection style, icons and real terminal readouts.
  Unsupported boot/library/music/camera services are not presented as working features.

Relevant files: Main.qml; theme/Theme.qml; CMakeLists.txt; assets/fonts; new ConsoleHeader,
IconControl, SourceStrip and CaptureOverlay; rebuilt InstrumentFrame, TerminalButton,
NavigationRail, Waveform, TerminalField/Select/Slider, ToggleRow and MediaControls;
DashboardWidget, LightingBrightness, SignalSpectrum and Glyph; the six widgets;
CommandScreen, AudioScreen, LiveObservatoryScreen, VoiceScreen, SettingsScreen,
LightingScreen and ObservationImage; QML test module/fixtures and tst_design.qml.

## Verification

Native renders were inspected against the supplied reference, including Home, Settings,
Audio and Observatory. Test renders use cached public NOAA imagery and isolated service
doubles. They do not claim that an unconfigured provider is connected. The capture fixture
uses an explicitly simulated test amplitude; production reads the real microphone meter.

QML: 19 results passed (13 test cases plus setup/cleanup), including the bundled font,
measured proportions, narrow layouts, capture-overlay Stop, navigation, settings categories,
media actions and existing gallery/viewer regression cases. Python: 78 passed. Native
media/session, appearance persistence and CoreClient identity suites passed. Android and
macOS builds compile. The APK's package, minimum SDK and signing certificate are checked
against prior builds. No production credentials, Core Python, Ubuntu scripts/systemd,
Keystore storage or database logic changed. No tablet installation was performed.

Physical Fire frame rate, rendering, screen reader and embedded-WebView handoffs still
need manual verification. Check portrait/larger text, offline startup, voice interruption,
dock/fullscreen navigation, source failures, device background/foreground and in-place
update using the [existing manual checklist](visual-system.md). Static Canvas surfaces
repaint on geometry/state changes; only real input/player data drives active signal visuals.

## Install — Mac Terminal

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone7.5-android/ASTRA-0.7.5-build12-arm64-debug.apk
```

Version name 0.7.5, code 12, package org.astra.terminal, minimum Android API 28. `-r`
preserves app data; do not uninstall or clear it. No backend update is required for the UI.
Future normal builds retain `tools/build-and-push` and its automatic backend hook. Local
visual verification disabled the hook temporarily, then restored it without deploying.
