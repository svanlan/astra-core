# Android persistent Core authentication (APK build 7)

The connected Fire HD 10 (KFTRWI / API 28) was running build 5. Its public APK
was checked and contains no CoreTokenStore class. That APK predates
Milestone 5.5's Keystore store, so its bearer token only existed in process memory.
There is no saved build-5 token to migrate: enter it once in Settings after updating.

## Behavior and storage

`CoreClient` restores authentication before its startup registration request to the
saved Core address. Settings displays saved/restored/missing/inaccessible/invalidated
status independently of network connectivity. The password input remains blank when
saved authentication exists; it is cleared after submission and never populated from
storage. Only native code receives the decrypted token.

The existing `CoreTokenStore` is the only credential store. Its Keystore alias
`astra-core-bearer-v1`, SHA-256 server filenames, and nonce/ciphertext format are
unchanged, so credentials written by build 6 remain readable. AES-256-GCM uses a new
Keystore-generated IV on every save and authenticates the exact saved URL as AAD.
Encrypted records use AtomicFile in Context.getNoBackupFilesDir(): app-private internal
storage excluded from Android backup. No token is written to QSettings, preferences,
logs, or QML properties. QSettings continues to hold the Core URL, existing terminal ID,
registration proof, and preferences under the unchanged application identity.

A trailing `/` on an entered base address is removed before saving. Different schemes,
hosts, or ports have separate credentials; aliases such as an IP and hostname are
intentionally separate. With an empty token input, Save and connect retains the current
credential for an unchanged address, or restores only the new address's own credential.
It never forwards the old address's token to a different server. Previously saved
credentials for other addresses remain available when switching back. Requests keep
the existing no-redirect policy.

Closing, backgrounding, Android activity/process recreation, reboot, HTTP 401, and
network failure do not delete the record. Offline launches restore authentication and
retain the existing 30-second connection retry. An inaccessible Keystore/file blocks
unauthenticated registration and reports a retry action; no record is removed. A
missing key, failed authentication tag, or malformed record reports invalidation and
requires re-entry or explicit forgetting. A user-provided replacement can recreate a
permanently invalidated key. There is no biometric/lock-screen authentication
requirement and no StrongBox requirement, preserving API 28 / Fire OS 7 support.

Save verifies an encrypted round trip before reporting success. If saving fails,
connection can use the entered token for that session; Settings says so explicitly.
Any previous encrypted record remains. Tap Save and connect again to retry persistence
without retyping the session token. If restoration fails, the UI never claims success.

Forget Credentials removes only the **saved/current Core address's** encrypted record,
clears the native session token and pending requests, and disconnects. Editing the URL
field without saving does not change the target of Forget Credentials. Terminal ID and
registration proof remain intact. No terminal-reset feature was added; uninstalling or
Android Clear storage is a destructive installation reset and removes identity too.

Android package `org.astra.terminal`, organization/application settings names, minimum
SDK 28, version name 0.5, and signing configuration are unchanged. Only Android version
code increases to 7. An update with the same signing key preserves data and Keystore
access. Do not uninstall, clear storage, or substitute a different signing key.

References: [Android Keystore](https://developer.android.com/privacy-and-security/keystore),
[Android cryptography](https://developer.android.com/privacy-and-security/cryptography),
[no-backup storage](https://developer.android.com/reference/android/content/Context#getNoBackupFilesDir()).

## Rebuild and install on this Mac

Use the existing configured ARM64 build (Qt 6.12 / NDK 27.2 / Java 21):

```sh
cd /Users/sheavanlaningham/Astra
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export GRADLE_USER_HOME="$PWD/build/milestone1-android/gradle-home"
cmake --build build/milestone1-android --target apk -j 4
```

To configure a fresh build using the same installed kit instead:

```sh
export ANDROID_SDK_ROOT="$HOME/Library/Android/sdk"
export ANDROID_NDK_ROOT="$ANDROID_SDK_ROOT/ndk/27.2.12479018"
"$HOME/Qt/6.12.0/android_arm64_v8a/bin/qt-cmake" -S . -B build/android-auth -G Ninja \
  -DANDROID_SDK_ROOT="$ANDROID_SDK_ROOT" -DANDROID_NDK_ROOT="$ANDROID_NDK_ROOT" \
  -DQT_HOST_PATH="$HOME/Qt/6.12.0/macos"
cmake --build build/android-auth --target apk -j 4
```

Install the existing-build result in place (the fresh-build result is under
`build/android-auth/android-build/build/outputs/apk/debug/`):

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r \
  /Users/sheavanlaningham/Astra/build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk
```

`-r` preserves app data. If signature verification fails, stop and rebuild with the
original signing key; do not uninstall to work around the error. Open ASTRA, keep
`http://192.168.68.85:8765`, enter the token privately once, and select Save and connect.
Expect “Authentication saved securely for this Core address.” Subsequent launches
need no entry. No server-side deployment or credential changes are needed.

## Automated verification

The Android harness builds the actual production CoreTokenStore.java into a separate
APK/UID, `org.astra.credentialtests`. Its synthetic token never leaves that test app's
storage; no real ASTRA configuration is read or changed. It tests save/restore,
randomized ciphertext with no plaintext token, URL isolation/AAD, AtomicFile recovery,
I/O failure preservation, tag corruption, missing key, replacement, and explicit forget.
Separate instrumentation processes with force-stop and an `adb install -r` update
verify persistence across process death and an in-place update.

```sh
python3 tests/android/run.py
"$HOME/Qt/6.12.0/macos/bin/qt-cmake" -S tests/terminal -B build/terminal-tests -G Ninja
cmake --build build/terminal-tests
ctest --test-dir build/terminal-tests --output-on-failure
```

The host Qt test uses isolated temporary settings and a local HTTP mock with a
synthetic token. It checks retention after 401 responses/reconnect, trailing slash
handling, forgetting, server changes without forwarding authorization, terminal ID
and preferences persistence, and absence of bearer tokens in QSettings.

The new APK was verified as package org.astra.terminal, version code 7, minimum SDK 28.
Its signing certificate matches the currently installed build 5, enabling an in-place update.

Results on 2026-11-19: all four Android phases passed on the real Fire tablet (API 28);
the CoreClient Qt test passed; existing Python tests: 59 passed. ARM64 APK build and
QML compilation passed. The macOS Qt app also compiled successfully without launching it. These tests do not establish a live authenticated turn through
the production app. The real ASTRA app was not updated or supplied a token by these
tests. Reboot, activity recreation, and offline production startup remain manual checks.

## Manual acceptance plan

Record the visible Terminal ID before updating; never copy the token to shell commands
or diagnostic output. After installing build 7 with `-r`, verify the same Terminal ID,
name/profile, and Core URL. Enter the existing token once through the password field.

| Check | Action | Expected |
| --- | --- | --- |
| First secure save | Save and connect; revisit Settings | Connected; saved-auth message; password field blank |
| Ordinary close/reopen | Close app normally and reopen | Automatic connection; same ID; no token entry |
| Force-stop | Android App info → Force stop, then reopen | Saved authentication restored automatically |
| Background/process death | Background app, use other apps; reopen after OS reclaims it | Same saved auth and ID |
| Activity recreation | Use Android developer “Don't keep activities,” leave/return; restore option afterwards | Same saved auth and ID |
| Reboot | Restart Fire tablet, unlock, open ASTRA | Auto-connect with restored auth |
| Offline startup | Disable Wi-Fi, force-stop/reopen | Saved-auth indicator remains; network error, no secret prompt; reconnect within 30 seconds after Wi-Fi returns |
| Temporary Core outage / 401 | Temporarily use a controlled unavailable/auth-rejecting test Core | Network/auth error never deletes saved auth |
| In-place update | After secure save, reinstall same signed build 7 with `adb install -r` | Saved auth, URL, and terminal ID retained |
| Server change | Save another URL with token blank | No old token sent; only that URL's saved auth used; switching back restores original |
| Explicit Forget | Select Forget Credentials | Disconnected; saved auth removed only for current Core; ID unchanged; reopen requires re-entry |
| Restore failure | In isolated test app, corrupt encrypted file or remove its Keystore key | Specific invalidation feedback; no silent success |

Perform the destructive Forget test last and re-enter privately afterward if needed.
Do not clear the real app's data or invalidate its Keystore key for testing.

## Files changed

- `voice/CoreClient.h`, `voice/CoreClient.cpp`: startup restore, authentication status,
  retryable secure save, URL isolation, explicit forgetting, and synchronous configuration save.
- `android/src/org/astra/terminal/CoreTokenStore.java`: typed restoration outcomes,
  invalidation feedback, explicit removal, verified saves; original alias/layout preserved.
- `screens/CoreSettings.qml`: saved-authentication indicator, clear submitted password input,
  reuse guidance, and Forget Credentials action.
- `CMakeLists.txt`: Android version code 7; package identity unchanged.
- `README.md`, `docs/android-authentication.md`: behavior, installation, testing, and manual plan.
- `tests/terminal/CMakeLists.txt`, `tests/terminal/CoreClientTest.cpp`: host Qt regression test.
- `tests/android/AndroidManifest.xml`, `tests/android/run.py`,
  `tests/android/src/org/astra/credentialtests/CredentialTests.java`: isolated device harness.

Ready-to-install artifact:
`build/milestone5.5-android/ASTRA-0.5-build7-arm64-debug.apk`.
No secrets, environment files, backend implementation, or Ubuntu deployment files were changed.
