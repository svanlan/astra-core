# RELAY recovery

Use NEXUS → ASTRA Workspace → RELAY to inspect terminal availability, permissions,
quiet hours and metadata-only activity. Both terminals require build 95 or later.
SENTINEL active, a disabled permission, incompatible profile or an offline peer
blocks delivery. Adult-profile content is not sent to a family-profile terminal.

Calls require recipient acceptance and explicit hold-to-talk. Release the button,
check microphone mute and disconnect before one retry. Audio is not recorded or
sent to AI. Connection loss/SENTINEL ends a call; reconnecting never opens a mic.

A failed playback handoff leaves the source paused. Inspect the target before
manually resuming the source; do not restart both players. Live/non-seekable music
is unsupported. Pending handoffs are interrupted on Core restart and must be
requested again, with new recipient acceptance. Do not clear app data or change
volume, identities, signing keys or Android security settings.

Verified rollout: build 96 installed OTA on ATLAS and SOVEREIGN; both reported fresh
post-install heartbeat/build verification. Physical cross-terminal acceptance is
tracked in the roadmap. No unattended recovery procedure is enabled.

Build 96 correction: status refreshes retain the push-to-talk control. Release, panel close, mute, disconnect and SENTINEL stop capture; stale permission/floor callbacks cannot reopen it. Core releases a floor after three seconds without audio. Tested with held-button refresh/release UI regression and bounded floor-expiry backend regression. No unattended corrective operation is enabled.

December 9 acceptance: separate family-profile conversation context (COMET) passed; structured agenda transfer passed in both directions. Automatic adult-to-family transfer was correctly blocked. Matching Core deployment is healthy; temporary sudo authentication was invalidated after deployment.
