# Terminal settings registry — SENTINEL volume contract

Authoritative SENTINEL entries, December 7, 2026. Existing general settings remain defined by `Main.qml` collectTerminalState/applyTerminalSettings and `CoreClientRemote.cpp`.

| Setting/control | Scope and behavior |
| --- | --- |
| Current media volume / system mute | User-owned Android state. SENTINEL never writes, snapshots or restores it. |
| General remote `volume` / `set_volume`, `set_mute` | Explicit existing administrator commands; remain available independently of monitoring. |
| Selected camera / armed state | Existing CoreClient per-Core-address persisted preferences; unchanged. |
| `autoOpenOnSound`, `wakeClockOnSound` | Existing Security settings; unchanged. |
| Camera-stream mute | Automatic monitoring enables stream audio; this does not unmute Android or change media volume. |
| Monitoring-specific volume / escalation / restoration | Retired; no supported setting, default, override or mode. No saved monitoring-volume preference exists to migrate. |

SENTINEL automatically activates live camera video and audio while preserving the terminal's current user-selected media volume. SENTINEL must never automatically override the user's volume preference.

ECHO history clarification (December 9, 2026): existing `memory_enabled` governs
conversation-history persistence for family and adult profiles alike. Adult mode
is not a history-disable setting. Disabled history still permits bounded RAM-only
follow-up context. No new setting is introduced.

RELAY (build 95): NEXUS → ASTRA Workspace → RELAY manages per-terminal enablement,
conversation/display/playback/intercom/announcement permissions, shared timers, room
and quiet-hour start/end (household timezone). Quiet hours default to 22:00–07:00.
Receiving content/conversations/playback requires acceptance. Intercom is two-way
push-to-talk, with explicit acceptance and microphone mute. All audio uses the existing
user-selected system volume; no RELAY volume mode or volume override exists.

OTA downloads: permanent Core `/update` page uses an eight-digit code issued through
unlocked NEXUS, valid for at most 15 minutes with bounded guessing attempts. APK download
can continue while ASTRA is backgrounded; installation staging and wireless installation
retain fresh-state/SENTINEL gates. The normal Android installer still needs Update/Open.

RELAY build 96: no new volume or audio mode setting. Intercom retains explicit push-to-talk, microphone mute and disconnect; peer refresh cannot replace the held control. Profiles, permissions and quiet hours remain authoritative.

CORTEX (build 97): NEXUS permissions per terminal are `enabled`, `routines` and `operations`; all default enabled, with operational execution additionally requiring an unlocked NEXUS administrator. Plan/routine ownership includes the effective family/adult profile. Existing persistent-memory preference controls plan-body retention and explicit routine saving. No new volume, microphone or cloud-routing setting is introduced.

Clock (build 98): `clock24h` retains the existing General preference; `clockAlertsEnabled` defaults true and `clockSnoozeMinutes` defaults 9 (1–30). Stopwatch state/laps persist locally. Optional COMMAND `clock` module uses the existing dashboard registry. NEXUS applies only these three preferences with `clock_settings`, never a saved media volume. Exact-alarm and notification grants remain normal Android user settings; capability status is reported to NEXUS. RELAY/CORTEX permissions remain centrally managed.
