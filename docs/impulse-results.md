# IMPULSE production baseline

Core builds on 19ab7e8 and the HORIZON and JUNIOR main checkpoint. Android build 138 remains on both terminals. No APK is required for this release.

* Qwen3 4B keeps the stable prompt prefix, selective context, primary residency and configured fallback. Bella, capture, endpointing, keyword cancellation and one-chunk prefetch are unchanged. The router now propagates spoken completion to streaming providers.
* Cinema references and timers survive intervening clock queries. Current media needs an authenticated, matching terminal reply. A screen selection alone cannot establish playback. Download summaries use the live queue and require the adult profile.
* Search, history, handoffs, confirmations and terminal facts are scoped by profile. Untagged legacy transcripts and terminal facts are retained in storage and excluded from automatic use. Explicitly shared household Knowledge Center entries keep their existing permissions. JUNIOR conversation is local and separate from household history.
* NEXUS averages inference turns separately. Stage details include authenticated speech attribution, tool outcomes, knowledge counts and server stream cleanup. These do not measure physical playback onset, end-to-end audible latency or time from a spoken stop.
* Physical acceptance remains open for speaker feedback, silent interruption, natural pacing and follow-ups during real playback. Android only requests acoustic echo cancellation in communication mode when supported. No new acoustic processing was enabled.

## Historical record

### Build 99 withdrawal

Build 99 is withdrawn from further development. Its source/APK are preserved in `build/impulse-preserved`. The prior voice pipeline is restored in source; forward recovery build 100 preserves Android data and downgrade restrictions. Only IMPULSE code is removed; concurrent NEXUS work is retained. Deployment results are recorded after verification.

# IMPULSE — focused voice latency work, build 99

Measured on December 9, 2026. Existing sentence streaming, asynchronous memory jobs, follow-up context, local/cloud permissions, wake arbitration, cancellation, Bella and user-selected volume are retained.

| Stage | Measured baseline / change |
| --- | --- |
| Native wake/endpoint replay | Same existing `am_michael-clock.wav`, padded only with silence: wake at 1.760 s in both versions; VAD speech-end-to-command 2434 → 448 ms. Desktop native detector replay, not a physical microphone measurement. |
| ASTRA-2 existing Qwen3 4B Q4 instruct | Two identical short-prompt requests: cold TTFT 1808 ms (1537 ms load), warm TTFT 85 ms; warm first sentence 559 ms. GTX 1060 6 GB node; no new model downloaded. |
| Bella CPU synthesis on Core Ryzen 7 6800H | 48-character sentence 905–914 ms; 15-character acknowledgement 397–409 ms. Actual private worker; no playback. |
| Cached STT on Core | Same synthetic sentence, tiny.en beam 5/1: 389/324 ms; base beam 5/1: 500/469 ms. Both transcribed the sentence correctly. One sample cannot establish real microphone accuracy; models and beam defaults retained. |

Changes: adaptive native endpoint tail (160 ms for short utterances, 400 ms for longer speech) plus 320 ms VAD hangover replaces 2 s tail/450 ms VAD. Local inference reuses HTTP connections and lets chat validate availability, removing the redundant model-list request; explicit health checks remain. Exact standalone greetings/thanks use profile-aware responses, with custom personality guidance falling through to inference. Context references, confirmations and compound commands never match this path. Only a fixed set of static social WAVs is cached in RAM, keyed by actual voice/rate, bounded to 12 entries/4 MiB; no personal speech is cached or persisted.

Existing NEXUS Intelligence diagnostics now expose server context/routing/load/prompt/token/generation timings and numeric terminal endpoint/STT/TTS/buffering/player-start measurements. Samples are authenticated, bounded and contain no speech/audio. Server and terminal samples are labeled as potentially different turns; overlapping stages are not additive. Player start is a software proxy, not acoustic speaker onset. Current samples are in-memory and reset with Core.

Automated verification: 65 backend tests and 17 native voice lifecycle tests passed. Existing native fixture suite: 33/34 passed; wake-only-timeout.wav produces a command in both baseline and new settings, a pre-existing detector/capture limitation. No new fixture failures. Physical noisy-room endpointing, true speaker onset, interruption and both-terminal conversational timing remain acceptance checks.

Architectural limits: STT still begins after endpointing; transcript speculation would require cancellation/accuracy work beyond this bounded change. Bella produces complete sentence WAVs, and native playback synthesizes subsequent sentences sequentially. Consequently neither <500 ms simple speech nor <1 s ordinary conversation is claimed. Resident-model prompt reuse is already provided by Ollama and its existing 30-minute keep-alive; cold load remains after expiry/restart. No speculative cloud routing, smaller context window, large model download or new service was introduced.

Deployment: the single build 99 APK and matching Core bundle were built/published successfully through the existing checked workflow. ATLAS wireless upgrade is verified by installed versionCode and fresh heartbeat; SOVEREIGN authenticated OTA is staged awaiting normal installer approval. NEXUS → ASTRA Workspace → Intelligence & Voice displays the deployed measured-stage panel. Current pre/post ATLAS media volume is 93%; SOVEREIGN baseline is 72%. Build 98 retained for recovery. Real microphone-to-speaker acceptance remains pending; synthetic replay numbers are not claimed as physical terminal end-to-end latency.
