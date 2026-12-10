# PROJECT CORTEX

CORTEX creates reviewed task plans over existing registered household tools, saved recipes,
privacy-scoped Knowledge Center retrieval, consent-based RELAY handoffs and registered NEXUS
diagnostic workflows. It never executes model-generated shell commands or changes media volume.

- At most ten ordered steps. Explicit dependencies and verified success/failure branches.
- No side effects during planning. Start requires review; sensitive tool steps require their existing confirmation.
- Operational workflows require an unlocked NEXUS administrator and the existing action registry.
- Underspecified household preparation requests require a saved routine or explicit actions.
- Unsupported sensor predicates, negation and waiting conditions require clarification; dropped model conditions are rejected.
- Terminal actions wait for the existing playback/navigation acknowledgement. RELAY waits for recipient completion.
- Failed dependencies are skipped. Uncertain outcomes stop automatic repetition and are reported honestly.
- Cancel prevents further dispatch; an in-flight or completed change may require manual inspection.
- A Core restart marks unfinished executions interrupted. Nothing resumes or retries automatically.
- Plans/routines belong to their originating terminal and profile. History-disabled plan bodies stay in RAM;
  durable history contains execution metadata only. Explicit routine saving requires persistent memory enabled.
- SENTINEL and active intercom preempt execution. Terminal actions require a fresh build-97 connection.
- NEXUS → ASTRA Workspace → CORTEX exposes plans, routine review/edit/delete, terminal permissions,
  execution history and diagnostics. Native CORTEX controls show steps, results, confirmations and cancellation.

Conversational examples: `Plan turn on garage lights then start a 5 minute timer`,
`Create routine Movie night: dim living room lights to 25 percent then pause media`,
`Modify routine Movie night to dim living room lights to 30 percent then pause media`,
`Run routine Movie night`, `Execute plan`, `Confirm task step`, `Cancel task`, and `Help me troubleshoot Plex`.
Running a routine opens its plan for review; it does not silently perform its actions.

## Acceptance and deployment

Existing build 97 and its frozen matching Core bundle were deployed on December 9, 2026 without rebuilding.
The checked deploy-only workflow used normal sudo authentication, a freshly renewed monitoring-safe gate,
configuration/database backups and service health verification. Deployed runtime hashes match the retained bundle.
ATLAS installed in place through authenticated wireless ADB (verified 18:48:17 UTC); SOVEREIGN installed through
authenticated Core OTA and normal Android Update/Open approval (verified 18:51:22 UTC). Both reported fresh
build-97 heartbeats, Core connectivity and wake listening. Retained ECHO/security/general/appearance settings
were compared; media volumes observed were ATLAS 60% and SOVEREIGN 72%, with no volume overrides issued.
ATLAS's native CORTEX panel and NEXUS administration loaded read-only; no task was created or executed.
Temporary sudo authentication was revoked. No spoken or audible acceptance test was requested.

Builds 96, 94 and 93 remain available for recovery. Never uninstall or clear data; Android-compatible recovery
uses same-signer repair or a forward-numbered known-good build, respecting downgrade restrictions.

Deferred CORTEX: actual terminal plan review/edit/start/cancel, lighting readback, playback acknowledgement,
sensitive confirmation, profile isolation, routine reuse and SENTINEL preemption. Deferred RELAY: build-96
push-to-talk release/disconnect acceptance, playback handoff, announcements, shared-timer display and physical
wake arbitration. Previously passed RELAY conversation/context and bidirectional agenda tests are not repeated.

Automated evidence: 85 backend tests passed across CORTEX, RELAY, ECHO, streaming voice, OTA and Home
Assistant; targeted native lifecycle tests, CORTEX/RELAY/SENTINEL UI tests and NEXUS view payload checks passed.
A real local-model text-only probe dropped its requested branches; the resulting proposal is now rejected,
and the common explicit success/failure form is parsed deterministically. No probe action was executed.
Release metadata and the frozen matching backend archive are retained in `build/CORTEX-release-97.json`.
