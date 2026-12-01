#!/usr/bin/env bash
# Explicit Milestone 8 provisioning. Never called by APK packaging or routine deploys.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
require_root
require_environment
source /etc/os-release
validate_platform "$ID" "$VERSION_ID" "$(uname -m)"
validate_python
lock_updates
[[ $# == 1 ]] || fail 'Usage: setup-milestone8.sh STAGED_HELPERS_DIRECTORY'
helpers=$(realpath -e -- "$1")
[[ -f $helpers/download-ollama.py && -f $helpers/probe.py ]] || fail 'Missing reviewed setup helpers.'
current=$(readlink -f /opt/astra/current)
[[ -x $current/.venv/bin/python ]] || fail 'Existing Core release is required.'
[[ ! -e $astra_launcher && ! -L $astra_launcher ]] || fail 'Runtime launcher already exists; inspect prior setup before replacing it.'
dropin=/etc/systemd/system/astra-core.service.d/90-milestone8-runtime.conf
[[ ! -e $dropin ]] || fail 'Milestone 8 drop-in already exists; inspect prior setup before replacing it.'
[[ ! -e /etc/systemd/system/ollama.service ]] || fail 'Existing Ollama unit requires manual review.'
[[ ! -e /etc/systemd/system/astra-kokoro.service ]] || fail 'Existing Kokoro unit requires manual review.'
env_digest=$(sha256sum "$astra_env")
activation=false
finished=false
restart_core=false
on_exit() {
    result=$?
    if ! $finished; then
        if $activation; then
            rm -f -- "$dropin" "$astra_launcher"
            systemctl daemon-reload
        fi
        if $restart_core; then
            systemctl reset-failed astra-core || true
            systemctl start astra-core || true
        fi
        printf '\nASTRA Milestone 8 setup did not complete (exit %s). Existing credentials and database retained.\n' "$result" >&2
    fi
    if [[ $(sha256sum "$astra_env") != "$env_digest" ]]; then
        printf 'ERROR: Existing environment file changed during setup; investigate before continuing.\n' >&2
        result=1
    fi
    exit "$result"
}
trap on_exit EXIT
install -d -m 0755 /var/log/astra-milestone8
exec > >(tee -a /var/log/astra-milestone8/setup.log) 2>&1
printf 'Preparing CPU AI and speech dependencies; Core remains running during preparation.\n'
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates zstd espeak-ng libgomp1 python3-venv
id astra-build >/dev/null
install -d -o astra-build -g astra-build -m 0755 /opt/astra/m8-build /opt/astra/ollama /opt/astra/voice
chown -R astra-build:astra-build /opt/astra/voice
as_builder() {
    (
        cd /opt/astra/m8-build
        runuser -u astra-build -- env -i PATH=/usr/bin:/bin HOME=/opt/astra/m8-build \
            UV_NO_CONFIG=1 UV_PYTHON_INSTALL_DIR=/opt/astra/voice/python UV_PYTHON_BIN_DIR=/opt/astra/m8-build/bin "$@"
    )
}
# Package builds and archive extraction never run as root.
as_builder python3 -m venv /opt/astra/m8-build/bootstrap
as_builder /opt/astra/m8-build/bootstrap/bin/python -m pip --disable-pip-version-check install 'uv>=0.9,<1'
install -m 0644 "$helpers/download-ollama.py" /opt/astra/m8-build/download-ollama.py
chown -R astra-build:astra-build /opt/astra/ollama
as_builder python3 /opt/astra/m8-build/download-ollama.py /opt/astra/ollama
ollama_release=$(python3 -c 'import json; print(json.load(open("/opt/astra/ollama/release.json"))["directory"])')
chown -R root:root /opt/astra/ollama
chmod -R go-w /opt/astra/ollama
as_builder /opt/astra/m8-build/bootstrap/bin/uv python install 3.12
as_builder /opt/astra/m8-build/bootstrap/bin/uv venv --allow-existing --seed --python 3.12 /opt/astra/voice/venv
as_builder /opt/astra/voice/venv/bin/python -m pip --disable-pip-version-check install --only-binary=:all: --index-url https://download.pytorch.org/whl/cpu 'torch>=2.7,<3'
as_builder /opt/astra/voice/venv/bin/python -m pip --disable-pip-version-check install \
    --only-binary=torch,spacy,thinc,blis,numpy,scipy,ctranslate2,av,onnxruntime,tokenizers \
    -r "$current/astra_core/requirements-kokoro.txt"
as_builder /opt/astra/voice/venv/bin/python -m spacy download en_core_web_sm
as_builder /opt/astra/voice/venv/bin/python -m pip check
as_builder /opt/astra/voice/venv/bin/python "$current/astra_core/dependency_check.py" --profile voice --cpu-only
chown -R root:root /opt/astra/voice
chmod -R go-w /opt/astra/voice
# Prepare only synthetic audio and model assets. No household audio is retained.
install -m 0644 "$helpers/benchmark-speech.py" /opt/astra/m8-build/benchmark-speech.py
install -d -o astra -g astra -m 0700 /var/lib/astra/model-cache /var/lib/astra/m8-results
runuser -u astra -- env -i PATH=/usr/bin:/bin HOME=/var/lib/astra HF_HOME=/var/lib/astra/model-cache \
    PYTHONPATH="$current" OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 \
    /opt/astra/voice/venv/bin/python /opt/astra/m8-build/benchmark-speech.py \
    --cache /var/lib/astra/model-cache --output /var/lib/astra/m8-results/speech.json \
    --hardware 'AMD Ryzen 7 6800H / 32 GB / Ubuntu 26.04 / CPU / Python 3.12'
python3 - <<'PY'
import json
r=json.load(open('/var/lib/astra/m8-results/speech.json'))
assert 'unavailable' not in r,r
assert 'garage' in r.get('recognized','').lower(),r
PY
runuser -u astra -- env -i PATH=/usr/bin:/bin HOME=/var/lib/astra HF_HOME=/var/lib/astra/model-cache \
    HF_HUB_CACHE=/var/lib/astra/model-cache/huggingface PYTHONPATH="$current" OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 \
    /opt/astra/voice/venv/bin/python - <<'PY'
from astra_core.config import Config
from astra_core.engines import Kokoro
config=Config();engine=Kokoro(config)
for voice in config.voices:
    audio=engine.synthesize('ASTRA voice check.',voice,1.0)
    assert audio[:4]==b'RIFF'
    print('Prepared voice: '+voice,flush=True)
PY
# Dedicated loopback-only Ollama service. No GPU drivers, cloud inference or user-group changes.
if ! id ollama >/dev/null 2>&1; then
    useradd --system --user-group --home-dir /var/lib/astra-ollama --no-create-home --shell /usr/sbin/nologin ollama
fi
install -d -o ollama -g ollama -m 0700 /var/lib/astra-ollama
cat > /etc/systemd/system/ollama.service <<EOF
[Unit]
Description=ASTRA local CPU model service
Wants=network-online.target
After=network-online.target
[Service]
Type=exec
User=ollama
Group=ollama
ExecStart=$ollama_release/bin/ollama serve
Environment=OLLAMA_HOST=127.0.0.1:11434
Environment=OLLAMA_MODELS=/var/lib/astra-ollama/models
Environment=HOME=/var/lib/astra-ollama
Environment=OLLAMA_NO_CLOUD=1
Environment=OLLAMA_NUM_PARALLEL=1
Environment=OLLAMA_MAX_LOADED_MODELS=1
Environment=OLLAMA_CONTEXT_LENGTH=8192
Environment=CUDA_VISIBLE_DEVICES=-1
Environment=ROCR_VISIBLE_DEVICES=-1
StateDirectory=astra-ollama
StateDirectoryMode=0700
UMask=0077
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
[Install]
WantedBy=multi-user.target
EOF
cat > /etc/systemd/system/astra-kokoro.service <<'EOF'
[Unit]
Description=ASTRA private Kokoro CPU speech worker
After=local-fs.target
[Service]
Type=exec
User=astra
Group=astra
WorkingDirectory=/opt/astra/current
ExecStart=/opt/astra/voice/venv/bin/python -m astra_core.voice_worker --socket /run/astra-kokoro/kokoro.sock
Environment=HF_HOME=/var/lib/astra/model-cache
Environment=HF_HUB_CACHE=/var/lib/astra/model-cache/huggingface
Environment=HF_HUB_OFFLINE=1
Environment=TRANSFORMERS_OFFLINE=1
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=OMP_NUM_THREADS=4
Environment=MKL_NUM_THREADS=4
StateDirectory=astra
StateDirectoryMode=0700
RuntimeDirectory=astra-kokoro
RuntimeDirectoryMode=0700
UMask=0077
Restart=on-failure
RestartSec=5
TimeoutStopSec=45
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX
[Install]
WantedBy=multi-user.target
EOF
systemd-analyze verify /etc/systemd/system/ollama.service /etc/systemd/system/astra-kokoro.service
systemctl daemon-reload
systemctl enable --now ollama astra-kokoro
for _ in {1..20}; do
    if curl --fail --silent http://127.0.0.1:11434/api/version; then break; fi
    sleep 1
done
curl --fail --silent --show-error http://127.0.0.1:11434/api/version
OLLAMA_HOST=127.0.0.1:11434 "$ollama_release/bin/ollama" pull qwen3:4b-instruct-2507-q4_K_M
OLLAMA_HOST=127.0.0.1:11434 "$ollama_release/bin/ollama" pull qwen3:8b-q4_K_M
# This setup is explicit provisioning, not an APK deployment hook.
install -m 0644 "$helpers/benchmark-ollama.py" /opt/astra/m8-build/benchmark-ollama.py
python3 /opt/astra/m8-build/benchmark-ollama.py --pid "$(systemctl show ollama -p MainPID --value)" \
    --output /var/log/astra-milestone8/ollama-benchmark.json \
    --hardware 'AMD Ryzen 7 6800H / 32 GB / Ubuntu 26.04 / CPU'
# Match production and administrative checks using one non-secret root-owned launcher.
# Existing environment files and credentials are not edited or copied.
systemctl stop astra-core
restart_core=true
as_astra "$current" -m astra_core.state backup /var/lib/astra/backups
install -d -o root -g root -m 0755 /opt/astra/runtime /etc/systemd/system/astra-core.service.d
activation=true
cat > "$astra_launcher" <<'EOF'
#!/bin/sh
export ASTRA_OLLAMA_URL=http://127.0.0.1:11434
export ASTRA_OLLAMA_MODEL=qwen3:4b-instruct-2507-q4_K_M
export ASTRA_LOCAL_THREADS=4
export ASTRA_LOCAL_CONCURRENCY=1
export ASTRA_AI_TIMEOUT=60
export ASTRA_KOKORO_SOCKET=/run/astra-kokoro/kokoro.sock
exec "$@"
EOF
chmod 0755 "$astra_launcher"
cat > "$dropin" <<'EOF'
[Unit]
Wants=ollama.service astra-kokoro.service
After=ollama.service astra-kokoro.service
[Service]
ExecStartPre=
ExecStartPre=/opt/astra/runtime/with-ai-voice /opt/astra/current/.venv/bin/python -m astra_core --check-config
ExecStart=
ExecStart=/opt/astra/runtime/with-ai-voice /opt/astra/current/.venv/bin/python -m astra_core
EOF
systemctl daemon-reload
systemctl reset-failed astra-core
systemctl start astra-core
for _ in {1..20}; do
    if as_astra "$current" -m astra_core --check-ready; then break; fi
    sleep 1
done
as_astra "$current" -m astra_core --check-ready
install -m 0644 "$helpers/probe.py" /opt/astra/m8-build/probe.py
as_astra "$current" /opt/astra/m8-build/probe.py > /var/log/astra-milestone8/live-probe.json
cat /var/log/astra-milestone8/live-probe.json
install -m 0644 /var/lib/astra/m8-results/speech.json /var/log/astra-milestone8/speech-benchmark.json
[[ $(sha256sum "$astra_env") == "$env_digest" ]] || fail 'Existing environment changed during setup.'
finished=true
printf '\nASTRA local AI and voice setup completed. Cloud AI remains operator-controlled.\n'
