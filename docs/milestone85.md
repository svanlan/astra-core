# Milestone 8.5 — performance and hands-free voice

Status: implementation and measured server optimization; device acceptance results are appended below after installation. Do not interpret a successful build or file-fed detector test as microphone acceptance.

## What the measurements showed

Hardware: Ubuntu 26.04, Ryzen 7 6800H, 32 GB RAM, CPU inference. Existing Qwen3 4B instruction Q4_K_M model, four threads, one inference slot, context 8192, prediction cap 768, no assumed AMD GPU support. Final build 15 extends keep_alive from 5 to 30 minutes: the host had over 26 GiB available, and live first-use requests still showed multi-second cold delays after the five-minute eviction. This changes residency, not generation settings. The comparative 20-request runs used the original five-minute residency in every variant. Cloud is disabled on this installation and has no configured OpenAI model/key.

The original system already reused warm Ollama and Whisper models. The initial isolated baseline had warm full answers at p50 4.517 s / p95 4.968 s (20), upstream first tokens at 0.070 / 0.071 s (20), median generation 13.52 tokens/s, and median warm model load under 1 ms. A fresh pipeline request took 10.932 s. Changing model size or GPU drivers would not address the principal display delay.

A second, directly comparable real HTTP test revealed a history rollover problem: dropping the oldest conversation pair every request invalidated the local prompt prefix after ten turns. Measurements used the same repeated neutron-star prompt, synthetic database, exact existing model/options, 20 warm requests per variant, loopback HTTP on the Ryzen:

| Variant | First displayed text p50 / p95 | Full answer p50 / p95 |
|---|---:|---:|
| Original buffered endpoint | 10.196 / 16.607 s | 10.196 / 16.607 s |
| Streaming alone | 0.551 / 11.666 s | 3.872 / 15.282 s |
| Streaming + bounded stable local context | 0.712 / 1.318 s | 5.384 / 5.807 s |

The final variant prioritizes consistent early useful text. It keeps a stable prefix between occasional small compactions; full history stays in SQLite. Its local prompt context is smaller after compaction, so this is an intentional context/latency tradeoff, not loss of stored conversations. Cloud context/privacy rules remain separately bounded. The identical repeated prompt is a cache-friendly workload, not proof of equivalent timing for every question or a response-quality benchmark.

The new deterministic clock path completed full HTTP requests in 0.045 / 0.046 s (20). Named and spoken-duration timers also bypass a language model. Existing allowlisted lighting, scenes, status, media and Observatory paths remain subject to actual service availability and existing confirmation rules. Action success requires the existing result/acknowledgment mechanism. Metadata-only timing spans cover context retrieval, classification, tool execution, context construction, upstream model loading/prompt/generation and stream TTFT. STT/TTS expose Server-Timing; native diagnostics record microphone/model initialization, command capture, HTTP round trips, first text and actual player PlayingState.

## Speech choices

Warm baseline Whisper base CPU int8: 0.801 / 0.816 s (20); Kokoro warm synthesis: 0.550 / 0.558 s (20). Kokoro is already a persistent private worker. Streaming now requests complete sentence chunks while subsequent text generates; a pending synthesis guard prevents duplicate/cancelled chunks and overlapping players.

Reducing Whisper beam 5 to 1 or 2 did not improve median latency on 19 synthetic clips and introduced two word errors; beam 5 stays. A separate expanded 31-clip comparison measured base p50 0.715 s (8 word errors), tiny.en 0.260 s (1), and tiny multilingual 0.420 s (9). Raw transcripts and references are retained in the results JSON. Wake-name spelling differences are included in these counts; they are not a household-noise accuracy study. Tiny.en is selected only by the tablet's explicit **Fast English transcription** option. Turning it off preserves the configured multilingual recognizer. Both models load once and are reused. If the small English model is not already cached, Core falls back to the configured model without attempting a network download on a command.

The pinned public tiny.en snapshot is `0d3d19a32d3338f10357c0889762bd8d64bbdeba`. The one-time cache preparer verifies offline loading and does not change environment files, credentials or services.

Baseline microphone initialization, silence endpoint, tablet rendering and acoustic first-audible onset were not captured in the original server baseline. They cannot be reconstructed from HTTP timings. Native PlayingState is a playback-start proxy, not an acoustic measurement. Do not claim a measured before/after improvement for these missing baseline spans.

## Offline wake implementation

The actual Android ARM64 engine is Sherpa-ONNX 2.0.3 C API with its official int8 phone 3M and English BPE 3.3M keyword models, plus local Silero VAD. Model/runtime licenses and notices are bundled under `assets/wake`; source archive digests are in `third_party/sherpa-onnx/sources.json`, and bundled asset hashes in `assets/wake/manifest.json`. Maintainer license clarification: https://github.com/k2-fsa/sherpa-onnx/issues/3802 . Google NDK r30 shared C++ runtime supplies the ABI needed by the official binaries; the existing installed NDK is unchanged. The native probe really executes on Fire OS API 28.

Two bounded models cover pronunciation differences. Default phone threshold 0.50 and English fallback 0.28 were selected against positive and negative fixtures; simply lowering both thresholds falsely woke on “master volume” and was rejected. Sensitivity scales both per tablet. Each model uses one CPU thread off the UI thread. Models load once, with a cold Fire initialization around 5.8 seconds in the initial CLI runs. The models are periodically reset with overlapping pre-roll to bound online feature history.

Ambient PCM stays in RAM on the tablet, with a short rolling pre-roll and a maximum 15-second active capture. Only wake-triggered command WAV is uploaded for transcription; it may retain the wake name as bounded pre-roll to avoid clipping the first command word, which is normalized after transcription. No microphone recordings are written to disk. Synthetic fixture WAVs are test assets, not user recordings. Capture uses 16 kHz AudioRecord, actual available echo cancellation/noise suppression, local VAD and about 500 ms of silence. A wake without subsequent command times out. The busy detector accepts only the compound stop phrase, preventing ordinary generated speech from reopening command capture. Stop immediately cancels the stream, synthesis and player without STT/LLM dispatch.

This release supports foreground-visible listening. It stops passive capture when disabled, permission is absent, or the application is not active. It does not install a microphone background service, claim screen-off support, bypass privacy controls, or configure launch at boot. Existing push-to-talk remains available. Permission and audio failures report their actual state; foreground microphone recovery is retried.

The brief voice overlay appears over normal screens only during an interaction and closes on completion/cancel. It uses existing native amber/black frames, technical typography and icon controls. Settings include listening toggle, sensitivity, terminal priority and English transcription. Scene/multi-light confirmation remains enforced; after a spoken confirmation request the user can say “ASTRA, confirm action” or “ASTRA, cancel action” within its existing 120-second validity.

## Coordination and availability

Authenticated wake claims contain only event ID, level, priority and group; the schema rejects audio/transcript fields. Core gathers detections for 250 ms, prefers level within a 3 dB band then priority/timing, and grants one terminal a 30-second lease bound to one turn UUID. Owner checks, expiration, release, replay deduplication and bounded groups/candidates/events are tested. This is a coordination foundation; only one physical Fire tablet is currently connected, so two-tablet acoustic arbitration is NOT VERIFIED. Signal level is not presented as calibrated recognition confidence.

Existing AUTO / LOCAL ONLY / GPT ONLY policy is preserved. Local tools are available in all modes. Sensitive/local-only history and disabled cloud settings still prevent cloud requests. A stream that already emitted text never silently falls back to another provider. Actual GPT end-to-end acceptance is unavailable while this installation has no configured cloud provider. Weather, Plex and YouTube Music do not become functional by receiving voice commands; unavailable integrations remain reported as unavailable.

## Reproduction and deployment reference

These are operator reference commands; the agent executes the workflow and does not require the user to run them.

- Backend tests: `build/ubuntu3144-core-check/bin/python -m pytest -q`
- Verify wake resources: `python3 tools/verify-wake-assets.py`
- Native fixture runner: `python3 tools/test-wake-fixtures.py --fixtures build/milestone85/wake-fixtures --probe build/milestone85/capture-probe-arm64 --models assets/wake --output build/milestone85/fire-wake-calibrated.json --adb "$HOME/Library/Android/sdk/platform-tools/adb" --serial G001KT0614320R44`
- Comparable server HTTP: `benchmark-streaming-http.py --source <before-or-after-source> --output <result.json> [--stream]`; execute through the active release venv on Ubuntu. It creates only an isolated synthetic database and authenticated loopback app.
- Normal APK and matching Core: `./tools/build-and-push`. The existing checked deployer backs up the DB, preflights dependencies/configuration, preserves the runtime launcher/hardening, validates readiness and restores the old pointer on activation failure.
- One-time English model cache: `sudo bash deployment/ubuntu/prepare-milestone85-speech.sh` on Ubuntu (the agent stages and executes it through SSH).
- In-place tablet update: `adb -s G001KT0614320R44 install -r <verified-build14.apk>`. Keep package `org.astra.terminal`, existing signing identity, app data and Keystore.

For password dialogs the build wrapper accepts a private owned `ASTRA_SSH_CONTROL_PATH` and an executable `ASTRA_SUDO_ASKPASS`; compile `tools/ssh-askpass.m` with Cocoa. Passwords go only through private subprocess input, never command arguments, logs, files or chat. Without that optional setup the existing terminal authentication workflow still works. Do not change SSH keys or sudo policy.

For a backend code rollback, stop `astra-core`, use the root-owned `select_release` helper in `deployment/ubuntu/common.sh` to select the recorded prior release, and start/check the service. Preserve the current database unless a separately approved data restore is required. The existing `deployment/ubuntu/restore.sh` provides checked restoration from an explicit backup and creates a pre-restore backup; restoring old data can discard conversations recorded after that backup. There is no `rollback.sh` script. Android rollback is the saved signed/debuggable build13 with `adb install -r -d build/milestone8-android/astra-0.8.0-build13.apk`; never uninstall or clear data to downgrade. If the OS refuses an in-place downgrade, retain build14 and address the issue with a higher-version rollback build. Model cache additions can remain; no new server service was installed. Credential files, graphical boot and NAS backup settings are untouched.

## Acceptance ledger

Final installed versions, physical microphone results, service/identity checks and outstanding limitations will be recorded here after the live run.
