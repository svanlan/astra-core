# SENTINEL requirements

Authoritative correction — December 7, 2026; terminal build 93 onward.

SENTINEL automatically activates live camera video and audio while preserving the terminal's current user-selected media volume. SENTINEL must never automatically override the user's volume preference.

The armed camera still opens fullscreen and its stream audio is enabled automatically. System media volume and system mute remain unchanged on activation, repeated events, stream reconnection and closure. User volume changes during monitoring persist. No earlier volume is saved or restored, and no monitoring-specific volume setting or mode is supported. This permanently supersedes the previous 100% monitoring-volume requirement.

Preserve camera selection, assignments, sound detection, supported configured motion behavior, delivery, cooldowns, deduplication, reconnects, persistence, arm/disarm and priority over contextual responses. Verification must distinguish actual physical camera detection from synthetic event delivery and software audio status from human-confirmed audibility.
