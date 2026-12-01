# Milestone 7 — native media playback

ASTRA 0.7, Android version code 9, package `org.astra.terminal`, Qt 6.12,
minimum Android API 28. This extends the [Milestone 6 gallery](observatory.md).
The gallery remains native; only authorized YouTube embeds use an Android WebView
inside ASTRA. Provider buttons explicitly open attribution pages.

## Implemented and gated features

- Media → Live Observatory: official ISS Earth camera and Radio JOVE spectrograph
  embeds; NOAA GOES-East/West timestamped sequences with preload, timeline and speed.
- Audio → Space Radio: real public receiver entries, authentic NASA recordings,
  source/availability labels, credits, queue, favorites, volume and actual outputs.
  Radio JOVE's embedded broadcast includes receiver audio; it is not a raw MP3 feed.
- One VoiceController-owned MediaController persists across navigation. Fullscreen
  and dock views share its state. Audio pauses during voice capture/TTS, focus loss,
  headphone removal and application backgrounding. There is no background-playback
  service. An app restart restores the selection/queue/favorites paused, not autoplay.
- Android MediaSession exposes play/pause/next/stop where supported. Qt audio uses
  Android audio focus; Chromium manages its own focus for the embedded player.
  Bluetooth routes are the outputs actually reported by Qt/Android, not fabricated
  device names. Pairing remains an OS operation.
- The native spectrum is a 64-bin Hann-windowed DFT of decoded PCM, throttled to
  10 Hz. Its axis is decoded audio Hz, not receiver RF frequency or calibrated power.
  Embedded YouTube audio is not extracted; its visualization is the provider video.
- **Music Assistant is not installed. YouTube Music is unproven and disabled.**
  Music is a native, clearly gated section; no fake artist/album/search results exist.
  Repeat/shuffle/seek apply only to supported native playback, never invented provider
  capabilities. Plex and terminal handoff are future adapters, not implemented features.

Voice hooks recognize explicit commands such as “play ISS”, “play Radio JOVE”,
“play MBO radio”, “play AJ4CO”, “play GOES east”, “play GOES west”, “pause media”,
“resume media” and “stop media”. A source must have been discovered first; failure
reports an error rather than claiming playback. Other requests follow normal AI routing.

## Providers and dependencies

No new Python packages, API keys, cookies or Ubuntu services are required for A/B.
Public provider availability can change independently of ASTRA.
`ASTRA_MEDIA_VIDEO_ENABLED=0` disables embedded-video discovery, including warm
catalogues; it defaults to enabled. No production environment file was changed.

| Source | Published interface | Meaning / observed result on 2026-11-19 |
| --- | --- | --- |
| ISS Earth camera | [NASA HDEV page](https://eol.jsc.nasa.gov/ESRS/HDEV/) publishes the official iframe; discovered, not a hardcoded watch URL | LIVE VIDEO. Actual Fire playback verified. Darkness, downlinks and provider holding screens are possible; catalog discovery alone does not prove an active broadcast. |
| Radio JOVE / K4LED | [NASA Radio JOVE](https://radiojove.gsfc.nasa.gov/) publishes the channel live embed | LIVE DATA. Actual Fire playback verified. Provider describes a 16–24 MHz spectrograph with original JOVE receiver audio at 20.1 MHz. Reference thumbnail is labeled as a reference, not a current measurement. |
| NOAA GOES-East / West | Existing [GOES-19](https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G19&band=GEOCOLOR&length=12) and [GOES-18](https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G18&band=GEOCOLOR&length=12) adapters | SATELLITE LOOP, never live video. All 12 real frames from each source downloaded; individual published observation UTCs retained. |
| MBO Radio JOVE | [Published receiver page](https://rag.mbo.org.au/jove/) links `http://raps.mbo.org.au:8000/jove.ogg` | LIVE DATA, currently unreachable from this development network (connection timeout). Published HTTP endpoint may be tried explicitly; never marked verified playable. MBO thumbnail is its real receiver-temperature plot. |
| AJ4CO | [Live page](https://www.aj4co.org/Live.html) publishes `http://aj4co.org:88/broadwave.m3u` | LIVE DATA, receiver unreachable during checks. Only a validated public audio endpoint from the published playlist can be played. |
| NASA Radio JOVE archive | [Official multimedia library](https://radiojove.gsfc.nasa.gov/library/multimedia/) | RECORDED RADIO. Jupiter examples courtesy University of Florida; solar Type III burst recorded at Windward Community College on 21 September 2000. Both real MP3s downloaded; solar recording decoded by Qt on Fire. No invented acquisition instant. |
| Natural VLF / other observatory cameras | Isolated pending entry; no verified accessible permitted stream established | Disabled. No replacement noise, footage or invented API. |

Current embeds use the [official IFrame API](https://developers.google.com/youtube/iframe_api_reference)
and [YouTube embed requirements](https://developers.google.com/youtube/terms/required-minimum-functionality).
The WebView supplies its honest Android package origin via loadDataWithBaseURL,
retains provider controls, and uses native ASTRA fullscreen controls. No stream
extraction, watch-URL-to-QMediaPlayer conversion, spoofed NASA origin, or login bypass.
This does not imply every Android WebView version will be supported by YouTube.

### Music Assistant decision and remaining proof

The [official API](https://www.music-assistant.io/api/) supports `/info`, `/api`, and
server `/api-docs`. The [YouTube Music provider documentation](https://www.music-assistant.io/music-providers/youtube-music/)
explicitly describes unofficial cookie authentication and additional provider setup.
A working catalogue or another speaker playing is not proof of Fire playback.

The preferred next vertical slice is a native Qt receiver implementing
[Sendspin](https://www.music-assistant.io/player-support/sendspin/), registered against
an intentionally installed/configured MA server, then decoding one actual YouTube
Music item on Fire. The native receiver is **not implemented** in this milestone.
Port 8927 `/sendspin` is the native-client endpoint; the web player's endpoint is not
an undocumented audio URL to hand to QMediaPlayer.

The fallback controlled WebView login is not approved as an architecture: Google's
[OAuth policy](https://developers.google.com/identity/protocols/oauth2/policies)
restricts embedded user-agent authorization. Login, DRM and YouTube Music playback
on Fire have **not** been tested. The verified public video embeds do not prove those.
No user cookies or passwords were requested or imported. A private user configuration
step and a running MA server are required before further playback proof.

Optional **read-only** MA capability check, after the user installs/configures MA:

```sh
cd /Users/sheavanlaningham/Astra
build/astra-core-venv/bin/python tools/music_assistant_preflight.py --server http://MA_HOST:8095
```

An optional `--token-file /private/path/ma-token` must contain an MA API token and
have mode 0600. Do not pass YouTube cookies. Output redacts raw responses and never
claims playback proof; it keeps the UI gated. Nothing installs or starts a service.

## API, security and persistence

`GET /v1/media/catalog` and `GET /v1/media/audio/{source_id}` require the existing
Core bearer authentication and registered terminal proof. Images continue through
`/v1/observatory/media/{opaque_key}`. No arbitrary proxy URL is accepted. Public
metadata is normalized by Core; the tablet receives only public provider URLs.
No ASTRA token, terminal credential or cookie is forwarded to a provider or WebView.

The catalogue is cached separately in the existing observatory cache for 10 minutes,
with 60-second failure backoff and stale/cache labels. Existing bounded HTTP retries,
HTTPS allowlists and image limits are reused. Raw HTTP is permitted only for the
explicit MBO/AJ4CO public host/port allowlist. Receiver header probes have a 10-second
bound. Catalog requests have a 58-second total bound; recording downloads 40 seconds,
16 MiB maximum. Catalog/audio use the existing 30-per-minute per-terminal limiter.
At most two fixed NASA archive recordings are cached server-side. No database schema,
migration, systemd, release deployment or backup logic changes were made.

Tablet caches contain public metadata/images/recordings only. Queue, favorites and
playback snapshot are scoped by Core URL. New live-video sessions require a fresh
Core catalogue response; cached metadata is not represented as proof of a current
broadcast. Downloaded recordings and images can be used offline; missing media
produces a useful error. Android may evict cache files. Live receivers reconnect with
three bounded retries (1/2/4 seconds); loading/stall watchdogs and explicit retry
avoid indefinite false “playing” states. YouTube errors remain visible.

Android package identity, Keystore implementation and saved terminal identity are
unchanged. No production .env, credentials, tablet security settings or Ubuntu host
were modified. Physical probes used two separate app IDs, not production ASTRA.

## Validation and evidence

- Python 3.14.4: **74 passed**. Includes provider parsing, classification, unavailable
  sources, allowlists, cache, feature-flag behavior, auth and MA preflight redaction.
- Qt media suite: PCM frequency-bin check, queue/favorite persistence and URL isolation,
  sequence preload/playback across navigation, and actual NASA MP3 decoding through a
  mock Core HTTP contract. All four test cases passed; the real decode did not skip.
- Existing CoreClient regression suite passed, including saved identity/auth behavior.
- QML suite passed: three existing Observatory cases plus two new media interaction cases.
- Android APK and macOS application compile with Qt 6.12. Final APK signature/package
  are checked before release packaging.
- `build/milestone7-provider-check/report.json`: actual metadata, thumbnails, both
  recordings and 12/12 frames for each NOAA sequence. This report is explicitly not
  video playback proof.
- Isolated Fire HD10 probes: ISS and Radio JOVE official embeds reached player state 1,
  with advancing clocks and no player error, using Amazon WebView
  `138.amazon-webview-v138-7204-rz000.7204.244.251`. JSON/screenshots:
  `build/media-android-probe/{nasa-iss,radio-jove}-result.json` and corresponding `*-fire.png`.
- Separate Qt 6.12 Fire probe used the actual MediaController/CoreClient and public NASA
  recording through a temporary loopback fixture: Playing, 44100 Hz, 64 bins, nonzero
  decoded signal at position 1332 ms. Evidence: `build/media-native-android/native-fire-result.json`.
  The production app and production Core were never used for these probes. Later session
  freshness/recovery/UI edits were regression-tested and compiled, not re-proved as a
  complete production-app session on the tablet.

Re-run local checks (from repository root):

```sh
build/ubuntu3144-core-check/bin/python -m pytest -q
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
cmake --build build/media-tests -j4
ctest --test-dir build/media-tests --output-on-failure
cmake --build build/terminal-tests -j4
ctest --test-dir build/terminal-tests --output-on-failure
cmake --build build/observatory-ui-tests -j4
ctest --test-dir build/observatory-ui-tests --output-on-failure
build/astra-core-venv/bin/python tests/check_media_live.py
```

The public-network check needs Internet access and writes only public test artifacts.
The Qt real-audio test skips if its public MP3 has not been downloaded first. Tests
use isolated settings/fixture servers; they do not connect to the production Core.

### Manual acceptance after the user deploys

1. Update in place, open Settings and confirm the previous Core URL, authentication
   and terminal identity survive. Existing M6 galleries, zoom/pan and favorites work.
2. Play ISS, confirm moving video and provider status; fullscreen/dock/back/navigation
   retain the same session. Repeat for Radio JOVE and verify its receiver audio.
3. Play both NOAA loops: wait for preparation, change speed, seek, pause and navigate
   away/back. Confirm individual UTC labels and no downloaded frame substituted for video.
4. Play a NASA recording: verify audible content and spectrum, seek/repeat/queue/favorite,
   restart app and confirm restored paused state. Live streams must not be resumed as
   cached footage. Start offline and confirm honest cache/error states.
5. Disconnect Wi-Fi during playback, reconnect and test bounded retry. Test a stale
   embed, provider error, unavailable MBO/AJ4CO, image failure and explicit Retry.
6. Pair a Bluetooth device through normal OS UI, verify actual route, change output,
   remove headphones, invoke another audio app and test focus loss. Test voice capture
   and TTS interrupt/resume. These end-to-end interactions are **not yet physically verified**.
7. Background/foreground, rotate/recreate activity, force-close/reopen and reboot.
   Confirm no overlapping sources and credentials/identity unchanged. Exercise screen
   reader names, keyboard/Back focus and touch controls on the actual tablet.
8. MA/YTM remains gated until user setup plus actual native Fire decoded-audio proof;
   then test search, queue, seek, focus, DRM/login where relevant before enabling UI.

## Changed implementation files

- Backend: new `astra_core/media.py`; route wiring/version in `astra_core/api.py`;
  public provider host additions in `astra_core/observatory.py`.
- Native: new `media/MediaController.{h,cpp}`, `media/EmbeddedVideo.{h,cpp}` and
  `android/src/org/astra/terminal/NativeMediaBridge.java`.
- Client/voice: `voice/CoreClient.h`, `voice/CoreClientObservatory.cpp`,
  `voice/VoiceController.{h,cpp}`.
- UI/build: `Main.qml`, `CMakeLists.txt`, `screens/{AudioScreen,MediaScreen}.qml`,
  new `screens/{LiveObservatoryScreen,UnifiedPlayer}.qml`, and new
  `components/{MediaControls,MediaDock,MediaSources,MediaSurface,SignalSpectrum}.qml`.
- Validation/docs: `tests/test_media.py`, `tests/check_media_live.py`, `tests/media_native/`,
  `tests/media_android/`, `tests/qml/{CMakeLists.txt,VoiceController.qml,tst_media.qml}`,
  `tools/music_assistant_preflight.py`, this document and README.

## Build and manual deployment — no automatic cutover

**Updated workflow:** new APK builds now deploy the matching backend automatically
at the user's request. Use [Build and push](build-and-push.md) for the single Mac
command. The transfer commands below remain available for historical milestone
artifacts; ordinary development no longer needs these separate manual steps.

The prepared artifacts are:

- `build/milestone7-ubuntu/astra-milestone7-source.tar.gz`
- `build/milestone7-android/ASTRA-0.7-build9-arm64-debug.apk`

The source archive contains runtime source plus the existing Ubuntu deployment
scripts, no environment files, secrets, models or database. No new systemd installation
is needed. Ubuntu 26.04/Python 3.14 uses the existing explicit **core** profile;
this milestone does not resolve Kokoro/Misaki's Python-version limitations or change
speech-engine configuration. See [compatibility](../deployment/ubuntu/COMPATIBILITY.md).

From the Mac, copy the source archive, then log in:

```sh
scp /Users/sheavanlaningham/Astra/build/milestone7-ubuntu/astra-milestone7-source.tar.gz dadmin@192.168.68.84:astra-milestone7-source.tar.gz
ssh dadmin@192.168.68.84
```

On Ubuntu, run these commands as dadmin (sudo prompts stay local):

```sh
mkdir -p "$HOME/astra-milestone7-source"
tar -xzf "$HOME/astra-milestone7-source.tar.gz" -C "$HOME/astra-milestone7-source"
cd "$HOME/astra-milestone7-source"
readlink -f /opt/astra/current
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/deploy.sh "$PWD"
sudo bash deployment/ubuntu/healthcheck.sh --config
sudo bash deployment/ubuntu/healthcheck.sh
curl --fail http://127.0.0.1:8765/health
curl --fail http://127.0.0.1:8765/ready
curl --fail http://127.0.0.1:8765/version
```

Record the old release path before deployment. The existing deployer prepares a
separate release/venv, validates dependencies, stops the service for its database
backup/config check, then activates and checks readiness. Its existing failure path
restores the previous release pointer. Do not run install.sh, reset state, modify .env,
or install Music Assistant for this update. Expect Core version 0.7/API version 1.
The generic health check does not prove external providers; test them in the app next.

Only after backend health passes, update the **existing** Android app from the Mac:

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" devices -l
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone7-android/ASTRA-0.7-build9-arm64-debug.apk
```

`-r` keeps application data and the package ID is unchanged. Never uninstall
`org.astra.terminal` or clear its data. If adb reports a signing mismatch, stop and
use the original signing key; do not work around it by uninstalling. Android signature
comparison was against the prior locally built APK, not a production-app extraction.
If adb is disconnected, check its own `devices -l` output, USB cable/connection and
normal existing authorization rather than relying on Qt Creator's device indicator.

Rebuild using the existing configured kits:

```sh
cd /Users/sheavanlaningham/Astra
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export GRADLE_USER_HOME="$PWD/build/milestone1-android/gradle-home"
cmake --build build/milestone1-android --target apk -j4
mkdir -p build/milestone7-android
cp build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk build/milestone7-android/ASTRA-0.7-build9-arm64-debug.apk
```

The folder's milestone1 name is the existing configured build directory, not the app
version. This is a debug APK signed with the existing development key; release signing
has not been introduced. APK builds now invoke the automatic backend deployment hook;
copying artifacts alone does not deploy them, and tablet installation remains manual.

### Milestone 9.1 connection checks

The authenticated Core endpoint `GET /v1/media/plex` reports connection status,
movie and TV libraries, and up to three sample titles per library. Set `ASTRA_PLEX_URL` and `ASTRA_PLEX_TOKEN` directly in Ubuntu's
existing root-only ASTRA Core service environment file, then restart Core
after the updated code is installed. Keep the token out of chat, shell history,
and Android settings. Missing or rejected credentials return a configuration
status. Core does not retry anonymously.
For this NAS, use its Plex origin on port 32400 or a verified Plex HTTPS origin
when available. HTTP exposes the token to observers on the LAN. Use a token
with access limited to the desired libraries. Core sends it in a request header.
Artwork URLs contain no token and may require authenticated retrieval. A future
Core artwork proxy can support tablet rendering without exposing Plex credentials.

YouTube Music remains disabled. The existing Audio catalog reports Music
Assistant as not configured. The prerequisite is a reachable Music Assistant
instance with its YouTube Music provider authenticated and a supported API
available to Core. The existing preflight can then verify provider availability.
