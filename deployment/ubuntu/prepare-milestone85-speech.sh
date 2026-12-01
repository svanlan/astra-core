#!/usr/bin/env bash
# One-time public model cache preparation; no service, credential or environment changes.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run this preparation through sudo.' >&2; exit 1; }
python=/opt/astra/current/.venv/bin/python
[[ -x $python ]] || exit 1
runuser -u astra -- env -i PATH=/usr/bin:/bin HOME=/var/lib/astra HF_HOME=/var/lib/astra/model-cache \
    "$python" - <<'PY'
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel
revision='0d3d19a32d3338f10357c0889762bd8d64bbdeba'
path=snapshot_download('Systran/faster-whisper-tiny.en',revision=revision,
    allow_patterns=['model.bin','config.json','tokenizer.json','vocabulary.txt'])
# Pin the short model name to the exact tested cache snapshot, including offline use.
from pathlib import Path
ref=Path(path).parent.parent/'refs/main'
ref.parent.mkdir(parents=True,exist_ok=True)
ref.write_text(revision)
WhisperModel('tiny.en',device='cpu',compute_type='int8',local_files_only=True)
print('Prepared and verified the pinned offline English speech model.')
PY
