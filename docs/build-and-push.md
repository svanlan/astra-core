# Build and push — run everything on the Mac

For each new Android build, run this **one command in Mac Terminal**:

```sh
~/Astra/tools/build-and-push
```

It builds the APK, uploads the matching backend to `dadmin@192.168.68.85`, runs the
existing Ubuntu release deployer, then checks configuration, health and version.
Enter your Ubuntu password when SSH or sudo asks. Stay in the Mac terminal; the
script handles Ubuntu commands. No password is saved and no SSH/sudo security
settings are changed. Existing SSH keys work if already configured.

Only after it succeeds, install the new APK, also from Mac Terminal:

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r ~/Astra/build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk
```

This path always points at the latest configured build. Previous milestone APK
copies are historical artifacts and do not update automatically. Tablet installation
remains manual and preserves app data with `-r`.

The build/deploy entry point rejects a worktree that does not include current local
`main`; reconcile completed work before deployment to prevent stale branches from
overwriting canonical Core fixes.

## What automatic means

The Android CMake APK target now has a backend deployment hook, enabled by default.
Both the command above and Qt Creator's APK packaging target invoke it **after**
packaging succeeds. Compiling a C++ library alone, building macOS or running unit
tests does not deploy anything. Running the APK target again deploys Core again,
even if the APK did not change. Qt 6.12 deferred finalization is respected; the hook
is attached only after Qt creates the packaging target.

Qt Creator may not provide an interactive terminal for SSH/sudo prompts. Without
existing noninteractive authentication/privileges, deployment fails visibly; use the
single Mac Terminal command above. The script does not bypass prompts or configure
passwordless sudo. Failure makes the overall build/push fail, although an APK might
already exist. Do not install that APK until backend deployment succeeds.

To retry only the backend push after a network/password issue:

```sh
~/Astra/tools/build-and-push --deploy-only
```

The existing Ubuntu deployer remains responsible for dependency preflight, separate
release virtual environments, dedicated identities, database backups, readiness and
rollback on activation failure. The explicit `core` profile matches the current
Ubuntu 26.04/Python 3.14 host. This workflow does not install Music Assistant or change
speech configuration. Files sent are allowlisted `.py`/`.txt` Core runtime files and
existing Ubuntu `.sh` administration scripts. Symlinks, hidden files, caches, local
.env files, databases and credentials are excluded. No systemd reinstall is performed.
Uploads get unique names in dadmin's home and are removed after success; failed uploads
may remain there for diagnosis. Local temporary archives are removed on exit.

For intentionally local-only APK testing, configure with
`-DASTRA_AUTO_DEPLOY_CORE=OFF`. The build-and-push entry point re-enables deployment.
The destination is the CMake cache setting `ASTRA_DEPLOY_HOST` (default
`dadmin@192.168.68.85`); the wrapper accepts `--host` for an intentional alternative.

## Validation

Four isolated tests check secret/cache/symlink exclusion, upload failure preventing
remote activation, upload/deploy/health ordering, noninteractive sudo behavior and
shell argument validation. Tests make no network requests. Both real Qt Android and
macOS CMake generation were checked. The generated Android Ninja graph puts the
backend hook after the APK output dependency. The live upload/deployment was not run
during implementation; authentication and an actual Ubuntu release remain to be
verified when the user invokes the workflow.

## OTA deployment (December 9, 2026)

Use NEXUS → ASTRA Workspace → Deployment Center for this rollout. Core retains
approved releases under `/opt/astra/releases/apk`; downloads require an unlocked
NEXUS administrator to issue a terminal/build-scoped, one-hour authorization.
HTTP Range supports resuming downloads. Do not distribute the Core API credential.
The release host verifies APK signatures with `apksigner` and package/version/ABI
with `aapt`; publishing requires the pinned signing certificate and SHA-256.
The one-time `deployment/ubuntu/prepare-ota.sh` bootstraps trust from independently
verified retained builds 93/94. Normal publishing never replaces the trust pin.

Request fresh terminal health, then stage one terminal at a time. Armed/active
SENTINEL blocks deployment; choose a maintenance window rather than disabling it
through the deployer. Paired Android 11+ wireless ADB supports in-place installation
and automatic relaunch. Pair directly with Core in Deployment Center; pairing and
connection ports differ. After Wi-Fi/reboot port changes, reconnect using the current
connection address. Never enable legacy TCP debugging or copy existing ADB keys.

Fire OS/Android 9 uses the normal Android installer: open the authorized Core link,
choose Update, then Open. It requires on-screen approval and cannot promise unattended
relaunch. A download is not a verified installation: refresh terminal health/status
until a fresh heartbeat and expected build appear. An unavailable terminal, failed
install or interrupted Core operation requires inspection and an explicit retry;
there is no unbounded installation retry or data-clearing fallback.

Build 93 is recovery-pinned. Android may reject a lower versionCode: never uninstall,
clear data, change signing identity or bypass downgrade restrictions. Repair the same
build in place, or publish known-good code with a higher build number using the same
keystore. See `deployment/recovery/ota.md`.
