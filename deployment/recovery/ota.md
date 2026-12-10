# Terminal OTA recovery

Detection: Deployment Center reports failed/interrupted/verification_failed, no fresh
heartbeat, wrong build, or checksum/signature mismatch. Check the selected terminal's
actual screen and installed package before retrying. A served APK is not proof of install.

Permissions: unlocked NEXUS admin; existing Android installer approval or authenticated
Android 11+ wireless debugging. No root, USB, legacy TCP debugging, service-hardening
changes, credential copying, uninstall or data reset. Do not deploy while SENTINEL is
armed or active. The installer path still requires the operator to avoid rearming
between download and Update confirmation; an already-open OS installer cannot be
revoked remotely.

Recovery: close/revoke an abandoned job, refresh diagnostics, restore Wi-Fi and retry
once in place. Android installs atomically and enforces the installed package signer.
If install succeeded but launch failed, reopen ASTRA; paired ADB can relaunch it. Verify
fresh heartbeat plus expected build. Inspect logs after one failed retry; do not loop.

Build 93 APK is retained with `.recovery-pin`. A lower versionCode is not a universally
installable rollback: use same-build repair or produce a higher-numbered recovery APK
from verified known-good source with the existing signing key and compatible data
schema. Never uninstall to force a downgrade. Keep both prior APK and backend release.
A forward recovery build requires separate validation; no unattended recovery is enabled.
