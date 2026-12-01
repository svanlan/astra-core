# Milestone 8 Ubuntu completion — November 24, 2026

The live ASTRA host is **192.168.68.85**. The address `192.168.86.85` was transposed;
`192.168.68.84` was the previous deployment destination. The build wrapper, CMake
default and current operator documentation now use `.85`.

Ubuntu provisioning completed successfully. Core, Ollama and the private Kokoro
worker are active and enabled at boot. The existing Core environment file passed
the installer's unchanged-content check, and a verified pre-activation database
backup is retained at `/var/lib/astra/backups/astra-20261124T205623634883Z.sqlite3`.
See [the measured results](milestone8-ubuntu-results.json).

After the user's explicit approval, build 13 was installed in place and launched.
The terminal identity and saved Core address were preserved. The app process is
running with no detected fatal/QML startup errors, and Core has TCP connections
from the tablet's verified address. No app data was cleared. This confirms startup
and transport connectivity; it does not replace physical microphone/audio testing.

## Verified starting state

Core 0.8 was already running when this follow-up began. All 29 runtime source files
matched the Milestone 8 delivery. Health and readiness passed. Home Assistant was
reachable at its existing configured address. No backend redeployment was needed.

Ollama was absent and no local model was configured. Core uses Python 3.14.4;
Kokoro/Misaki require a separate compatible Python. OpenAI cloud processing is disabled,
with no API key or approved model configured. This follow-up does not add credentials
or enable paid cloud use.

Before the authorized upgrade, the connected Fire tablet had ASTRA 0.7.5, version
code 12. The 0.8.0/version 13 APK had the same signing certificate, verified before
installation. Future tablet installations remain manual unless requested explicitly.

## Explicit provisioning

`deployment/ubuntu/setup-milestone8.sh` is an explicit administrative operation. APK
builds and routine Core deployments never invoke it. It prepares official Ollama
binaries with a published SHA256, an isolated Python 3.12 runtime, CPU PyTorch and the
existing voice requirements. It does not replace Ubuntu's Python or install GPU drivers.

The reviewed helpers are in `deployment/ubuntu/milestone8/`. To stage the operation
from the Mac, using an authenticated SSH session:

```sh
ssh dadmin@192.168.68.85 'mkdir -p /home/dadmin/astra-m8-followup'
scp deployment/ubuntu/common.sh deployment/ubuntu/healthcheck.sh deployment/ubuntu/setup-milestone8.sh deployment/ubuntu/milestone8/download-ollama.py deployment/ubuntu/milestone8/probe.py tools/benchmark-ollama.py tools/benchmark-speech.py dadmin@192.168.68.85:/home/dadmin/astra-m8-followup/
ssh -t dadmin@192.168.68.85 'sudo bash /home/dadmin/astra-m8-followup/setup-milestone8.sh /home/dadmin/astra-m8-followup'
```

Run from the repository root. SSH and sudo passwords are entered directly in Terminal;
no password is stored. Setup logs are at `/var/log/astra-milestone8/setup.log`.

Preparation keeps the current Core running. It downloads and benchmarks the explicit
`qwen3:4b-instruct-2507-q4_K_M` and `qwen3:8b-q4_K_M` models with CPU inference,
four threads, one model slot and an 8192-token context. Ollama binds only to loopback,
with its cloud features disabled. Its dedicated account and model state do not have
access to ASTRA credentials or SQLite.

The Kokoro service runs as the existing `astra` account, accepts only a private Unix
socket at `/run/astra-kokoro/kokoro.sock`, and uses preloaded voice assets with offline
model loading. Its service has no Core environment file or API key. The three default
voices are prepared before its network access is restricted.

Core's existing unit file is preserved. A service drop-in invokes a root-owned
`/opt/astra/runtime/with-ai-voice` launcher, which supplies only model, socket, timeout
and concurrency settings. Existing environment files remain unchanged. The current
administrative `common.sh` uses the same launcher for configuration checks, health
checks and subsequent checked deployments. It rejects symlinked or non-root-owned
launchers. Existing cloud permissions and terminal preferences remain in effect.

Core is stopped only for the existing verified SQLite backup and activation. Failed
activation removes the new launcher/drop-in and starts the previous Core configuration;
it does not restore an older database or discard conversations. Installed packages,
prepared models and new auxiliary services may remain available for diagnosis after
a failed setup. Inspect the log before retrying a partially installed service.

## Validation and remaining acceptance

The local follow-up regression run passed 81 AI, speech API, deployment and wrapper
tests, including checks that administrative commands use the same protected launcher.
The benchmark helpers now accept the host's actual hardware identity and record Linux
RSS units correctly. Existing Mac results remain historical measurements.

The full isolated Ubuntu Python 3.14 run passed **123 tests**. Ten real-model Core
requests passed with synthetic conversation storage, including follow-up context,
explicit preferences, timer replay protection, cross-terminal isolation and two
concurrent terminals. The cloud adapter recorded zero calls. Eight authenticated
live API checks passed, including rejection of an invalid token. Home Assistant's
read-only inventory contained 36 allowlisted lights, all available.

Measured Ryzen 7 6800H results, CPU only, four model threads, 8192 context and a
96-token output ceiling:

| Measurement | 4B instruction | 8B comparison |
|---|---:|---:|
| Cold first token | 3.174 s | 5.785 s |
| Cold two-sentence reply complete | 6.621 s | 11.878 s |
| Warm short recall complete | 0.646 s | 1.410 s |
| Warm JSON classification complete | 1.624 s | 3.408 s |
| Two concurrent short answers, wall time | 6.779 s | 12.680 s |
| Peak sampled model-service process-tree RSS | 3.61 GiB | 6.15 GiB |

Both models reported zero VRAM use. The 4B instruction model is selected for the
running service. A separate Core-level two-terminal check completed in 11.222 s;
its prompts and contexts differ from the raw Ollama benchmark. These small checks
measure responsiveness, not broad factual accuracy or whole-house capacity.

Synthetic speech measurements: warm Kokoro synthesis **0.999 s**, warm Faster
Whisper transcription **0.716 s**, combined speech process peak RSS **1.61 GiB**.
The recognizer rendered the assistant name as “ASDRA”; no perfect-recognition claim
is made. The live Core STT check took 10.794 s on its first request including its
separate model load/download. Synthetic benchmark audio was not retained.

Live probes exercise authenticated speech requests, reject invalid credentials, synthesize
all configured default voices and two speaking rates, and transcribe synthetic speech
through the running Core. Home Assistant inventory requests are read-only; no household
lights are toggled by provisioning. Separate real-model conversation checks use an
isolated synthetic database and verify context, explicit memory, timer deduplication,
terminal isolation and concurrent requests without cloud calls.

The results above confirm Ubuntu activation and real CPU inference. Fire OS
microphone, real-room noise, audio focus and Bluetooth require acceptance on the tablet.
OpenAI account access cannot be validated until the operator supplies their own approved
server-side API configuration. No paid API request is part of this setup.

## Roll back only the added runtime selection

For an explicit manual rollback on Ubuntu, keep the SQLite database and its backups.
Move the added configuration aside and restart Core:

```sh
sudo systemctl stop astra-core
sudo mv /etc/systemd/system/astra-core.service.d/90-milestone8-runtime.conf /etc/systemd/system/astra-core.service.d/90-milestone8-runtime.conf.disabled
sudo mv /opt/astra/runtime/with-ai-voice /opt/astra/runtime/with-ai-voice.disabled
sudo systemctl daemon-reload
sudo systemctl start astra-core
sudo systemctl disable --now astra-kokoro ollama
```

This returns to the original Core environment settings and retains the new runtime
files and model downloads. It does not delete user data or change the release pointer.
