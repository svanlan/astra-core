# Build and push — run everything on the Mac

For each new Android build, run this **one command in Mac Terminal**:

```sh
/Users/sheavanlaningham/Astra/tools/build-and-push
```

It builds the APK, uploads the matching backend to `dadmin@192.168.68.85`, runs the
existing Ubuntu release deployer, then checks configuration, health and version.
Enter your Ubuntu password when SSH or sudo asks. Stay in the Mac terminal; the
script handles Ubuntu commands. No password is saved and no SSH/sudo security
settings are changed. Existing SSH keys work if already configured.

Only after it succeeds, install the new APK, also from Mac Terminal:

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk
```

This path always points at the latest configured build. Previous milestone APK
copies are historical artifacts and do not update automatically. Tablet installation
remains manual and preserves app data with `-r`.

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
/Users/sheavanlaningham/Astra/tools/build-and-push --deploy-only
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
