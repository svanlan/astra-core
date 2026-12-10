# IMPULSE Phase 1 — Core deployment verified

Base/handoff: clean `codex/dev` at Antigravity checkpoint `e3c3141` before edits. The verified candidate was committed as `08daac8` and main fast-forwarded cleanly from that checkpoint after user approval; Antigravity stabilization files were preserved.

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

## Approved production deployment — December 10, 2026

Commit `08daac8` deployed through the existing Core-only checked release workflow to `/opt/astra/releases/20261210T163053Z-y1jn7J`. Fresh maintenance diagnostics showed both terminals disarmed and idle before deployment. Checked backup/configuration/readiness succeeded. Core is healthy, both terminals remain connected on build 100, and the deployed cache and Antigravity stabilization source hashes match the approved commit. No APK build/install occurred. The prior release `/opt/astra/releases/20261210T154448Z-yeqxQz` is retained and explicitly recovery-pinned. Cached sudo was revoked.

The user confirmed checks succeeded on both ATLAS and SOVEREIGN: conversation context persisted across the time command; displayed agenda reference was accurate; SOVEREIGN did not acquire ATLAS's MAPLE marker. Read-only metadata confirmed ATLAS uses the adult profile, SOVEREIGN family, MAPLE present in ATLAS answers and absent from SOVEREIGN's codename answer. Family personality remains revision 14 with the original SHA-256; the shortened proposal is review-only.

| Production turn | Input / reused tokens | Prompt evaluation | TTFT |
| --- | --- | --- | --- |
| ATLAS initial codename | 2085 / 3 | 4019 ms | 4183 ms |
| ATLAS follow-up | 2147 / 1871 | 732 ms | 778 ms |
| ATLAS after time tool | 2154 / 1937 | 558 ms | 606 ms |
| SOVEREIGN agenda/reference | 2374 / 311 | 4196 ms | 4411 ms |
| SOVEREIGN reference follow-up | 2353 / 2119 | 611 ms | 657 ms |
| SOVEREIGN codename/isolation after time tool | 2457 / 2197 | 750 ms | 798 ms |

Both time actions completed in Core in 5 ms. Cache counts were matched from actual Ollama journal records by input-token count and prompt-evaluation duration to persisted production turns. Raw numeric evidence is in `benchmarks/impulse-phase1-production.json`. These are Core/model metrics, not end-of-speech-to-audible-output measurements. First uncached prompts remain slow; the small live set has no matched production before-run, so warm-vs-initial differences are not all attributed to this change. The controlled before/after benchmark above remains the attribution evidence.

No personality, microphone, STT, endpoint, Bella, TTS, playback, provider, model or terminal UI change was made. No Phase 2 work was applied.
