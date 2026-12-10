# IMPULSE Phase 4 — local Cinema candidate

Base: codex/dev 5fa0ecf, which includes latest local main 1645558. Antigravity's HORIZON runtime change remains confined to relay.py; this candidate changes neither it nor terminal/QML files. No merge, commit, build, deployment, production configuration change, extended monitoring or manual-testing wait.

## Changes

- Explicit Plex title searches use existing bounded Plex search directly, returning server results without AI extraction/ranking or automatic playback. Examples: “Search Plex for Dune”, “Find the movie Dune”, “Find Dune in Plex”. Ambiguous results remain choices; playback still requires a unique exact match/year, including checking the search pagination flag.
- Fully consumed objective filter listings bypass both AI stages. The grammar reuses existing genre, actor/director, year/decade, duration, watched-state and ordering filters. Unparsed qualifiers, conflicting genres/types or multiple date/duration bounds retain the existing inference path.
- Recommendations with fully parsed objective filters skip extraction but retain the original preference-aware candidate ranking. Complex taste/similarity requests and contextual refinements retain extraction plus ranking; ranking prompts, candidate bounds and server-side result validation remain unchanged.
- Existing direct title play/resume/restart, ordinal selection and next-episode behavior stay deterministic. Explicit “Play Example Show season 2 episode 3” and S2E3 notation now resolve existing server episode metadata, then use the unchanged playback action/position/acknowledgment path. Duplicate or bounded/ambiguous episode results require clarification.
- Corrected directly related filter failures exposed by fixtures: “movie with little gore” is not an actor filter; inferred watched/runtime constraints are discarded when absent from the request. Prior follow-up constraints remain intact. Unresolved qualitative wording is retained as ranking taste rather than silently lost.
- Request-scoped inference telemetry records logical structured-call count, filter/ranking elapsed time, total Cinema elapsed and available aggregate token counts. Inference-dependent results no longer claim “no language model required”; NEXUS performance classifies them as “Inference-assisted tool”. Failed attempts remain counted, unknown token counts remain unavailable. No UI changes.

## Actual small benchmark

Actual existing Qwen3 4B inference through a temporary loopback tunnel; three synthetic Plex catalog entries, fixture search/details/candidates, no production Plex or household data. Keep-alive explicitly remained -1m, preserving GPU residency. No playback was sent to a physical terminal. Durations are local Cinema orchestration wall time, including actual model calls; fixture Plex calls have no network latency. These are single samples, not production end-to-end latency or a replay of the historical 7914-ms request.

| Case | Original AI stages / result | Candidate AI stages / result | Original → candidate time |
|---|---|---|---:|
| Direct play | 0 / valid pending playback | 0 / valid pending playback | 0.29 → 1.07 ms |
| Resume | 0 / position retained | 0 / position retained | 0.06 → 0.12 ms |
| Literal title search | 2 / exact title | 0 / exact title | 1715.02 → 0.38 ms |
| Objective filter listing | 1 / incorrect no matches | 0 / all objective matches | 873.94 → 2.00 ms |
| Simple recommendation | 1 / incorrect no matches | 1 ranking / expected matches | 843.28 → 1089.23 ms |
| Contextual recommendation | 1 / incorrect no matches | 2 / expected low-gore matches | 827.83 → 1939.32 ms |
| Qualitative follow-up | 1 / incorrect no matches | 2 / expected low-gore matches | 944.43 → 1832.79 ms |

Only the literal title lookup provides a successful-result before/after speed comparison. Direct playback/resume already avoided inference, so tiny fixture differences are noise, not gains. Objective listing both removes inference and corrects the baseline false empty result. Recommendation baseline failures stopped before ranking, so their shorter times are not valid successful-work comparisons; do not claim a measured recommendation speedup from this data. Architecturally, the simple recommendation now skips redundant extraction and performs one ranking call rather than two stages when the original extractor returns valid filters.

Candidate simple ranking: 1088.52 ms, 258 input / 14 output tokens. Contextual extraction/ranking: 942.16 / 993.69 ms, 448 aggregate input / 34 output tokens. Follow-up extraction/ranking: 815.49 / 1014.26 ms, 521 aggregate input / 31 output tokens. All final candidate correctness checks passed: valid server IDs, exact title, objective matches, expected resume position, and excluding explicitly unwanted graphic-gore fixtures. Prior unsuccessful candidate samples are retained in raw artifacts; only affected contextual cases were rechecked after the related correctness fixes.

The historical ~2180-ms extraction and ~4990-ms ranking can be avoided entirely for supported literal searches/listings; this fixture does not quantify production Plex network time or guarantee those exact savings. Full 24-candidate ranking remains potentially expensive and is intentionally retained where recommendation quality needs it.

## Verification and limits

43 focused fixture tests passed across existing Plex tests and Cinema routing tests. Coverage includes ambiguity, server metadata/position, episode selection, objective-parser completeness, explicit preference forwarding, complex/follow-up ranking, unsupported hallucinated constraints, inferred-tool telemetry including failures, request concurrency isolation, and bounded result disclosure. Existing Core authentication, idempotency, execution verification and profile-scoped retrieval are untouched.

Literal title syntax is deliberately narrow; other wording can still use inference. Literal search displays up to five results and reports limited results rather than promising recommendation pagination. Explicit episode lookup uses the existing bounded 500-episode helper and conservatively declines when its limit is reached. Grammar coverage is not exhaustive; semantic extraction/ranking accuracy beyond these fixtures is not guaranteed. Structured calls are nonstreaming: stage elapsed includes queueing, discovery/connection, prompt evaluation and generation; per-stage TTFT is unavailable and is not fabricated. Counts are logical inference stages, not hidden failover attempts.

Model, personalities (revision 15), adaptive context, cache ordering, primary indefinite residency and CPU fallback settings remain unchanged. No microphone, wake word, STT, endpointing, TTS, playback implementation, Cinema UI or unrelated services were modified. Live Plex/physical playback validation is intentionally pending any later approved deployment; no manual testing was requested or awaited.

[Raw synthetic measurements](impulse-phase4-benchmark.json). Changes remain uncommitted and isolated for review. Stop here; no production activation is authorized.
