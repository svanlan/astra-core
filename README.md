# ASTRA

## Build and push to Ubuntu

Run `/Users/sheavanlaningham/Astra/tools/build-and-push` in **Mac Terminal**.
It builds the Android APK and automatically deploys the matching backend to
`dadmin@192.168.68.85`, with the existing preflight, backup and rollback checks.
Enter your password if prompted; there is no need to switch terminals or run scp.
Tablet installation stays manual. See [the one-command workflow](docs/build-and-push.md).

ASTRA is a native Qt 6.12 terminal. Milestone 3 adds an independent speech service, ASTRA Core, and connects the Voice screen to it. Milestone 4 adds conversational AI and SQLite memory. Each terminal has a persistent UUID and an independently generated credential, a configurable name, and a Command, Media, Lighting, or Bedside profile. Core authenticates the terminal before returning its conversations or preferences.

## Start ASTRA Core on macOS

From the project root, use Python 3.11. The Python bundled with macOS may be older. With [uv](https://docs.astral.sh/uv/) installed:

```sh
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r astra_core/requirements-kokoro.txt
python -m spacy download en_core_web_sm
python -m astra_core
```

If using Python.org Python 3.11, create the environment with `python3.11 -m venv .venv` and use `python -m pip install` in place of `uv pip install`. For a uv environment, keep `uv` on the shell path when running the spaCy installer. Kokoro's English voices use the spaCy model and the eSpeak NG loader. Start with the Python version and dependencies above on other hosts. Check wheel availability and CPU performance on the specific NAS or Linux host before deploying.

Core defaults to `http://localhost:8765`. Speech engines load lazily, so the first speech turn can take longer than subsequent turns. A healthy server can still have missing or unavailable models. By default, the first non-silent STT request downloads the multilingual Faster Whisper `base` model. The first TTS request downloads the Kokoro model and selected voice weights. An operator can predownload both:

```sh
python - <<'PY'
from faster_whisper import WhisperModel
from astra_core.config import Config
from astra_core.engines import Kokoro

config = Config.from_env()
WhisperModel(config.whisper_model, device=config.whisper_device,
             compute_type=config.whisper_compute_type)
if config.tts_engine == "kokoro":
    Kokoro(config).synthesize("ASTRA online.", config.default_voice, 1.0)
PY
```

Use the same `HF_HOME` when warming models and starting Core if choosing a custom cache directory. Once the configured weights and voices are cached, `HF_HUB_OFFLINE=1` disables Hugging Face network access. Model inference runs on the Core host. Core does not write incoming recordings to disk or log speech content. With memory enabled, conversation text and metadata are stored in the Core database. Audio clips are not stored.

### Configuration

| Environment variable | Default or use |
| --- | --- |
| `ASTRA_HOST`, `ASTRA_PORT` | `localhost`, `8765` |
| `ASTRA_API_KEY` | Optional for loopback. Required by the launcher for a LAN bind. |
| `ASTRA_WHISPER_MODEL` | `base`. A Faster Whisper model name or local CTranslate2 model directory. Use `tiny` on slower hosts. |
| `ASTRA_WHISPER_DEVICE`, `ASTRA_WHISPER_COMPUTE_TYPE` | `cpu`, `int8`. Set both explicitly when choosing a different accelerator. |
| `ASTRA_TTS_ENGINE` | `kokoro` or `piper`. |
| `ASTRA_KOKORO_REPO`, `ASTRA_KOKORO_VOICES` | `hexgrad/Kokoro-82M` and a comma-separated list of model voice IDs. |
| `ASTRA_DEFAULT_VOICE` | First configured voice unless overridden. |
| `ASTRA_PIPER_COMMAND`, `ASTRA_PIPER_MODELS` | Piper executable and a JSON object mapping voice IDs to local ONNX model paths. Keep each voice's companion JSON beside its model. |

If Kokoro dependencies are unavailable on the target host, install `astra_core/requirements.txt` and a compatible [Piper](https://github.com/OHF-Voice/piper1-gpl) release or `piper-tts` package. Use compatible Piper voice files and set `ASTRA_TTS_ENGINE=piper` and `ASTRA_PIPER_MODELS`. For example, set the latter to `{"astras_voice":"./models/en_US-lessac-medium.onnx"}`. Set `ASTRA_PIPER_COMMAND` if the executable is outside the service's PATH. This is an optional alternative to the Kokoro path verified on macOS.

### Connect a terminal

1. Build or run the Qt app. It uses Qt Quick, Multimedia, and Network from the Qt 6.12 kit. For macOS, configure with the kit's `qt-cmake -S . -B build/macos`, then run `cmake --build build/macos`. For Android use the ARM64 kit's `qt-cmake`, Android SDK, and NDK, then build the `apk` target.
2. Open **Settings**. Under **ASTRA Core and Terminal**, enter the Core base URL, give the terminal a name, select a profile, and click **Save and connect**. The Mac can use `http://localhost:8765` when Core runs on the same Mac. A tablet needs the Core host's private LAN address or hostname.
3. For a new LAN installation, configure a Core API key and enter it in the Qt app's **API token** field. On Android, the existing Keystore-backed store restores credentials on launch; ordinary app updates preserve them. For an existing installation, reuse its saved connection without changing its key. See [Android authentication](docs/android-authentication.md). Keep the service on the private network and restrict the port with the host firewall. A bearer token and audio travel in cleartext over HTTP. Use HTTPS via a trusted local reverse proxy when the network isn't trusted. Keep the Core port off the public internet.
4. In **Voice Assistant**, choose a response voice, press **Push to talk**, and say “Hello, ASTRA.” Press **Stop recording**. The transcript and response appear in session history. The reply plays through the output selected in **Voice settings**. The configured conversational model generates the reply. See the Ollama setup below before trying voice or text.

### Verify or troubleshoot

- `curl http://localhost:8765/health` checks that the service is reachable. `GET /version` reports the service and API versions. If the Qt app can't register, verify the base URL, port, host binding, and token. On a tablet, check the host firewall and Wi-Fi client isolation.
- Verify STT with `curl -H 'Content-Type: audio/wav' --data-binary @mic.wav http://localhost:8765/v1/stt`. The input must be mono or stereo signed 16-bit PCM WAV, 8–96 kHz, at most 60 seconds and 12 MiB. A quiet clip can return `no_speech`. A valid transcript returns `status`, `text`, and `language`.
- Verify TTS with `curl -H 'Content-Type: application/json' --data '{"text":"ASTRA online."}' http://localhost:8765/v1/tts -o astra.wav`. Play with `afplay astra.wav` on macOS. The endpoint also accepts `voice` and `speed` (0.65–1.5). `GET /v1/voices` lists configured voices. Append `-H "Authorization: Bearer $ASTRA_API_KEY"` to protected endpoint requests when authentication is enabled.
- If the server starts but returns an engine error, check that the configured models and voice files are installed, that the cache is readable, and that the Python or Piper process has enough memory. Warm the models before retrying on slower hardware. The terminal times out after 120 seconds for recognition and 90 seconds for synthesis. Canceling discards the result at the terminal. A worker already running inference may finish its current request.
- If the audio meter is flat, check microphone permission and the input selector. If the transcript and response appear but no sound plays, check the selected output, volume, and system audio routing.
- Run the API tests with `uv pip install -r astra_core/requirements-test.txt` and `python -m pytest -q`. Tests use explicit engine doubles for API contract checks and exercise the real silence path without downloading weights.

Terminal registration uses `POST /v1/terminals` with `id`, `name`, and `profile`. Terminal routes use bearer authentication when configured. API errors have the form `{"error":{"code":"…","message":"…"}}`.

## Milestone 4 conversational AI

ASTRA Terminal owns the UI, microphone, and playback. Core manages recognition and synthesis,
conversation history, routing, and model integrations. The [versioned ASTRA system prompt](astra_core/prompts/astra-v1.txt)
is shared by both providers. The adapter interface passes instructions and messages and returns text
and provider metadata. No tools, device controls, browsing, or shell execution are exposed to models.

### Set up Ollama

Install [Ollama](https://ollama.com/download) on the Mac or the machine that will run local inference.
Before selecting a model on the gaming PC, check GPU and free VRAM with `nvidia-smi`. On a Mac,
check unified memory in **About This Mac**. Compare available memory with the quantized model size
in the [Ollama model library](https://ollama.com/library) and leave room for the model's context
and other programs. On the development Mac, `qwen2.5:0.5b-instruct` is a 398 MB smoke-test model.
Choose a more capable model only after checking hardware and trying a few representative questions.
Core never pulls Ollama models automatically.

To try the small model on the Mac, run these in separate shells:

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

```sh
ollama pull qwen2.5:0.5b-instruct
export ASTRA_OLLAMA_MODEL=qwen2.5:0.5b-instruct
export ASTRA_AI_MODE=LOCAL_ONLY
source .venv/bin/activate
python -m astra_core
```

If the Ollama desktop app already owns the port, configure its local-only mode or quit the app before
starting the CLI server. Keep Ollama on loopback when colocated with Core. For a separate AI host,
bind it to a private interface, firewall it so only Core can reach it, and set `ASTRA_OLLAMA_URL`
on Core. Core accepts loopback or private IP base URLs, does not follow redirects, and does not use
system HTTP proxies for Ollama. Disable Ollama cloud features on that host and install a local model.
Never expose Ollama publicly.

### Configure OpenAI and routing

Copy [.env.example](.env.example) to a private local file if desired. Source it explicitly from the
shell and export its variables. Keep real secrets in a private secret store or a local ignored file.
If using a file, restrict it with `chmod 600`. Core reads environment variables at launch. For OpenAI
set `ASTRA_CLOUD_ENABLED=1`, `ASTRA_OPENAI_MODEL` to a Responses-compatible model available to the
account, and `OPENAI_API_KEY` on the Core host. OpenAI is the cloud adapter included in this milestone.
Provider addresses and model configuration are operator settings on Core. The terminal shows them
and can test them without exposing keys or changing server endpoints. Optionally set
`ASTRA_OPENAI_MODELS` to a comma-separated allowlist of additional cloud models. Terminals can
choose among those models and the default.
[OpenAI Responses documentation](https://developers.openai.com/api/reference/python/resources/responses/methods/create)

In **Settings → AI Settings**, choose the terminal mode, whether to offer cloud use, and whether
to keep conversation history on Core. Click **Save AI preferences**, then use **Test local AI**
or **Test cloud AI**. The cloud connection test checks access to the configured model without
sending conversation text.

| Mode | Policy |
| --- | --- |
| Local Only | Always uses Ollama. A local failure is shown immediately. |
| Hybrid (default) | Uses Ollama for ordinary turns. An explicitly approved typed message at or above `ASTRA_COMPLEXITY_CHARS` goes to OpenAI when configured and enabled at both Core and the terminal. Optional `ASTRA_CLOUD_ON_LOCAL_FAILURE=1` permits escalation after a retryable local failure on a turn that already has cloud approval. |
| Cloud Preferred | Prefers OpenAI on explicitly approved typed turns. Other turns use Ollama. Retryable cloud failures fall back to Ollama when `ASTRA_LOCAL_FALLBACK=1`. |

Use **Send locally** or Return to keep text local. **Send with cloud allowed** asks before sending
the current typed message. It permits the route above. Microphone audio and transcriptions, historical
local context, device details, and saved preferences are excluded from the cloud path. Core screens
the approved message for common secret and private-network patterns, but that filter cannot identify
every kind of private information. Give cloud consent only for text you intend to share.
Core uses OpenAI's `store=false` setting. If the operator supplies the two per-million token rates
shown in the example environment, the terminal can show an estimate for an exact model match.
Actual billing may differ.

### Try text, voice, and memory

1. Open the terminal's **Settings**, set its Core address and optional LAN API token, and select
   **Save and connect**. The terminal generates its own persistent credential. Keep the client settings
   and Core database private, particularly when using a shared bearer token on a LAN.
2. In **Voice Assistant**, type “My cat is named Birch.” Send locally, then ask “What is my cat called?”
   Look under **Conversation** for the answer and its provider/model label. Typed replies can be played
   with **Play response**. Spoken turns automatically synthesize the response.
3. Press **Push to talk**, ask a question, then select **Stop recording**. ASTRA transcribes, generates a
   reply, and plays it with the selected voice. Selecting **Cancel response** aborts the client request
   or stops playback. Canceling can close the provider request, but cannot undo an already completed
   provider call. **Retry failed request** uses the same ID for a conversation retry.
4. **Start new conversation** creates a fresh context. **Clear history** deletes conversations for this
   terminal, including archived sessions. **Clear preferences** removes the separate Core preferences.
   When persistent memory is off, an in-process session still supports follow-up questions until Core
   restarts. Previously saved history stays on disk until explicitly cleared.
   
SQLite stores timestamps, roles, and model metadata. Only a bounded slice of the current terminal's
active conversation is used for local context. Turn IDs deduplicate successful retries. Keep one Core
worker per database for now. If the terminal loses its generated credential, it cannot reclaim that ID
through the public API. Restore both client settings and database from a trusted backup to retain access.
The database is not encrypted by ASTRA. Use encrypted storage and restrict backups as appropriate.
Named scenes in preferences are labels only. Integrations and cross-terminal sharing are not enabled.

Run `python -m pytest -q` for backend tests. They use HTTP mocks for OpenAI and do not need a paid key.
If Ollama is unreachable, check the bind address and Core firewall route; if the model is missing,
check `ollama list` and the exact tag. For cloud key, network, rate limit, model, or timeout errors,
read the terminal's error and check Core environment settings. Set `ASTRA_AI_TIMEOUT` from 1 to 120
seconds per provider. For storage errors, check database directory permissions and available space.
For speech failures, use the separate STT/TTS checks above.

Ollama API references: [chat](https://docs.ollama.com/api/chat), [installed models](https://docs.ollama.com/api/tags).

## Milestone 5 Home Assistant lighting

The native Lighting screen and the existing voice conversation pipeline both use the same lighting
service in ASTRA Core. Core holds the Home Assistant token, joins its REST states with its WebSocket
area, device, and entity registries, and sends only `light.turn_on` or `light.turn_off`. Home Assistant
and the existing MQTT integration handle communication with Govee2MQTT and the device. The tablet
sends commands only to Core.

### Configure Core and authorize devices

1. Install the current backend requirements in your existing Core environment with
   `python -m pip install -r astra_core/requirements-kokoro.txt` or use
   `uv pip install -r astra_core/requirements-kokoro.txt`.
2. Use the settings below in Core's launch environment. Keep your existing access token in a secret
   store or in an ignored `.env` that only your user can read (`chmod 600 .env`). Enter the existing
   token locally as `HOME_ASSISTANT_TOKEN`. If you use a shell-compatible `.env`, load and export it
   with `set -a; source .env; set +a` before starting Core. Keep the separate `ASTRA_API_KEY` for LAN
   terminal authentication. Enter only that Core API token in ASTRA Settings.
3. In Home Assistant, locate the current MQTT light in **Settings → Devices & services → Entities**.
   Verify its `light.*` ID and check its area on the entity or device. Use the active MQTT entity,
   especially where old Govee entities still exist. Start with a single test entity ID. Obtain area
   IDs from the Home Assistant area registry if you later want to authorize an entire area.
4. Restart Core with `python -m astra_core`. Connect the terminal to Core and open **Lighting**.

| Variable | Purpose |
| --- | --- |
| `HOME_ASSISTANT_ENABLED` | Defaults to `false`. Set to `true` to enable the integration. |
| `HOME_ASSISTANT_URL` | Home Assistant's private IP or loopback base URL, including the port. Use HTTP or HTTPS with a valid certificate. |
| `HOME_ASSISTANT_TOKEN` | Existing long-lived access token, set only in the Core environment. |
| `HOME_ASSISTANT_TIMEOUT_SECONDS` | Upstream timeout and service dispatch budget. Defaults to 10. |
| `HOME_ASSISTANT_CONFIRM_SECONDS` | Post-command observation window. Defaults to 5. |
| `HOME_ASSISTANT_LIGHT_ALLOWLIST` | Comma-separated exact entity IDs. Example placeholder `light.example_test_bulb`. |
| `HOME_ASSISTANT_AREA_ALLOWLIST` | Comma-separated exact area IDs. Authorizes active light entities in those areas. |
| `HOME_ASSISTANT_LIGHT_DENYLIST` | Comma-separated entity IDs to exclude, including from allowed rooms or zones. |
| `HOME_ASSISTANT_SHOW_UNAVAILABLE` | Defaults to `false`. Set to `true` to display permitted unavailable lights with disabled controls. |
| `HOME_ASSISTANT_ALIASES` | JSON object mapping a phrase to a light ID or `area:area_id`. |
| `HOME_ASSISTANT_ZONES` | JSON object mapping a phrase to an array of light IDs and `area:area_id` entries. |

An empty allowlist grants access to zero lights. Aliases and zones reference only lights already
permitted. Entity area assignments take precedence over the parent device area. Core filters disabled,
hidden, missing-parent, and Home Assistant light-group entries. Configure groups through ASTRA's
allowlisted areas or zones instead. If registry access fails, check that the Home Assistant account
can discover areas, devices, and entities.

### State, commands, and voice

- The Lighting screen polls Core while open. Core listens to authenticated Home Assistant state
  events, reconnects with bounded backoff, and reconciles with REST snapshots. Registry changes can
  take up to roughly 90 seconds to appear. The REST reads observe Home Assistant's state cache.
- The dashboard and read-only inventory routes are `GET /v1/home`, `/v1/home/areas`,
  `/v1/home/lights`, and `/v1/home/lights/{entity_id}`. Control is `POST /v1/home/control` with a
  UUID `request_id`, one of `entities`, `area`, or `all_lights`, optional `exclude`, and a
  `change` object. Use the Core bearer token where configured and the registered terminal's
  `X-Astra-Terminal` and `X-Astra-Terminal-Secret` headers. Example change objects are
  `{"action":"brightness","brightness":25}`, `{"action":"color","rgb":[0,0,255]}`,
  `{"action":"color","hs":[240,100]}`, and `{"action":"temperature","kelvin":3500}`.
- Zero brightness turns a light off. Natural white-tone presets use 2700–6500 K and clamp to
  the bulb's advertised range. An explicit Kelvin value outside that range is rejected. The native
  screen offers color and white-tone presets. The API accepts explicit RGB, HS, and Kelvin.
- A successful service call is tracked separately from an observed state. A batch can contain
  confirmed, unconfirmed, failed, or unknown per-light outcomes. A timeout can occur after Home
  Assistant received a command. Check state before retrying. Home Assistant may report optimistic
  integration state, so physical verification remains part of hardware testing.
- The existing Ollama and OpenAI adapters can produce a structured lighting intent. Core
  validates the entire intent, resolves names and exclusions against permitted lights, and composes
  the reply from the service results. A relative follow-up such as “make them brighter” uses the
  preceding lighting targets in that conversation. Cloud behavior keeps Milestone 4's consent rules.
  The current approved typed text and schema can go to the provider. Device inventory, results,
  credentials, and previous lighting targets stay on Core. Only Home Assistant's reporting is
  reflected in a tool reply. Speech still uses Whisper and Kokoro.

### Controlled verification on real hardware

Repeat the following in the macOS build and the Fire HD 10 ARM64 build. Keep the allowlist at one
user-authorized H6008 until the single-light checks pass.

1. Open **Lighting** without touching a command. Verify the connection, the entity, its assigned
   room, availability, and the reported state against Home Assistant. Change the test light from
   Home Assistant and watch for the terminal to update without a manual refresh.
2. With the test light in view, use its individual switch on and off, move brightness to 25%,
   select Blue, then try Warm white if the bulb advertises temperature support. Compare ASTRA,
   Home Assistant, and the physical light. Confirm an unavailable light gives no success indication.
3. With the same one-light allowlist, say “turn on [test light name]” through **Voice Assistant**.
   Check the transcript, the physical state, and the Kokoro result. Try “make it brighter” to check
   conversation scope. Use a unique name if ASTRA asks for clarification.
4. Expand the allowlist to two approved room lights and try room power, brightness, and an
   exclusion. Confirm each expected device changed and all excluded devices retained their state.

Run the automated backend checks with `python -m compileall -q astra_core tests` and
`python -m pytest -q`. Automated Home Assistant tests use simulated endpoints.
The scoped transport and normalized capability models can be reused for future integrations with
separate operation schemas, authorization rules, and result verification.

[Home Assistant REST API](https://developers.home-assistant.io/docs/api/rest/) ·
[Home Assistant WebSocket API](https://developers.home-assistant.io/docs/api/websocket/) ·
[Home Assistant light capabilities](https://www.home-assistant.io/integrations/light/)

## Milestone 5.5 Ubuntu deployment

The [Ubuntu installation and migration runbook](deployment/ubuntu/README.md) covers preparing the
permanent host, systemd, private configuration, SQLite backup and restore, Fire tablet cutover, and
rollback. `GET /health` remains the liveness endpoint. `GET /ready` checks SQLite write readiness.
Android APK build 7 securely retains its Core bearer token per server in the existing Android
Keystore store. Build 5 kept authentication only for its current session. See the
[Android authentication runbook](docs/android-authentication.md) for in-place installation,
saved-authentication status, error recovery, automated checks, and the manual persistence test plan.

The Ubuntu deployment scripts validate Ubuntu 24.04/Python 3.12 and Ubuntu 26.04/Python 3.14 on
x86-64, including Desktop installations. Python 3.14 currently uses the explicit Core profile.
Kokoro and Misaki 0.9.4 require Python below 3.13, so the full voice profile remains on Python 3.12.
See the [compatibility evidence and limitations](deployment/ubuntu/COMPATIBILITY.md) before preparing a release.

## Milestone 6 — Native Observatory

Media now browses real EPIC, NOAA GOES, GIBS, Webb/Hubble released imagery, and NASA
Image and Video Library records through authenticated ASTRA Core routes. The native
Qt gallery includes source/category selection, favorites, credits, honest observation
and release labels, offline caches, a fullscreen zoom/pan viewer and published image
sequences. Space Telescope Live metadata is explicitly pending a supported public feed.

See the [observatory runbook](docs/observatory.md) for provider dependencies, validation,
changed files, exact manual Ubuntu release deployment commands and the Android build 8
in-place update. Backend and tablet deployment are intentionally manual.

## Milestone 7 — Observatory playback and Space Radio

ASTRA 0.7 / Android build 9 adds authorized in-app ISS and Radio JOVE embedded
players, NOAA satellite loops, authentic radio recordings, and a shared native
media controller with a persistent dock, queue, favorites and decoded-audio spectrum.
The Milestone 6 image gallery remains available. Music Assistant is not installed;
YouTube Music playback is unproven and its search UI remains disabled.

See [media playback and deployment](docs/media.md) for verified Fire tablet playback,
provider outages, remaining acceptance tests, architecture and exact manual backend
and APK update commands. No production backend or production tablet app was deployed.


## Milestone 7.5 — visual evolution

ASTRA 0.7.5 / Android build 10 introduces the graphite, amber and cyan design system,
modular command deck, shared navigation history, responsive screen refresh, and saved
appearance/accessibility preferences. Cinema and Cameras show honest pending states.
See [visual tokens, validation and one-command tablet installation](docs/visual-system.md).
This visual milestone requires no backend changes.

Build 11 replaces the initial visual pass with the [reference-based compact layout](docs/reference-layout.md).

[Build 12](docs/build12-ui.md) replaces the flat controls with the reference-derived native console surfaces and bundled typography.

## Milestone 8 release candidate

Core 0.8 / Android 0.8.0 build 13 adds hybrid AI routing, validated local tools, scoped memory management,
interruption controls and compact native AI. See [Milestone 8](docs/milestone8.md) for the audit, tests,
measured CPU benchmarks, remaining hardware checks and exact manual deploy/update/rollback commands.
Production deployment is disabled for this milestone’s local builds. Existing secrets and app identity are preserved.
