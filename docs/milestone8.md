# Milestone 8 — hybrid intelligence, voice and memory

The original handoff below describes the release candidate at milestone close. See
[the November 24 Ubuntu follow-up](milestone8-ubuntu.md) for the live host, runtime
provisioning, verification and rollback details.

This is a locally built, tested release candidate: Core 0.8 / Android 0.8.0, version code 13.
Nothing was deployed to Ubuntu or installed on the tablet. Existing credentials, Android package
`org.astra.terminal`, Keystore, terminal identities, deployment scripts, systemd unit and production
SQLite were not changed. The Android build cache has `ASTRA_AUTO_DEPLOY_CORE=OFF` intentionally.
**Do not use `tools/build-and-push` for local verification: it enables production deployment.**

## Audit and implementation

| Area | Existing implementation | Milestone 8 result |
|---|---|---|
| Routing | Local/OpenAI adapters; Hybrid and Cloud Preferred; character-count escalation | AUTO / LOCAL ONLY / GPT ONLY; deterministic actions first; configurable semantic complexity and contextual follow-ups; explicit bounded cloud-context permission; local capability escalation; bounded inference queues |
| Ollama | Local URL and installed-model validation | Reused `/api/tags` and `/api/chat`; CPU explicitly requested, 4 threads, 8192 context, non-thinking replies, bounded output and timeout; evaluated versioned Qwen3 instruction and 8B models |
| OpenAI | Server-only key; official Responses SDK; no automatic paid account access | Reused configurable approved models, `store=False`, bounded output, timeout and no implicit SDK retries; GPT ONLY does not silently fall back to local; HTTP contract/error tests, **no paid live API call** |
| Home Assistant | Real allowlisted lighting, confirmation from HA and scoped follow-up context | Deterministic common commands bypass inference; natural language retains validated model planning; more than 8 lights requires confirmation; explicit scene allowlist and single-use terminal-bound confirmation |
| Other tools | Native media controls, provider discovery; no AI orchestration | Core dispatches validated published source IDs and Observatory categories; terminal confirms actual playback/navigation before the final success reply; persistent timers and explicit preference saving |
| Memory | Authenticated per-terminal SQLite sessions and last 40 turns | Additive tables for metadata, action receipts, confirmations, facts and timers; conversation list/select/delete/search; explicit preference view/forget; last 10 turns / 6000 characters used as model context |
| STT | Real QAudioSource capture, PCM WAV validation, CPU int8 Faster Whisper, VAD and silence threshold | Preserved; media pauses before the microphone opens; cancellation cannot release an inference slot while its native thread is still working |
| TTS | Real CPU Kokoro/Piper, QMediaPlayer output and chunked synthesis | Sentence boundaries, interruption, stale reply rejection, audio-focus handling, accurate busy states; optional Python 3.12 Kokoro worker over a private Unix socket for Python 3.14 Core |
| Native UI | Existing framed AI console and Home widget | Retained design; saved-mode Send, route/tool feedback, confirmation controls, Memory browser, Stop/Retry, timer notices and compact AI available from the header without changing screens |

No model executes shell commands, arbitrary URLs or file operations. Tools use typed arguments,
entity/source allowlists and real service responses. Lighting reports confirmed, failed and unknown
per-device outcomes. Scene activation confirmation is distinct from individual scene-device verification.
Playback success means a real terminal playback-state acknowledgement, not a successful model response.

Action receipts are durable before effects begin. An interrupted action UUID returns `action_uncertain`
instead of repeating the effect or falling back to another provider. Clearing a conversation scrubs
receipt text but retains non-content UUID/fingerprint tombstones. Receipts are capped at 50,000 per
terminal; reaching that limit fails closed and needs administrator archival. Confirmation tokens expire
after 120 seconds and cannot be reused or used by another terminal. A crash after issuing a command can
leave an uncertain outcome; inspect the actual device and deliberately issue a new command if needed.

## Settings and privacy

AUTO sends ordinary conversation to local inference; configured advanced-reasoning patterns and
contextual follow-ups may select GPT. Deterministic tools remain local in every mode. GPT ONLY requires
both Core cloud enablement and terminal cloud permission. LOCAL ONLY prevents cloud requests, including
provider connection tests. Existing HYBRID and CLOUD_PREFERRED preferences remain accepted for older
terminals; save one of the three new modes in Settings when upgrading.

The terminal's **Allow automatic GPT routing** toggle is consent for normally sent text and transcribed
speech to be considered for GPT. It defaults off. **Include bounded conversation context in GPT requests**
is a separate opt-in, also off. Only bounded, previously cloud-approved turns are eligible; local-only
turns and saved preferences remain local. The sensitive-identifier filter is an additional guard, not
a general-purpose personal-data anonymizer. Full database contents are never uploaded as model context.
Facts are saved only after an explicit `Remember that ...` command, at most 64 per terminal. Secrets
and recognized sensitive identifiers are rejected as facts. History, facts, actions and timers remain
scoped to the authenticated terminal proof. Shared household history is **not enabled** in this release.

Example non-secret operator configuration (review manually; no environment file was edited):

```ini
ASTRA_AI_MODE=AUTO
ASTRA_OLLAMA_URL=http://127.0.0.1:11434
ASTRA_OLLAMA_MODEL=qwen3:4b-instruct-2507-q4_K_M
ASTRA_LOCAL_THREADS=4
ASTRA_LOCAL_CONCURRENCY=1
ASTRA_CLOUD_CONCURRENCY=3
ASTRA_AI_MAX_WAITING=12
ASTRA_AI_TIMEOUT=60
```

Keep existing `OPENAI_API_KEY`, approved `ASTRA_OPENAI_MODEL` / `ASTRA_OPENAI_MODELS` and pricing settings
on Core only. Select a model actually available to that API account; model catalog presence does not
establish account access or API credit. `ASTRA_CLOUD_ENABLED`, `ASTRA_LOCAL_FALLBACK` and
`ASTRA_CLOUD_ON_LOCAL_FAILURE` retain their operator-controlled roles. GPT ONLY remains strict.
Optional `ASTRA_COMPLEX_TASK_PATTERNS` is a JSON array of administrator-provided regex patterns.
Optional `HOME_ASSISTANT_SCENE_ALLOWLIST` is a comma-separated list of explicit `scene.*` IDs; empty
means no scene execution. Scene labels in the older Settings field never authorize a scene.

## CPU models and dependencies

Use the explicit **instruction** tag above, not the generic `qwen3:4b` alias. On this audit date that alias
resolved to Qwen3 4B Thinking 2507. The actual GGUF metadata and generated output exposed this mismatch;
its hidden/unfinished reasoning runs were rejected as assistant benchmarks. Do not treat `think:false`
as converting a thinking-only checkpoint into an instruction checkpoint.

No Ollama service was installed on Ubuntu. Its SSH port was unreachable during the read-only check.
When the operator chooses to prepare Ubuntu, follow the official [Ollama Linux instructions](https://docs.ollama.com/linux)
and keep Ollama bound to loopback. Then, **on Ubuntu**, download and check the selected model:

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama list
```

ASTRA requests CPU inference explicitly; no GPU drivers or ROCm assumptions are introduced.
The larger comparison model is `qwen3:8b-q4_K_M`. The 4B instruction model is the provisional default
recommendation for CPU responsiveness; Mini PC load/concurrency tests are required before final tuning.

Python 3.14 remains the existing `core` deployment profile. Kokoro 0.9.4 / Misaki 0.9.4 still declare
Python >=3.10,<3.13. Their version checks and the separate Python 3.12 voice profile are preserved.
No dependency check was bypassed. Faster Whisper remains usable in the Core profile. Piper remains
an alternative when its installed executable, voice models and configured voices are available.

For Kokoro with Python 3.14 Core, the optional worker requires a **separate Python 3.12 environment**
with `astra_core/requirements-kokoro.txt`, CPU PyTorch, `en_core_web_sm`, eSpeak and model weights.
The worker and Core must run under the same service account, with a dedicated socket parent directory
owned by that account and mode 0700. Start it manually from the reviewed source tree:

```bash
/path/to/python312-voice-venv/bin/python -m astra_core.voice_worker --socket /absolute/private/runtime/kokoro.sock
```

Core's non-secret `ASTRA_KOKORO_SOCKET=/absolute/private/runtime/kokoro.sock` selects this transport.
The worker has no TCP listener, API key, database or provider tools. Its private directory prevents
other accounts reaching the socket. It validates voice/text/rate, serializes native inference and
returns bounded WAV audio. No worker service or environment setting was installed automatically.
This optional path has been tested across real Python 3.14 / 3.12 processes on this Mac; Ubuntu process
supervision and existing systemd filesystem restrictions must be reviewed before enabling it there.
Do not point Core at a nonexistent or inaccessible worker and expect spoken replies to work.

## Verification and measured performance

See [the consolidated results](milestone8-results.json), `build/milestone8-*.log`, the JSON benchmark files and the final results below. The benchmark tools
use isolated test credentials, databases, model caches and loopback ports. No production keys are needed.

- Python 3.14.4: **121 passed**; Python 3.12: **121 passed**.
- Qt QML suite: **23 passed** including setup/cleanup (15 test methods across four cases).
- Native voice: **6 passed** including setup/cleanup (4 lifecycle tests).
- Terminal/CoreClient: **4 passed** including setup/cleanup (2 tests).
- Media: **6 passed** including setup/cleanup (4 tests); appearance persistence: **3 passed** (1 test).
- Mac and arm64 Android builds pass. Android package remains `org.astra.terminal`, version code 13.
- New tests cover classification, semantic routing, GPT ONLY, Local Only, bounded context privacy,
  capability escalation, real HA fixture outcomes, scenes, large-action confirmation, schema rejection,
  cross-terminal access, history restore/search/delete, durable deduplication, timers, capacity/timeouts,
  cancellation and actual native late-reply/cancel behavior.

Speech measurements, Apple M5 / 16 GiB / CPU / Python 3.12 / 4 threads, synthetic 4-second utterance:

| Measurement | Seconds |
|---|---:|
| Kokoro first synthesis including weight download | 21.860 |
| Kokoro warm synthesis | 0.348 |
| Faster Whisper base model load including download | 8.892 |
| First transcription after model load | 1.426 |
| Warm transcription | 0.496 |

Both offline dependency preflights passed on this Mac: Python 3.14.4 `core` and Python 3.12.16 `voice`.
These are metadata/native/CPU checks, not Linux validation. Their package versions are recorded in
`build/milestone8-core-preflight.json` and `build/milestone8-voice-preflight.json`.

Combined speech benchmark process peak RSS was 1,631,846,400 bytes. Whisper recognized
`ASDRA is ready, turn off the garage lights.`: the assistant name was imperfect; no claim of perfect
recognition or real Fire microphone/noise/Bluetooth testing is made. Cross-version Core-to-worker TTS
returned HTTP 200, WAV, 111,644 bytes in 3.728 seconds on its first request.

Authoritative model benchmark results are `build/milestone8-ollama/ollama-benchmark.json`; measurements
are from the **actual Ollama API**, with zero model VRAM verified, four CPU threads, one inference slot,
8192 context and a 96-token output ceiling. Earlier bundled llama-server experiments are diagnostic
artifacts and are not the final Ollama comparison. Neither model has been benchmarked on the Ryzen host.

| Actual Ollama CPU measurement | 4B instruction Q4_K_M | 8B Q4_K_M |
|---|---:|---:|
| First request model load, seconds | 2.790 | 5.117 |
| Cold first token, seconds | 2.980 | 5.648 |
| Cold two-sentence answer complete, seconds | 4.851 | 9.859 |
| Warm short recall first token, seconds | 0.206 | 0.469 |
| Warm short recall complete, seconds | 0.332 | 0.655 |
| Warm JSON classification complete, seconds | 0.865 | 1.723 |
| Two concurrent short answers, wall seconds | 3.617 | 6.625 |
| Peak sampled Ollama + runner RSS, GiB | 3.732 | 5.770 |
| Peak process-tree CPU percent (100% = one core) | 399.4 | 399.5 |

Both answered the small knowledge/recall checks and produced parseable action/target JSON; this is
not an accuracy benchmark over a broad dataset. Two simultaneous requests queued through one model
slot; the results do not establish acceptable whole-house load. Downloads are excluded from these
Ollama timings. This is sufficient to prefer the explicit 4B instruction checkpoint provisionally,
with final tuning reserved for the Ryzen host.

## Manual deployment — run these on the Mac

The prepared backend archive contains allowlisted runtime source and the existing deployment scripts,
with no environment files, credentials, model weights or SQLite databases. Deployment remains an
explicit manual action. Finish operator model/speech configuration review before claiming full voice readiness.

1. Upload the prepared archive from **Mac Terminal**:

```sh
scp /Users/sheavanlaningham/Astra/build/milestone8-ubuntu/astra-milestone8-source.tar.gz dadmin@192.168.68.85:/home/dadmin/
```

2. Still in **Mac Terminal**, run this command. It connects to Ubuntu and runs the Ubuntu commands there:

```sh
ssh -t dadmin@192.168.68.85 '
set -eu
mkdir -p "$HOME/astra-milestone8-source"
tar -xzf "$HOME/astra-milestone8-source.tar.gz" -C "$HOME/astra-milestone8-source"
cd "$HOME/astra-milestone8-source"
readlink -f /opt/astra/current > "$HOME/astra-pre-milestone8-release"
sudo env ASTRA_DEPLOY_PROFILE=core bash deployment/ubuntu/deploy.sh "$PWD"
sudo bash deployment/ubuntu/healthcheck.sh --config
sudo bash deployment/ubuntu/healthcheck.sh --dependencies
sudo bash deployment/ubuntu/healthcheck.sh
curl --fail --show-error http://127.0.0.1:8765/version
'
```

The expected version is `0.8`. The existing release deployer stages a separate venv, preflights
native dependencies, stops writes, takes a DB backup, switches the release and checks health. Failed
activation restores the previous release. No archive contains or replaces production SQLite.
Keep the pre-update backup; this milestone adds tables rather than rewriting existing records.

### Manual release rollback — run on Ubuntu

```bash
set -eu
prior=$(cat "$HOME/astra-pre-milestone8-release")
test -x "$prior/.venv/bin/python"
sudo systemctl stop astra-core
sudo ln -s "$prior" /opt/astra/.milestone8-rollback
sudo mv -Tf /opt/astra/.milestone8-rollback /opt/astra/current
sudo systemctl reset-failed astra-core
sudo systemctl start astra-core
sudo bash "$HOME/astra-milestone8-source/deployment/ubuntu/healthcheck.sh"
```

Do not restore a database merely to roll back code. The old application can ignore additive tables;
restoring an older DB would discard new conversations. A DB restore is a separate, deliberate recovery
operation using the existing documented backup/restore workflow.

### Update the tablet in place — Mac Terminal, after backend checks

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" -s G001KT0614320R44 install -r /Users/sheavanlaningham/Astra/build/milestone8-android/astra-0.8.0-build13.apk
```

Use `-r`; do not uninstall, clear app data, change the package ID or use an unrelated signing key.
If ADB reports the device unavailable, check `adb devices -l` and reconnect the existing USB connection;
no Fire security settings were changed by this work.

### Rebuild locally without deployment — Mac Terminal

```sh
cd /Users/sheavanlaningham/Astra
export PATH="$HOME/Qt/Tools/CMake/CMake.app/Contents/bin:$HOME/Qt/Tools/Ninja:$PATH"
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export GRADLE_USER_HOME="$PWD/build/milestone1-android/gradle-home"
cmake -S . -B build/milestone1-android -DASTRA_AUTO_DEPLOY_CORE=OFF '-DQT_QML_IMPORT_SCANNER_EXTRA_ARGS=-exclude;build'
cmake --build build/milestone1-android --target apk -j4
```

The rebuild output is `build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk`.
The milestone copy above is an immutable delivery artifact, not an automatically refreshed path.

## Manual acceptance plan and remaining limits

1. In-place APK update: confirm the saved Core URL, Keystore authentication and terminal ID survive.
   Force-close, reopen and reboot; history should return without a token prompt. Offline startup should
   retain credentials, report connectivity accurately and reconnect without creating a new terminal.
2. Local Only: ask a knowledge question and a complex debugging question; verify no OpenAI request.
   Disable Ollama and verify an honest error. AUTO with cloud permission: complex troubleshooting
   should show GPT, basic conversation local. GPT ONLY with missing permission must fail explicitly.
3. Turn off a known allowlisted room, then `Actually, turn them back on.` Compare HA's actual states.
   Try an unapproved entity and invalid scene; no action. Confirm a scene and >8-light change; reject
   and expire confirmations too. Disconnect during an action; retry must not repeat an uncertain effect.
4. Show Earth imagery and play a published radio/video source. Confirm provider metadata and actual
   terminal state. Disconnect the provider or tablet and verify failed/expired results, not fake playback.
5. Text, then PTT: silence, normal speech, background noise, permission denial/revocation, background
   during recording, input unplug. Verify microphone release and no audio retention. Check spoken
   follow-ups, changing speech speed/voice, Bluetooth, focus loss, Stop and interruption while speaking.
6. Save an explicit preference, restart Core, search history, select an older conversation, delete it,
   forget the preference, and try from another terminal. Local-only saved facts must not appear in GPT
   requests. Open compact AI over Audio and close it; the previous page and conversation remain intact.
7. Create a short timer, force-close, reopen after its due time and acknowledge it. **Timer notifications
   are foreground-only**; no Android alarm/background delivery or always-listening wake word is claimed.
8. On the Ryzen Mini PC measure cold/warm Ollama, actual microphone STT/TTS and two terminals together.
   Tune timeout/threads only from those results. This Mac benchmark is not an estimate of Mini PC latency.

Plex, cameras, Xbox, handoff, weather and uninstalled Music Assistant are reported unavailable rather
than emulated. Native media tools operate the existing published sources; they do not invent music
search or playback. Household-shared memory, wake words, background reminders and provider-wide
speech streaming remain future work. Sentence-level synthesis still waits for the full text reply.
A real Ollama seven-turn Core integration also passed: deterministic lighting and follow-up, black-hole
question and elaboration, model-selected lighting, model-selected oven timer, and local health/status.
HA was simulated in that check; all model replies and plans were real. The first real timer run caught
a missing-required-fields schema defect; the corrected required-field schema and regression now pass.

Real OpenAI account access, live production HA actions, Ubuntu service startup/supervision and Fire
microphone/audio-focus/Bluetooth behavior remain unverified until the operator performs these checks.

## Modified files

- `astra_core/routing.py`, `intelligence.py`, `providers.py`, `assistant_tools.py`, `prompts/astra-v1.txt`:
  routing, bounded model adapters and validated deterministic/model-selected tools.
- `astra_core/memory.py`, `memory_schema.py`, `memory_ext.py`, `conversation.py`: additive storage,
  scoped memory/actions/timers API and durable deduplication.
- `astra_core/home/client.py`, `home/lighting.py`, `home/tools.py`: scene allowlist, activation feedback,
  shared lighting execution and confirmation guard.
- `astra_core/api.py`, `config.py`, `engines.py`, `voice_worker.py`: cancellation-safe speech gates and
  optional private cross-version Kokoro transport.
- `voice/CoreClient.h/.cpp`, `voice/VoiceController.h/.cpp`, `media/MediaController.h/.cpp`:
  authenticated memory/timer/actions calls, native acknowledgement, speech cancellation and focus.
- `Main.qml`, `components/ConsoleHeader.qml`, `screens/VoiceScreen.qml`, `screens/AiSettings.qml`,
  `screens/MediaScreen.qml`, `widgets/AiWidget.qml`, `CMakeLists.txt`: native assistant controls,
  compact interaction, category dispatch and version 13.
- `tests/test_assistant.py`, `tests/test_intelligence.py`, `tests/qml/VoiceController.qml`,
  `tests/qml/tst_assistant.qml`, `tests/voice/CMakeLists.txt`, `tests/voice/VoiceTest.cpp`: new and updated regressions.
- `tools/benchmark-local-model.py`, `tools/benchmark-ollama.py`, `tools/benchmark-speech.py`:
  reproducible local benchmark helpers; no production credentials.
- This document, `docs/milestone8-results.json` and the root README: handoff, test scope, manual deployment/update/rollback.

Primary references: [Ollama tags](https://ollama.com/library/qwen3/tags),
[Ollama chat API](https://docs.ollama.com/api/chat),
[Qwen3 model documentation](https://huggingface.co/Qwen/Qwen3-4B),
[OpenAI Responses API](https://developers.openai.com/api/reference/responses/overview).
