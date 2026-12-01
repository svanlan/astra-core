# ASTRA 7.5 — visual evolution

**Build 11 supersedes the first pass below.** See [the reference layout revision](reference-layout.md)
for the current screen structures, removed slogans, validation and installation command.
The remaining text records the original build 10 design and common test/build conventions.

Terminal version **0.7.5**, Android build **10**, package **org.astra.terminal**.
Core stays at 0.7. This milestone changes native presentation and appearance
preferences; no Ubuntu update or backend configuration change is required.

## Implementation plan and result

Reuse the native screen loader, CoreClient, VoiceController, MediaController,
lighting actions, authenticated image cache and existing secure credential store.
Build shared tokens and controls first, replace the demo home with modular widgets,
centralize navigation, then refresh the screens and validate offline/responsive states.
This plan is implemented in the repository, not a separate mockup.

The command deck has a distinctive operations banner and six registered modules:
Observatory, AI, Audio, Habitat, Cinema and terminal systems. Each receives the same
real service/controller objects. Observatory uses actual cached imagery and original
metadata, not decorative planet art. The global dock supplies the active embedded
video preview without creating another player. AI offers local text entry, real voice
state and the most recent interaction. Habitat uses actual permitted rooms and existing
light actions. Unsupported scenes, cameras, Plex and YouTube Music remain explicitly
pending. No CPU load, network quality, viewing progress or receiver signal is invented.

Navigation covers Command, AI, Observatory, Audio, Cinema, Home control, Cameras,
Terminals and Settings. Shared route history drives Back. It retains labels on wide
screens and uses a narrow icon rail with accessible names on smaller screens.
Command widgets use three columns at 1100 content pixels, two at 720 and one below.
These are logical pixels, not a specific tablet's physical resolution. Screens scroll
rather than shrinking touch controls. Media action groups wrap on narrow layouts.

Cinema is an honest native empty-library surface with search, Movies/Television/
Collections and genre/year/runtime/quality/watched/cast filters visibly disabled until
an actual provider exists. Cameras and terminal handoff no longer show demo feeds,
fictional terminals or simulated transfer progress. Existing AI, Observatory, Audio,
lighting and configuration controls retain their behavior under the new shared theme.

## Design tokens and conventions

`theme/Theme.qml` is the sole palette/metric authority. Existing phosphor/amberText
aliases resolve to neutral foreground for compatibility; green terminal styling is
not the default anymore.

| Purpose | Token / value |
| --- | --- |
| Background / navigation | background #090E14 / rail #0D141D |
| Panels / raised surfaces | panel #131D28 / surface #1B2A38 |
| Text / secondary text | text #E5ECF2 / muted #A4B5C6 |
| Primary / secondary accents | accent #FFB15C / cyan #75D8E5 |
| Success / warning / error | success #89D6B4 / warning #FFCB7D / danger #FF9E9E |
| Decorative / control borders | border #35495B / controlBorder #70869A |
| Body / captions | 15 / 13 logical pixels, scaled by Larger text |
| Touch target | 50 logical pixels, 56 with Larger text |
| Panel padding / section gap | 20 / 16 logical pixels |
| Feedback / transitions | 120 / 190 ms; zero under reduced motion |

Use sans-serif for reading and navigation; monospaced `technical` text for identifiers,
clock readouts and measured values. Provider text defaults to plain text. Reuse
Panel/InstrumentFrame, TerminalButton, TerminalField, TerminalSelect, TerminalDialog,
TerminalSlider, ToggleRow and StatusTag. Labels carry state in words as well as color.
Controls expose names and normal keyboard focus; focus outlines use cyan. Captions
carry metadata, never unreadable tiny decorative text. Frame geometry can be disabled.
Dialogs use the same palette and a dark modal scrim. No blur/shadow stacks or continuously
animated scanning effects are used. Canvas frames repaint only when geometry/state
changes; real audio visualization keeps its existing bounded decoded-PCM updates.

`ui/AppearanceSettings` persists reduced motion, larger text/controls, decorative
geometry and terminal-specific widget ordering in separate appearance keys. It never
reads/writes authentication keys. On Android it reads the system animator/transition
scales at startup and foreground activation; a zero scale suppresses ASTRA transitions.
No Android setting is modified. The ASTRA reduced-motion option works on other platforms
as well. Essential capture, network and player behavior is independent of decorations.

Qt's [Accessible announcements](https://doc.qt.io/qt-6/qml-qtquick-accessible.html)
announce Core connection and voice-state changes politely. Timeline/PCM updates are
not announced continuously. Actual Fire screen-reader behavior remains a manual check.

## Extending the command deck

Create a QML widget extending DashboardWidget, using its injected `core`, `media` and
`assistant`, plus its `navigate(section)` signal. Register it with
`DashboardRegistry.registerWidget(key, resolvedUrl, wide)`; duplicate IDs are rejected.
Registration updates the model without changing CommandScreen. Add the file to the
QML CMake resource list. Terminal-specific order comes from
`AppearanceSettings.setTerminalLayout(terminalId, keys)`; unspecified modules retain
their registration order. Settings offers Observatory, AI and Habitat priority presets.
A full drag-and-drop layout editor is not implemented.

Home reuses the existing 5-second visible-home lighting watcher. Metadata fetches happen
on entry/reconnection and use existing Core caches; no new fast provider polling timer
was added. The clock updates once a minute. Going to another screen does not destroy
the shared media controller. Existing provider, Bluetooth and background-playback
limitations from [Milestone 7](media.md) still apply.

## Changed files

- `theme/Theme.qml`, new `theme/DashboardRegistry.qml`; `theme/MockState.qml` now defaults
  scanlines off and takes motion from the real appearance preference.
- `Main.qml`, new `components/NavigationState.qml`, updated NavigationRail and ScreenPage.
- New `ui/AppearanceSettings.{h,cpp}`, `components/{InstrumentFrame,TerminalField,
  TerminalDialog,DashboardWidget}.qml` and six `widgets/*.qml` modules.
- Rebuilt CommandScreen, CamerasScreen and DevicesScreen; new CinemaScreen; refreshed
  SettingsScreen. Existing AI/Core settings and Voice screen use shared inputs/dialogs.
- Shared TerminalText/Button/Select/Slider, ToggleRow and media-card typography/layout.
  All active screens inherit the new palette without replacing backend behavior.
- CMake version/resource/type registration; UI test harness, new `tst_design.qml` and
  `tests/media_native/AppearanceTest.cpp` plus test CMake setup.

No Core Python source, requirements, deployment scripts, systemd unit, database migration,
Keystore Java code, app identity or signing configuration changed in this milestone.

## Validation and limits

Automated checks include the actual application shell routing through all nine screens,
Back history, invalid routes, narrow and wide command layouts, offline/empty services,
provider-gated controls, touch target/focus semantics, priority isolation and reduced
motion. A C++ test recreates the appearance object after saving preferences and confirms
persistence plus isolation between two terminal IDs. Existing Observatory and shared-media
UI cases, native decoder/session tests and CoreClient credential/identity tests remain
in the regression set. Results: **78 Python tests passed; 18 QML results passed**
(12 test cases plus setup/cleanup), with no skips or failures. Native media, appearance
persistence and CoreClient suites passed. Android and macOS builds succeeded. The APK
reports package org.astra.terminal, version 0.7.5/code 10, minimum API 28 and the same
signing certificate as build 9. Primary foreground/muted/accent contrast pairs and
control boundaries passed automated checks; this is not a whole-app accessibility audit.
Final command outputs are recorded in
the build test logs; isolated renders are under `build/visual-evolution-*.png`.

Renders use explicit test service doubles and, where available, the real public NOAA
image cached by the earlier provider check. They are not production connection or Fire
playback evidence. No new APK was installed on the tablet. GPU frame rate, idle CPU,
Fire screen reader, Android system-motion changes and end-to-end media/lighting need
manual acceptance below; compilation and desktop renders do not prove them.

Re-run from the repository root:

```sh
build/ubuntu3144-core-check/bin/python -m pytest -q
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
cmake --build build/observatory-ui-tests -j4
ctest --test-dir build/observatory-ui-tests --output-on-failure
cmake --build build/media-tests -j4
ctest --test-dir build/media-tests --output-on-failure
ctest --test-dir build/terminal-tests --output-on-failure
```

### Manual acceptance on Fire

1. Install in place; verify saved Core URL, authentication and terminal ID persist.
2. In landscape/portrait, open every route, scroll all panels, use Back and rotate.
   Repeat with Larger text; controls must stay reachable without horizontal clipping.
3. With the screen reader enabled normally by the user, inspect route/control names,
   focus outlines, text order, dialogs and connection/voice announcements. Check 48dp
   targets and contrast on the actual display; no full WCAG certification is claimed.
4. Disconnect Core/Wi-Fi: verify offline labels, cached dates and disabled light actions;
   reconnect and confirm the home imagery/lighting update. No pending provider appears live.
5. Play ISS/JOVE/audio and satellite sequences; move between all screens, dock and
   fullscreen. Confirm only one primary player and correct focus restoration. Test voice
   capture/TTS interruption. Recheck real light actions in Home control and the home widget.
6. Toggle Reduced motion, Larger text and geometry; force-close/reopen and verify they
   persist. Test normal Android animation-disabled behavior without changing tablet security.
7. Background/foreground and reboot. Ensure credentials, queue and favorite state persist.
8. Observe scroll/video smoothness and idle CPU on the older Fire GPU; check at least
   several minutes of idle and active media. No decorative animations should run forever.

## Update the tablet — Mac Terminal only

The prepared, unchanged-package development APK is:
`build/milestone7.5-android/ASTRA-0.7.5-build10-arm64-debug.apk`.

Run **one command on your Mac** to install it in place:

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone7.5-android/ASTRA-0.7.5-build10-arm64-debug.apk
```

Do not uninstall ASTRA or clear app data. The signing certificate is checked against
the prior local APK. No server commands are needed for these visual changes.

Normal future builds retain the authorized automatic backend workflow:

```sh
/Users/sheavanlaningham/Astra/tools/build-and-push
```

Local verification builds use `ASTRA_AUTO_DEPLOY_CORE=OFF` to avoid restarting Ubuntu
merely for a visual check, then restore the existing build cache setting to ON.
For a local-only rebuild:

```sh
cd /Users/sheavanlaningham/Astra
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export GRADLE_USER_HOME="$PWD/build/milestone1-android/gradle-home"
cmake -S . -B build/milestone1-android -DASTRA_AUTO_DEPLOY_CORE=OFF
cmake --build build/milestone1-android --target apk -j4
mkdir -p build/milestone7.5-android
cp build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk build/milestone7.5-android/ASTRA-0.7.5-build10-arm64-debug.apk
cmake -S . -B build/milestone1-android -DASTRA_AUTO_DEPLOY_CORE=ON
```
