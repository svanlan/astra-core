# ASTRA master specification

## SENTINEL — authoritative volume requirement

Effective December 7, 2026, terminal build 93 onward:

“SENTINEL automatically activates live camera video and audio while preserving the terminal's current user-selected media volume. SENTINEL must never automatically override the user's volume preference.”

This permanently supersedes the former 100% monitoring-volume requirement and earlier-volume restoration. Activation, subsequent events, stream reconnection and closure preserve system media volume and mute. User adjustments during monitoring persist. Camera-stream audio activation remains automatic.

Retain armed camera selection, monitoring assignments, detection and event delivery, cooldowns, deduplication, reconnects, configuration persistence, arm/disarm and fullscreen priority over contextual responses.

Detailed contracts: [SENTINEL requirements](sentinel-requirements.md), [terminal settings registry](terminal-settings-registry.md), [NEXUS specification](nexus-master-specification.md). The [living roadmap](../MASTER_ROADMAP.md) and [development handoff](../ASTRA_HANDOFF.md) carry this superseding requirement.

### ECHO conversation history — December 9, 2026

The existing conversation-history setting applies equally to family and adult
profiles. With history enabled, both profiles persist user turns and ASTRA answers
and use them for follow-up context after restart. Adult mode must not silently
suppress history. With history disabled, both profiles retain only bounded
in-session context. Existing terminal ownership, access controls and local/cloud
consent remain in force. This supersedes the adult-profile history exception.

### PROJECT RELAY — December 9, 2026

RELAY reuses Core terminal authentication, ECHO, remote-command delivery, media adapters
and strongest-signal wake arbitration. Conversation and supported display/playback
handoffs require recipient acceptance. The destination retains its identity, profile,
voice, volume and history preference; prior destination conversations remain archived.
Transferred conversation context is local-only for subsequent routing unless separately
consented. Adult-profile content cannot be handed to family-profile terminals.

Intercom uses the administrator-selected two-way push-to-talk mode: explicit incoming
accept/decline, hold-to-talk, microphone mute and disconnect. Audio is RAM-only, never
recorded or sent to AI. Only one participant can transmit at a time. Calls end on
SENTINEL activation, connection loss or timeout. RELAY never changes system volume.
Announcements respect destination permission, quiet hours and busy state. Rooms,
permissions, quiet hours, diagnostics and metadata-only activity history live in NEXUS.
Shared timers remain owned by their originating terminal.

Playback handoff requires the source to confirm pause before destination playback.
Plex and seekable on-demand music use the destination's own stream authorization;
stream URLs/credentials are not transferred. Position and matching item playback must
be confirmed before completion. Failure leaves the source paused; there is no automatic
restart that could create duplicate playback. Core restart interrupts pending RELAY
sessions instead of replaying them. SENTINEL video/audio always has priority.

RELAY build 96 correction: refresh-independent push-to-talk controls, cancellation of stale microphone grants, disconnect cleanup and a bounded three-second inactive floor lease. Announcements report completion after speech finishes; playback payloads transfer media identity/position without nested stream credentials. Both terminals installed build 96 by OTA; physical conversation context transfer passed with a separate family-profile test. CORTEX implementation is now prepared; see the current roadmap.

CORTEX build 97 adds reviewed bounded task plans, verified-result branches and dependencies, reusable profile-scoped routines, cancellation, native task controls and NEXUS administration. Execution reuses existing household tools, receipts, recipient acceptance and registered diagnostic workflows; no model-generated shell, implicit privileged approval, automatic retry after uncertainty, monitoring interruption or volume override is allowed. Production deployment of existing build 97 and its frozen Core bundle is verified on both terminals; physical acceptance remains pending. See `cortex-requirements.md`.

Clock and categorized Settings (build 98): native Clock, shared named timers with pause/resume/add, terminal-owned recurring alarms/snooze, persistent stopwatch/laps and optional COMMAND widget reuse current components. Settings expose supported persistent controls in eight categories; NEXUS administers Clock schedules/preferences. Android background delivery is permission-dependent, occurrence-deduplicated and subordinate to SENTINEL/intercom; no media-volume override is permitted. See `clock-requirements.md` for limitations and verification.
