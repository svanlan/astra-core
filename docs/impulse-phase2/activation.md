# IMPULSE Phase 2 activation — December 10, 2026

Activated the exact approved FAMILY and ADULT instruction drafts together through the authenticated Personality Lab Save Personality operation. Active revision: **15**. Previous revision **14** and earlier revisions remain in the existing database for rollback. Only family_instructions and adult_instructions changed; all other runtime personality settings are identical to revision 14.

The existing Form validator strips surrounding whitespace: each approved file's single final newline was removed on save. All substantive characters match exactly. Persisted hashes after this standard normalization:

- FAMILY: b6308199f119a4bb329086d7d4c06b4128296303a9a9b66cdb2c15512ec0feff
- ADULT: b7d8839b7398c0551de47be049a1760ba636a1bf6a059bd3b4b2bcca59236ae1

Reloaded Personality Lab and verified saved contents; independently verified persistence and unchanged settings using SQLite read-only mode. ATLAS remains assigned/active ADULT; SOVEREIGN remains FAMILY. The family effective prompt includes only family guidance, while the adult inspector correctly redacts private guidance. Both terminals are online with recent heartbeats; Core readiness is OK. The separate direct Core NEXUS status request was access-restricted; fleet health was verified through the existing authenticated NEXUS UI instead.

## Actual production measurements

These are Core's recorded model first-token/prompt-evaluation times from the user's physical terminal checks, not end-of-speech or first-audible-audio measurements. Existing conversation context contributes to input counts. Single examples, not a repeated benchmark.

| Terminal/profile | Turn | Input tokens | TTFT | Prompt evaluation | Context retrieval |
|---|---|---:|---:|---:|---:|
| ATLAS / ADULT | Initial test statement | 2,035 | 5,559 ms | 4,017 ms | 4.106 ms |
| ATLAS / ADULT | Contextual recall | 2,107 | 760 ms | 717 ms | 3.796 ms |
| SOVEREIGN / FAMILY | Initial test statement | 1,621 | 2,643 ms | 2,504 ms | 4.276 ms |
| SOVEREIGN / FAMILY | Contextual recall | 1,562 | 455 ms | 414 ms | 4.093 ms |

The user confirmed both terminals recalled their own test context and SOVEREIGN did not acquire ATLAS's marker, and observed SOVEREIGN responding faster. Read-only database-computed test flags confirmed the respective recall markers without returning private conversation text. The shorter FAMILY prompt/context required less prompt evaluation in these samples. ATLAS's initial TTFT also contains 1,542 ms outside reported prompt evaluation; its cause was not separately measured here, so do not attribute it to a tablet defect or a specific provider stage. No physical audio-start instrumentation was added.

Qwen3 4B and Kokoro Bella remain selected. Phase 1 Core release/cache ordering is unchanged. No source/runtime/voice-pipeline edits, service restarts, APK builds, terminal installations, merges or HORIZON modifications occurred. No model benchmark was repeated. Emoji/Markdown normalization, generic-offer suppression and technical reasoning improvements remain deferred.

## Immediate rollback

While revision 15 remains current, Personality Lab → **Rollback Previous** restores revision-14 settings by creating the next revision through the normal audited mechanism. Original rows remain retained. If another administrator saves a later revision, inspect history/current settings before rollback rather than assuming one step still reaches revision 14. Complete original instruction texts are retained alongside the approved drafts; the full original configuration snapshot stays uncommitted locally. No APK or Core rollback is needed for this configuration-only activation.

Only generic profile instruction texts, synthetic benchmark results, review notes and this non-sensitive numeric deployment summary are included in the local development commit. Production database snapshots, terminal identifiers, private conversations, credentials and detailed production telemetry artifacts are excluded.
