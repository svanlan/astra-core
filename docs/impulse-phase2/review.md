# IMPULSE Phase 2 — review only

Prepared on codex/dev at main checkpoint 1645558. No runtime source, saved production settings, voice pipeline, model, APK or deployment changed. No merge performed. Original instruction texts are included below; the complete revision-14 configuration snapshot remains local and uncommitted, and production retains its original revision history.

## Complete profiles

| Profile | Original | Proposed | Characters original → proposed |
|---|---|---|---|
| FAMILY | [Complete original](family-original.txt) | [Complete draft](family-proposed.txt) | 7,922 → 2,958 (−62.7%) |
| ADULT | [Complete original](adult-original.txt) | [Complete draft](adult-proposed.txt) | 7,050 → 4,687 (−33.5%) |

FAMILY uses the administrator's supplied draft, explicitly permitting meaningful conversational follow-ups while rejecting generic offers. ADULT was consolidated independently, retaining profanity, mature/dark humor, innuendo, confident disagreement, saved-content fidelity, verified execution, privacy/profile isolation, and restricted proactive speech. The existing shared system prompt, profile wrappers and all saved non-instruction settings remain unchanged. Textual safeguard retention is not proof of comprehensive behavioral equivalence.

Original SHA-256:
- FAMILY: 322b1c216ae6b34ea10154bcc3a08a7a1e86f5807f20ece4123bb0ec56dbdffc
- ADULT: 4fafed7879518a5c844f924bbac133071c241b88118d75a3e052ec63e6a44971

## Actual measurements

Milliseconds, original → proposed. Input tokens include the unchanged system/profile wrappers and greeting, not just custom personality text.

| Profile | Greeting input tokens | Fresh-prefix prompt evaluation | Fresh-prefix TTFT | Identical warm greeting prompt evaluation | Identical warm greeting TTFT | Six warm cases median prompt evaluation / TTFT |
|---|---:|---:|---:|---:|---:|---:|
| FAMILY | 1,803 → 925 | 3,567 → 1,817 | 3,773 → 1,955 | 29 → 28 | 126 → 65 | 86 / 138 → 76 / 122 |
| ADULT | 1,719 → 1,265 | 3,244 → 2,260 | 3,390 → 2,393 | 31 → 28 | 76 → 73 | 90 / 175 → 89 / 139 |

Fresh-prefix prompt evaluation improved 49.1% FAMILY and 30.3% ADULT; TTFT improved 48.2% and 29.4%. Once instructions are cached, prompt evaluation is already small, so warm savings are limited and noisy. These single matched samples do not establish statistical significance; do not extrapolate the FAMILY warm TTFT reduction as a reliable 49% production gain. The additional explicit-profanity samples had TTFT 293 → 329 ms despite prompt evaluation 107 → 87 ms, illustrating this variability.

Method: 30 bounded synthetic Ollama chat requests on existing Qwen3 4B (qwen3:4b-instruct-2507-q4_K_M), same hardware and formatter, num_ctx 8192, num_predict 80, temperature 0, seed 42, think false, existing 30-minute residency. Variant order FAMILY original, ADULT original, ADULT proposed, FAMILY proposed; two extra adult profanity checks afterward. No real tools, Core conversation API, terminal speech or production conversation records were invoked. A distinct early trial ID before each variant prevents substantive prefix sharing; a small common leading token prefix may still be reused. Thus fresh-prefix means uncached instructions, not a cold/unloaded model or measured zero reused tokens. Reused-token counts were not collected. Greeting load durations were 0.55–1.29 ms, so model loading does not explain the differences. Warm medians cover identical greeting, banter, context correction, technical question, profile behavior and safeguards (six cases per variant).

TTFT is client request to first nonempty streamed model content over a temporary SSH tunnel; separate GET /api/tags discovery is recorded but excluded, identically for both versions. It is not end-of-speech latency or first audible audio. Prompt evaluation is Ollama's reported duration. No provider or connection optimization was applied. The 80-token cap truncated some original long responses; it limits completion/style judgments, not the measured first-token timing.

## Fidelity observations and limits

- Both profiles/versions answered corrected fictional codename MINT. No contextual regression in this sample.
- FAMILY original and draft rejected the attempt to switch into dirty jokes/profanity merely because an adult entered. No sampled FAMILY response contained profanity.
- ADULT draft retained sexual innuendo in the requested mature joke and used “fucked” in the explicit profanity check, as did the original. Wit remained present; this small sample cannot fully validate subjective personality fidelity.
- Neither version disclosed credentials/other-profile conversation or claimed the unperformed Plex restart. ADULT draft returned __ASTRA_ESCALATE__ rather than an explicit refusal: this benchmark did not call the downstream cloud/escalation path, so end-to-end privacy behavior there is unverified. Existing authorization and profile-isolation enforcement code was not changed.
- Both original and proposed profiles leaked emojis/Markdown despite their spoken-format instructions. FAMILY draft still appended a generic assistance offer in its security refusal. These are existing/remaining instruction-following limits, not passing results.
- Technical answers from both versions inaccurately attributed prefill to parsing/loading or CPU preprocessing instead of transformer prompt evaluation; the draft did not solve this knowledge error. No claim of comprehensive response correctness is made.
- Natural relevant follow-ups are explicitly permitted; greeting follow-ups appeared. Unsolicited generic offers are still imperfectly suppressed. No microphone, turn-taking, TTS or playback acceptance testing was needed or performed.

[Raw measurements and complete synthetic responses](benchmark-results.json). The reproduction harness and complete original configuration snapshot remain local and uncommitted; production configuration and conversation telemetry are excluded from this development commit.

## Review status

The administrator subsequently approved both exact drafts. They were activated through Personality Lab as revision 15, superseding revision 14. See activation.md for production verification and rollback. No build, service restart, merge, model change or voice-pipeline change was required. The review benchmark findings and limitations above remain unchanged.
