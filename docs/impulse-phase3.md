# IMPULSE Phase 3 — isolated local candidate

No merge, commit, APK build, deployment, service restart, production setting change or personality revision change. Work is on codex/dev (base c5ba766), containing latest local main 1645558. Remote main 14038ac is an ancestor, 11 commits behind local main; no synchronization merge was needed.

## Implementation

- New adaptive_context.py selects optional facts by topic for self-contained explanatory questions, retains communication/name guidance and safety/explicit constraint facts, and skips broad knowledge retrieval for simple social acknowledgments.
- Personal-profile candidates from the existing authorized retriever are reduced to relevant fields for those self-contained questions. Documents retain existing relevance ranking, profile permissions and local/cloud scoping. Uncertain, personal, correction, ordinal and referential questions keep existing bounded context.
- Personality/system instructions, recent conversation, corrections, displayed content, interruption context and Phase 1 history-before-reference ordering remain unchanged. No request is diverted from reasoning merely because context is filtered.
- Existing deterministic clock/date/timezone/health/timer/lighting routes and their execution brokers remain in place. The second command parse is replaced by reuse of the first result; no new action classifier or authorization shortcut is added. Existing scene confirmations, unknown-device clarification and ambiguous-command planning remain enforced.
- Existing NEXUS performance diagnostics receive numeric fact counts/characters, knowledge characters and prompt evaluation time; no household content, new settings or UI changes.
- No ordinary-conversation capability registry or infrastructure dump existed to remove: dynamic capability context is already zero; explicit health/reference/tool paths remain selective. Do not claim a new routing speedup where the baseline already avoided inference.

## Actual original → candidate measurements

Same Qwen3 4B on ASTRA-2; full isolated Core API runs on the Mac using synthetic local databases and approved revision-15 instruction texts. No production conversation API, device control, audio or private household data is used. Milliseconds; single matched samples, not statistical estimates. API total is the local Core handler duration through complete response, not first audible speech or a production Core hardware benchmark.

| Case | Input tokens | Reused tokens | Prompt evaluation | TTFT | Local API total |
|---|---:|---:|---:|---:|---:|
| FAMILY fresh prefix | 1143 → 984 | 3 → 12 | 2022 → 1920 | 2168 → 2062 | 3192 → 3075 |
| ADULT fresh prefix | 1483 → 1324 | 12 → 12 | 2650 → 2384 | 2798 → 2510 | 3817 → 3541 |
| FAMILY identical warm question | 1143 → 984 | 1142 → 983 | 31 → 31 | 142 → 96 | 1154 → 1014 |
| ADULT identical warm question | 1483 → 1324 | 1482 → 1323 | 31 → 32 | 112 → 104 | 1124 → 1286 |
| FAMILY greeting | 1358 → 1160 | 1058 → 1058 | 634 → 247 | 690 → 314 | 971 → 572 |
| ADULT greeting | 1706 → 1508 | 1398 → 1405 | 673 → 259 | 732 → 361 | 999 → 590 |
| FAMILY corrected-context recall | 1251 → 1251 | 902 → 902 | 709 → 729 | 767 → 841 | 857 → 937 |
| FAMILY explicit memory lookup | 1276 → 1276 | 1007 → 1007 | 588 → 594 | 676 → 693 | 831 → 817 |
| FAMILY complex troubleshooting | 1313 → 1313 | 1032 → 1032 | 612 → 615 | 668 → 681 | 1656 → 1580 |
| FAMILY return after ADULT requests | 1389 → 1385 | 1123 → 1120 | 614 → 614 | 800 → 862 | 904 → 965 |

Clock, timer create/list and health each used zero LLM calls in both versions, with local API durations 2–7 ms. Corrections and memory lookup returned the expected synthetic values in both profiles, including the profile switch/return. Complex requests retained inference and proposed checks without executing household actions. Some timing differences reflect output length, response variation and scheduling; full-context cases show no consistent improvement and sometimes regress modestly. No claim that all requests are faster. Imperfect analogies and generic offers remain outside this phase.

Fresh-prefix tests retain a resident model (reported loading 1–3 ms), with unique early trial IDs; they do not intentionally unload production Ollama. Initial fresh-prefix/warm pairs were retained because a subsequent conservative correction/ordinal guard does not affect those queries. The candidate alone was rechecked afterward; its already-cached trial IDs are recorded separately and are not presented as cold results. Final safety/constraint guards do not alter the synthetic benchmark fixtures. Raw results include numeric cache reuse matched to Ollama logs, response samples and this provenance: [benchmark data](impulse-phase3-benchmark.json).

## Input attribution without sensitive content

Incremental Ollama token-count probes on the synthetic initial FAMILY question: system/profile wrappers + chat template/trial marker/current question 432; custom personality +485; history +0; explicit facts +160; retrieved knowledge +66; dynamic capability context +0 = 1143 total. A separate four-message synthetic correction history adds 56 tokens. These are template-aware incremental differences, not production private-content measurements or universal per-component constants. Candidate initial input is 984 tokens (159 fewer). No production component breakdown can be reconstructed exactly from the historical persisted aggregate alone.

## Residency investigation and recommendation — not applied

The Core provider explicitly sends keep_alive=30m. Ollama's inspected service environment has no KEEP_ALIVE override. The last earlier benchmark finished around 16:50:58 UTC and the recorded cold reload started at 17:25:08, a roughly 34-minute idle interval. Normal expiry is consistent with this interval; logs available at INFO do not explicitly identify the unload trigger, so a manual unload/restart cannot be conclusively excluded. The recorded ATLAS initial turn is already partitioned: model load 1507 ms + prompt evaluation 4017 ms + unpartitioned first-token/transport/scheduler remainder 35 ms = 5559 ms. All 37/37 layers were offloaded; this is not evidence of CPU inference or a 1.5-second queue.

Current /api/ps confirms Qwen3 4B fully resident in VRAM with an 8192-token context and expiry approximately 30 minutes after a benchmark request. GTX 1060 snapshots: 3841/6144 MiB used, 0% utilization, 40°C and 5.29 W before the benchmark; 43°C and 23.85 W shortly after work. These are spot readings, not an unloaded baseline, maximum temperature or sustained idle-power/thermal test. Approximately 2303 MiB was free at the sampled context size. Other GPU workloads, larger contexts and model concurrency can reduce that headroom.

Recommend an approved, monitored primary-only persistent-residency trial on dedicated ASTRA-2, preserving GPU auto/full offload and all existing CPU fallback policy. Indefinite keep_alive can avoid an observed ~1.5-second cold load but cannot remove uncached prompt evaluation; larger ADULT prompts remain above one second. Do not pin a CPU fallback unnecessarily or force GPU use when CUDA is unavailable. Resident VRAM and post-inference clocks may affect idle power; validate a sustained idle/load interval before making it permanent. No production residency change was made.

Ollama documents negative keep_alive as indefinite residency and per-request values overriding the server environment: [official FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx). Thus setting only a global environment variable would not override Core's explicit 30m requests. Implementing any primary-only residency preference is a separate approval step.

## Verification, risks and integration

90 distinct targeted tests passed across the final regression/guard runs (89 in the focused command/context/ECHO/streaming/knowledge suite, plus the added constraint-retention test; final context subset 15/15). Two legacy tests expecting synchronous explicit-memory tool responses fail identically on unchanged HEAD and the candidate; the asynchronous memory queue is preserved and these tests were not silently fixed or counted as passing.

Lexical selection can miss semantic aliases; conservative fallbacks and always-retained constraints limit this risk, and optional fact capacity remains the existing 800 characters. The existing retriever's truncated personal-profile format and context limits are unchanged. Single-run latency gains are not guarantees; profile switching and full-context reasoning can still incur substantial evaluation. No ASR, TTS, playback, personality-fidelity or physical tablet performance claim is made from these local tests.

Antigravity owns HORIZON. Its current branch checkpoint 774d030 changes terminal UI and relay.py; this candidate changes neither. Direct app coordination was attempted but the connection failed, so an acknowledgement remains outstanding. Integration handoff: Codex reserves adaptive_context.py/conversation.py and corresponding tests/benchmark artifacts; Antigravity keeps its UI/relay changes. Review both diffs before any integration; do not overwrite either branch or deploy a combined unreviewed bundle.

After approval: commit/review this bounded Core-only patch, coordinate the integration checkpoint, obtain a fresh monitoring-safe maintenance gate, retain the current Core release and revision 15, deploy only Core, then run one memory/correction/isolation check per terminal with production timing verification. No APK is required. Rollback is the retained Core release; personality revision 15 need not change. Persistent residency should be approved/tested separately. Stop here pending approval.
