# Milestone 6 — Native Observatory

ASTRA 0.6 / Android version code 8 replaces the simulated Media library with a native
Qt Quick gallery. Existing navigation, colors, terminal identity and Keystore
credentials are preserved. There is no WebView. External provider/credit buttons
explicitly open the provider website; browsing and fullscreen viewing stay native.

## User workflow

Open Media, select All Sources, Earth, Space, or Favorites, then optionally select a
provider. Cards contain real images, titles, captions, provenance, time labels and
credits. Open a card for fullscreen viewing. Pinch or use Zoom in / Zoom out / Fit,
then drag to pan. Close, Escape and Android Back return to the gallery; keyboard
focus returns to the selected card. Buttons use the existing 48-dp touch minimum,
accessible names and contrasting theme colors. Metadata is rendered as plain text.

Favorite saves up to 100 public record snapshots per Core URL, independent of the
conversation database. Favorites survive restarts and APK updates. When a favorite
is absent from the current catalog it is marked cached; acquisition/release dates
remain unchanged. Cached files are not pinned indefinitely: an evicted image may
need network access again. Failure states display text, never substitute artwork.

EPIC daily image sequences and NOAA's published 12-frame sequences support Previous,
Next, Play sequence and Pause. Frames have their own observation timestamps. Playback
waits for a frame to decode before advancing, and downloads only requested frames.
These are sequences of still observations, not video streams.

## Provider dependencies and verified interfaces

All providers below are public and require **no new API keys or account credentials**.
Core makes outbound HTTPS requests; no ASTRA token or terminal proof is sent upstream.

| Adapter | Interface and attribution | Semantics / limits |
| --- | --- | --- |
| NASA DSCOVR EPIC | [Official API documentation](https://epic.gsfc.nasa.gov/about/api), `https://epic.gsfc.nasa.gov/api/natural` | Latest available natural-color day, up to 24 images; provider date is observation UTC. Published `thumbs/*.jpg` and full-resolution `png/*.png` paths follow the documented archive schema. NASA / NOAA attribution. This can be days old and is labeled delayed. |
| NOAA GOES-East and GOES-West | [GOES-19 public GeoColor viewer](https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G19&band=GEOCOLOR&length=12), [GOES-18 viewer](https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G18&band=GEOCOLOR&length=12) | Parse actual timestamped 1808-pixel GeoColor image URLs exposed by these official pages, not a fabricated JSON API. UTC comes from the published year/day-of-year/time filenames. CIRA / NOAA credit. Current near-real-time products, with possible delays/outages. |
| NASA GIBS / MODIS Terra | [GIBS WMS documentation](https://nasa-gibs.github.io/gibs-api-docs/access-basics/), `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi` | GetCapabilities discovers `MODIS_Terra_CorrectedReflectance_TrueColor` and published date intervals. Select the latest completed UTC day inside an advertised interval; GetMap supplies 512×256 preview and 1536×768 display maps. A requested composite day is never reported as a single observation instant. Orbital gaps are expected. NASA EOSDIS GIBS / MODIS Terra credit. |
| Webb released images | [Official ESA/Webb image RSS](https://esawebb.org/images/feed/), linked official release pages | Up to 8 feed entries, excluding explicitly titled artist impressions/illustrations. Feed preview and JPEG enclosure supply real image URLs; release-page credit is required before publishing an item. These are official NASA/ESA/CSA mission releases hosted by ESA. |
| Hubble released images | [Official ESA/Hubble image RSS](https://esahubble.org/images/feed/), linked official release pages | Same separate release adapter as Webb, using the Hubble host. NASA/ESA credits are preserved verbatim as plain text. |
| NASA Image and Video Library | [Official API documentation](https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf), `https://images-api.nasa.gov/search?q=nebula&media_type=image&page_size=12` | Additional archived astronomy imagery, up to 12 relevance-ordered records. Uses actual preview/canonical links, never guesses an image path. Creator/center attribution and a provider detail link accompany the caption. |
| Space Telescope Live | [Official user guide](https://spacetelescopelive.org/user-guide) | Explicitly **pending**. No documented public machine feed was verified. The site describes observation schedules and survey sky maps, not a telescope camera stream. ASTRA does not scrape internal application APIs or fabricate current targets. |

Telescope RSS `pubDate` is a **release** timestamp. The NASA library's `date_created`
is labeled **library asset date**. Neither is relabeled observation time. These
feeds do not consistently supply formal target IDs or acquisition timestamps:
ASTRA displays their actual subject/title, preserves descriptive context, and
explicitly says observation time was not supplied. The viewer uses released JPEG
screen renditions for telescope images, rather than multi-hundred-megabyte raw
scientific data. No gallery is called live video. No live-stream source is currently
implemented.

The NOAA page and ESA credit extraction are isolated adapters and depend on public
HTML structure. A page-format change yields an unavailable source or stale cached
records with an explanation. No guessed observation is generated. Other sources
continue to function independently.

## API, authentication and caching

The following new routes require the existing bearer token **and registered terminal
identity/proof**, using the same identity check as Home Assistant:

- `GET /v1/observatory/sources`: supported providers and pending status.
- `GET /v1/observatory/catalog?source=all`: normalized items plus per-source status,
  original provider fetch times, and errors. A provider ID can replace `all`.
- `GET /v1/observatory/media/{sha256}`: authenticated JPEG/PNG image proxy for a URL
  previously published by an adapter. Unknown keys return 404; arbitrary URLs are
  never accepted as input.

A normalized item contains `id`, `source`, `source_name`, `category`, `kind`, `title`,
`target` (the provider's subject/title), `description`, `observed_at` (nullable),
`released_at` (nullable), `time_label`, `credits`, `provider_url`, opaque `thumbnail`
and `full` media keys, `original_url`, optional timestamped `frames`, `stale`, and
`fetched_at`. Catalog assembly time is separate from each provider's fetch time.

Core uses existing httpx, with a four-request upstream concurrency limit, 4-second
connect timeout, 12-second read timeout, and a 25-second total bound per attempt.
Transport failures and HTTP 429/500/502/503/504 retry once after 350 ms.
The authenticated media route has a 35-second total bound including queueing and retries. A provider
refresh has a 55-second total bound, including semaphore waiting. Failures back off
for 60 seconds. Locks coalesce provider and same-image work.

Provider TTLs: GOES 10 minutes, EPIC 1 hour, GIBS and archival feeds 6 hours. Refresh
respects these TTLs. Upstream failure permits cached metadata for at most 30 days,
with stale flags and original observation dates. Missing/corrupt/expired cache
returns an empty source with an error. Pending sources never fetch data.

Per-terminal limits are 30 catalog/source requests and 240 image requests per minute,
with HTTP 429 / Retry-After: 60. Rate buckets are bounded. Metadata responses are
limited to 8 MiB upstream / 2 MiB on the tablet. Image downloads are limited to
12 MiB and JPEG/PNG. Redirects are individually checked against a fixed HTTPS host
allowlist; Core auth headers are never forwarded.

Core disk cache is `<conversation-database-parent>/observatory-cache`, normally
`/var/lib/astra/observatory-cache`. It uses private atomic files, separate from SQLite.
Images are limited to 128 MiB / 512 files; URL mappings to 2048 entries. Older favorites
whose mappings were evicted may require opening the provider site. No database schema,
migration, backup or systemd-unit changes are required.

CoreClient requests images through its existing authenticated connection and returns
only local public-image file URLs to QML. Android never receives credentials in image
URLs or provider requests. Explicit Retry image discards only that public image cache entry and redownloads it. This also avoids requiring a new Android HTTPS/OpenSSL setup
for remote provider images when the Core connection uses the existing HTTP LAN URL.

The tablet keeps a per-Core metadata snapshot and a 96-MiB / 256-file image cache under
Qt CacheLocation. Eight pending image requests are allowed. Decode is asynchronous;
thumbnail decode is bounded to 480 pixels and fullscreen to 1600 pixels. Inputs exceeding
8192 on either axis or 16 megapixels are rejected. The gallery virtualizes cards; full
sequence frames are not retained in the QML pixmap cache. Only previously fetched images
are available fully offline; there is no promise to predownload the whole catalog.
The cache can be cleared by Android independently of saved authentication/favorites.

## Validation and remaining acceptance checks

On 2026-11-19:

- All 67 Python tests passed under the existing Python 3.14.4 Core-check environment.
  New tests cover all adapter contracts, timestamp semantics, empty/failed providers,
  mandatory credits, rate limits, auth/terminal identity, retries, allowlisting,
  redirect rejection, response-size limits, XML declarations and disk-cache failures.
- The native CoreClient suite passed: offline metadata/image cache after restart,
  favorites persistence and Core-URL isolation, local image decoding validation,
  plus the prior authentication/terminal-identity regression checks.
- Native Qt Quick tests passed for category/provider data, card opening, favorites,
  zoom limits, sequence controls, close action and error-state interaction.
- A separate public-provider smoke check returned 44 actual records. Both a thumbnail
  and fullscreen rendition succeeded for all seven active imagery adapters. The
  report is `build/observatory-live-check/report.json`. GIBS' future default date was
  detected during validation and corrected to an advertised completed UTC day.
- Native gallery and viewer renders using these real public images were visually
  inspected in an isolated test harness. They did not load the real ASTRA configuration.
- Qt 6.12 macOS and Android ARM64 builds are checked locally. APK signing matches build 7; the package/minimum SDK were verified. No APK has been installed
  and no backend has been deployed by this milestone work.

Fire-specific pinch/drag behavior, screen reader navigation, sustained memory/frame
rate, and a complete live client-to-Ubuntu turn remain manual acceptance checks after
an intentional deployment. Existing downloaded images are public imagery; tests never
use or reveal an existing API key. Android Keystore Java code and package identity
remain unchanged.

Reproduce local checks (no `.env` needed):

```sh
cd /Users/sheavanlaningham/Astra
build/ubuntu3144-core-check/bin/python -m pytest -q
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
"$HOME/Qt/6.12.0/macos/bin/qt-cmake" -S tests/terminal -B build/terminal-tests -G Ninja
cmake --build build/terminal-tests -j 4
ctest --test-dir build/terminal-tests --output-on-failure
"$HOME/Qt/6.12.0/macos/bin/qt-cmake" -S tests/qml -B build/observatory-ui-tests -G Ninja
cmake --build build/observatory-ui-tests -j 4
ctest --test-dir build/observatory-ui-tests --output-on-failure
# Optional network check: contacts public providers only, writes build/observatory-live-check.
build/astra-core-venv/bin/python tests/check_observatory_live.py
```

## Manual Ubuntu release deployment — do not run until ready

Deploy the backend before installing the new APK. The new app remains compatible
with the old speech/home APIs, but the observatory reports HTTP 404 until the new
backend routes are deployed. There are no new dependencies or secrets to configure.
Use the **existing** release deployer rather than copying files into the active venv.
A normal deployment deliberately restarts the service briefly; plan an idle window.

On the Mac, set the SSH account to your existing Ubuntu login, then copy runtime
source and unchanged deployment scripts only. No environment file, database, build
artifact, credential store, model or virtual environment is included:

```sh
cd /Users/sheavanlaningham/Astra
ASTRA_UBUNTU_USER=your_existing_ubuntu_username
tar --exclude='__pycache__' --exclude='*.pyc' --exclude='.env*' \
  --exclude='*.sqlite3*' --exclude='*.db*' -czf /tmp/astra-milestone6-source.tar.gz \
  astra_core deployment/ubuntu
scp /tmp/astra-milestone6-source.tar.gz \
  "$ASTRA_UBUNTU_USER@192.168.68.84:astra-milestone6-source.tar.gz"
ssh "$ASTRA_UBUNTU_USER@192.168.68.84"
```

On Ubuntu Desktop 26.04.1 / Python 3.14.4:

```sh
mkdir -p "$HOME/astra-milestone6-source"
tar -xzf "$HOME/astra-milestone6-source.tar.gz" -C "$HOME/astra-milestone6-source"
cd "$HOME/astra-milestone6-source"
ASTRA_PREVIOUS_RELEASE=$(readlink -f /opt/astra/current)
printf 'Previous release: %s\n' "$ASTRA_PREVIOUS_RELEASE"
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/deploy.sh "$PWD"
sudo bash deployment/ubuntu/healthcheck.sh --config
sudo bash deployment/ubuntu/healthcheck.sh
curl --fail http://127.0.0.1:8765/health
curl --fail http://127.0.0.1:8765/ready
curl --fail http://127.0.0.1:8765/version
```

Expect version 0.6, API 1. The existing deployer creates a release venv, validates
requirements, stops writes for a verified DB backup, checks configuration, switches
the release pointer, starts the same systemd unit, and automatically reselects the
previous release if readiness fails. It preserves service identities, permissions,
hardening and `/etc/astra/astra-core.env`. Do not run `install.sh`, edit credentials,
recreate the database, or change the service unit for this update. Python 3.14 keeps
the existing explicit `core` profile; this feature does not change Kokoro support.

For a later manual rollback, use the recorded previous release with the existing
[release rollback instructions](../deployment/ubuntu/README.md#routine-operation-and-release-rollback).
No database restore is needed solely for the observatory because it introduces no
SQL schema changes. The new APK can continue using the old APIs after backend rollback;
its observatory will show an unavailable-route message.

## Rebuild and update Android in place — manual

On the Mac (existing configured Qt 6.12 ARM64 build / NDK 27.2):

```sh
cd /Users/sheavanlaningham/Astra
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export GRADLE_USER_HOME="$PWD/build/milestone1-android/gradle-home"
cmake --build build/milestone1-android --target apk -j 4
mkdir -p build/milestone6-android
cp build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk \
  build/milestone6-android/ASTRA-0.6-build8-arm64-debug.apk
"$HOME/Library/Android/sdk/platform-tools/adb" devices -l
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r \
  /Users/sheavanlaningham/Astra/build/milestone6-android/ASTRA-0.6-build8-arm64-debug.apk
```

The package stays `org.astra.terminal`, min SDK 28; version code becomes 8. Build with
the existing signing key. `install -r` preserves terminal identity, settings, favorites
and Keystore credentials. Do not uninstall or clear app data. If signature verification
fails, stop and use the original signing key. Do not change tablet security settings.

After updating, confirm the original terminal ID and automatically restored Core
connection. If updating directly from build 5, enter the token once because that old
build never saved it. Builds 6/7's encrypted credentials remain readable.

## Manual acceptance checklist

1. Open Media: real thumbnails appear; filter Earth, Space, each provider, All Sources
   and Favorites. Verify source links and the explicit pending Space Telescope Live message.
2. Open EPIC/GOES: verify UTC observation time against the provider. Play, pause and
   step a sequence; the timestamp must follow the displayed frame. No live-video label.
3. Open Webb/Hubble: verify title, full credit, release link and release timestamp;
   observation time must remain unknown unless explicitly provided by a future adapter.
4. Pinch/zoom to 4×, drag both axes, Fit, close with button and Android Back. Try keyboard
   focus and Fire's existing screen reader without changing any security setting.
5. Favorite an observation, force-close, reopen and confirm favorite/terminal identity.
   Install the same signed APK again using `-r`; credentials and favorite must survive.
6. After viewing images, temporarily disconnect the tablet's network and reopen Media.
   Previously fetched images and metadata should remain, marked cached. Unfetched full
   images must show a useful error and Retry image, never pretend to be observation data.
7. Reconnect: Refresh restores provider results. Check an unavailable provider does not
   blank other sources. Return to Voice, Lighting and Settings and verify existing behavior.
8. Scroll repeatedly and play a sequence for several minutes on the Fire. Check memory,
   touch response and absence of crashes; these performance checks were not simulated as
   hardware measurements by the local automated tests.

## Modified files

- `astra_core/observatory.py` — adapters, normalized contract, public-image proxy,
  bounded caches, limits and routes.
- `astra_core/api.py` — install routes, manage the public HTTP client's lifecycle,
  report backend version 0.6.
- `voice/CoreClient.h`, `voice/CoreClient.cpp`, `voice/CoreClientObservatory.cpp` —
  authenticated native requests, scoped disk cache, favorites and status.
- `screens/MediaScreen.qml`, `screens/ObservationImage.qml`,
  `screens/ObservationViewer.qml`, `Main.qml` — gallery and fullscreen native viewing,
  source attribution, accessibility and preview navigation.
- `CMakeLists.txt` — include native/QML files; app 0.6 / Android build 8.
- `tests/test_observatory.py`, `tests/check_observatory_live.py` — automated integration
  contracts and optional live public-provider verification.
- `tests/terminal/CoreClientTest.cpp`, `tests/terminal/CMakeLists.txt` — native cache,
  favorite and isolation checks while retaining authentication regression coverage.
- `tests/qml/CMakeLists.txt`, `tests/qml/main.cpp`, `tests/qml/VoiceController.qml`,
  `tests/qml/tst_observatory.qml` — isolated native UI harness.
- `README.md`, `docs/observatory.md` — user workflow, dependencies and manual deployment.

No production credentials, `.env`, Android security settings, Ubuntu service unit,
deployment scripts, or existing database/migration implementation were changed.
