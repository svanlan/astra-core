# IMPULSE Phase 1 — isolated candidate, not deployed

Base/handoff: clean `codex/dev` at Antigravity checkpoint `e3c3141` before edits. HEAD remains there; changes are uncommitted and isolated. Main was not modified or merged.

Only runtime change: retain the system/personality instruction prefix and stable conversation history first, followed by the same changing reference messages in their original relative order, with the current request last. Local-only markers, cloud eligibility, profile lookup and reference delimiters are preserved. References are not retained in the history cache. No setting or mode is added. Provider discovery/connection behavior remains unchanged: measured discovery was 29–103 ms, and changing it would confound this cache-only comparison.

## Actual small benchmark

Original family revision 14 retained verbatim (7,922 characters; SHA-256 in `benchmarks/impulse-phase1.json`). Qwen3 4B, 8192 context, existing hardware, deterministic short synthetic requests; no real household actions or audio. Baseline ran before runtime edits. Five requests per variant: first conversation, changed displayed reference, synthetic JSON tool, return to conversation, displayed-content question. Distinct trial IDs forced separate initial prefixes. Ollama journal counts were matched to API token counts and prompt durations. All 10 answers met their expected codename/display/JSON checks.

| Case | Reused tokens, before → after | Prompt evaluation ms | TTFT ms |
| --- | --- | --- | --- |
| first_conversation | 0 → 9 | 4055.17 → 4115.17 | 5718.84 → 4297.74 |
| changed_reference | 1810 → 2073 | 831.49 → 217.74 | 981.31 → 275.33 |
| synthetic_tool | 3 → 32 | 68.22 → 28.66 | 273.43 → 173.01 |
| after_tool | 1810 → 2073 | 835.36 → 216.56 | 973.04 → 352.5 |
| display_reference | 2124 → 2124 | 84.2 → 87.35 | 182.68 → 200.01 |

The two changed-reference cases averaged prompt evaluation **833.43 → 217.15 ms (74% lower)** and TTFT **977.18 → 313.92 ms (68% lower)**; 263 more prefix tokens were reused each time. The optimized first prompt still took about 4.1 seconds to evaluate: this does not remove the large uncached personality-prefix cost. Its baseline TTFT also included 1537 ms model loading versus about 1 ms afterward, so that first TTFT improvement is not attributed to the candidate. The synthetic tool benefited from a previously cached identical tool prompt across runs; its improvement is also not attributed to this change. Same-reference question performance was essentially unchanged/slightly slower.

Ollama already restores cached conversational prefixes after a tool request; conversation and tool prompts do not need to share instructions. This candidate leaves tool prompts and tool execution untouched. N=1 per case/variant is a controlled feasibility result, not p95 evidence or physical voice acceptance. Test-only trial markers and synthetic reference data are not production instructions.

## Verification and risk

32 targeted tests passed, covering ECHO/streaming and new context ordering, system-instruction identity, current visual-reference selection and history/profile/session separation. The principal regression risk is changed recency weighting of reference data versus historical replies; data tags/system precedence and current request placement remain intact. No claim is made about recognition, real household execution, physical speech latency or complete personality fidelity from these synthetic checks. Wake/microphone/endpoint/STT/Bella/TTS/playback/UI files and personality content are untouched.

## Release approval

1. Review this candidate and the separate unapplied personality draft. Approve cache-only changes independently of personality edits.
2. After merge/release approval, use a monitoring-safe window for a Core-only checked release, retaining the current Core for rollback. No APK is required for these Python-only changes.
3. Run one short conversational reference check and one mixed tool/conversation check on each terminal; verify profile isolation and SENTINEL priority. Revert the two runtime files/Core release if correctness regresses.

Initial benchmark stage performed no build, merge or deployment. The user subsequently approved committing, reconciling with main and Core-only deployment; production results follow after verification.
