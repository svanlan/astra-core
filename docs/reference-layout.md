# Reference layout revision — Android build 11

**Superseded by [build 12](build12-ui.md)**, which replaces the underlying surfaces,
typography and controls in addition to the geometry below.

The user rejected the first 7.5 pass as a palette change and supplied a compact
operations-console reference. This revision changes the screen structures and removes
promotional copy. Functional labels only; this preference is recorded in AGENTS.md.

## Changes

- Command: no heading/banner. Six modules use explicit geometry in landscape:
  observation preview spans the left two-thirds, AI over Now Playing on the right,
  Cinema / Home Control / System across the bottom. The landscape deck fits the viewport;
  narrow layouts and larger-text mode stack modules and scroll. Existing registry and
  terminal-specific ordering remain; priority presets affect the stacked layout.
- Header/navigation: narrower unboxed navigation entries, compact screen identifier,
  actual Core status, terminal name and local clock. No fabricated wireless strength.
- Home preview: real cached observation with original timestamp/credit or the shared
  active video/sequence surface. Global dock is suppressed on Command to avoid another
  video surface. Home has direct text/voice entry and actual media pause/resume.
- AI: conversation occupies the main viewport, input stays at the bottom, real state
  and model configuration occupy a side panel. Voice capture, local sends, cloud consent,
  cancellation, retry, response playback, new conversation and history deletion retained.
- Observatory: large selected image, thumbnail rail, category tabs, provider selector,
  previous/next, favorite and fullscreen. Thumbnail activation preserves fullscreen
  opening. Live feed navigation remains separate; still satellite imagery is not called
  live video. Selected-provider errors remain visible.
- Audio: section tabs, artwork/Now Playing, real player controls and decoded spectrum
  when available. Queue/favorites and platform outputs retained. Music remains disabled
  until its provider works; no sample track is used as a substitute.
- Home Control: room cards in a responsive grid with existing room actions and brightness;
  Devices expands the actual individual light controls. Existing Home Assistant calls
  and allowlists are unchanged.
- Settings: section navigation with General, Connections, Appearance, Dashboard, AI Core,
  Media, Audio, Accessibility and About. Existing connection/auth form remains intact in
  Connections. Actual voice/output preferences remain in Audio. No invented boot,
  background-audio or library configuration switches.
- Cinema: compact tab/continue/recent-library layout, clearly disconnected. No fabricated
  films, playback progress or posters. Cameras retain an explicit unconfigured state.

Files: Main.qml; theme/Theme.qml; components/NavigationRail.qml, TerminalButton.qml,
InstrumentFrame.qml, DashboardWidget.qml, MediaControls.qml, Glyph.qml and new
SectionTabs.qml; all six widgets; CommandScreen, VoiceScreen, MediaScreen, AudioScreen,
SettingsScreen, LightingScreen and CinemaScreen; CMakeLists.txt (Android code 11);
UI test fixtures/cases; AGENTS.md and these documentation updates. Backend, Keystore,
terminal identity and Ubuntu infrastructure are unchanged.

## Validation

QML suite: 18 results passed (12 cases plus setup/cleanup), including all screen routes,
every Settings section, actual left/right/bottom deck geometry, fitting landscape height,
stacked portrait, offline state, primary contrast pairs, touch/focus, gallery/favorites,
viewer controls, shared playback and disabled Music. Real public cached NOAA imagery is
used only for isolated render tests. No production keys or settings are loaded.
Native media/session, appearance persistence and CoreClient identity regressions pass;
Python suite: 78 passed. Android/macos builds are checked and APK package/signature
compared with the previous local build. No physical tablet install or new Fire playback
verification was performed. Fire rendering, TalkBack, rotation, focus restoration,
CPU/frame rate and media-surface handoffs still require the manual checks in
[visual-system.md](visual-system.md).

Renders: build/visual-evolution-shell.png plus per-route images (voice, media, audio,
cinema, lighting, cameras and settings). They show actual native QML using isolated
service doubles; online features are not simulated as connected.

## Install — one command, on the Mac

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone7.5-android/ASTRA-0.7.5-build11-arm64-debug.apk
```

This preserves the existing app data. Package org.astra.terminal, minimum API 28,
version name 0.7.5, version code 11. No Ubuntu update is needed for this UI revision.
Do not uninstall the existing app to work around a signature mismatch.

Future normal rebuilds use the authorized `tools/build-and-push` workflow; the automatic
backend hook remains enabled. Local visual verification used the documented OFF switch
to avoid restarting Ubuntu for a UI check, then restored ON. For build commands and the
manual Fire checklist see [visual-system.md](visual-system.md); replace the historical
build10 filename with build11 when making a new artifact copy.
