# Dependency compatibility record

Checked November 19, 2026. Target OS validation is Ubuntu 24.04/Python 3.12 or Ubuntu 26.04/Python
3.14, x86-64. This is deployment preparation. No commands were executed on the Mini PC.

## Published package evidence

PyPI JSON metadata and the official CPU PyTorch wheel index were inspected for the versions below.
A compatible wheel filename alone does not override a package's Requires-Python declaration.
ABI3 and pure-Python wheels may span several interpreter minors. All listed native Linux wheels
target glibc versions no newer than 2.28, except tokenizers/eSpeak which use 2.17.

| Package | Inspected version | Linux 3.12/3.14 artifact evidence | Constraint or limitation |
| --- | --- | --- | --- |
| CPU PyTorch | 2.15.0+cpu | cp312 and cp314 manylinux_2_28 x86_64 wheels | Deployment installs only from the official CPU index |
| Kokoro | 0.9.4 | py3-none-any | Requires-Python >=3.10,<3.13. Python 3.14 voice deployment is blocked |
| Misaki | 0.9.4 | py3-none-any | Requires-Python >=3.8,<3.13. Python 3.14 voice deployment is blocked |
| spaCy | 3.8.18 | cp312 and cp314 manylinux_2_24/2_28 x86_64 | Metadata allows >=3.10,<3.16 |
| Thinc | 8.3.14 | cp312 and cp314 manylinux_2_27/2_28 x86_64 | Metadata allows >=3.10,<3.16 |
| Faster Whisper | 1.2.1 | py3-none-any | Native dependencies checked separately |
| CTranslate2 | 4.9.0 | cp312 and cp314 manylinux_2_27/2_28 x86_64 | CPU int8 is checked at release preflight |
| SciPy | 1.18.1 | cp312 and cp314 manylinux_2_27/2_28 x86_64 | Requires Python >=3.12 |
| NumPy | 2.5.5 | cp312 and cp314 manylinux_2_27/2_28 x86_64 | Requires Python >=3.12 |
| PyAV | 19.0.2 | cp312-abi3 manylinux_2_28 x86_64 | Requires Python >=3.12 |
| ONNX Runtime | 1.32.0 | cp312 and cp314 manylinux_2_28 x86_64 | Requires Python >=3.11 |
| Tokenizers | 0.23.3 | cp310-abi3 manylinux_2_17 x86_64 | Requires Python >=3.10 |
| eSpeak NG loader | 0.2.4 | py3-none-manylinux_2_17 x86_64 | Library initialization is checked by voice preflight |

The resolver can select older compatible releases within the base requirements on older Python
versions. The Kokoro/Misaki profile is pinned to the inspected 0.9.4 API. No other existing Core
dependency was removed. Test requirements inherit the same base requirements. The installer checks
the complete installed dependency set with pip and independently checks Python metadata. A package
that happens to import on an unsupported Python version still fails release preflight.

Sources queried directly:
[CPU PyTorch index](https://download.pytorch.org/whl/cpu/torch/),
[Kokoro metadata](https://pypi.org/pypi/kokoro/0.9.4/json),
[Misaki metadata](https://pypi.org/pypi/misaki/0.9.4/json),
[spaCy metadata](https://pypi.org/pypi/spacy/3.8.18/json),
[CTranslate2 metadata](https://pypi.org/pypi/ctranslate2/4.9.0/json),
[Faster Whisper metadata](https://pypi.org/pypi/faster-whisper/1.2.1/json),
[SciPy metadata](https://pypi.org/pypi/scipy/1.18.1/json).

## Runtime checks and remaining work

Isolated macOS ARM64 environments were created with Python 3.12.16 and the requested Python
3.14.4. The Python 3.14 Core preflight and automated suite passed. It imported Faster Whisper,
CTranslate2, SciPy, NumPy, PyAV, ONNX Runtime, Tokenizers and the API libraries, queried CPU int8
support, and resampled audio. These results are interpreter checks on macOS, not Linux execution.

The Python 3.12.16 voice preflight passed metadata validation, CPU PyTorch tensor checks, spaCy
English model loading, eSpeak initialization, and Kokoro phonemization. The preflight
rejects the Python 3.14 voice profile with an explicit Kokoro/Misaki diagnostic. It does not bypass
those published constraints. Preflight uses no credentials and does not download speech weights.

Ubuntu apt installation, CPU PyTorch Linux loading, systemd execution under the hardened unit,
model inference, and the physical Mini PC still require on-host validation. The deployment runs
those dependency import/CPU checks before switching a release or stopping the old service.
After preparation, run the documented dependency and readiness checks on Ubuntu. A successful
Core profile installation does not establish Kokoro support on Python 3.14.

## Reproducing checks

From an isolated environment for the corresponding Python minor:

```bash
python -m compileall -q astra_core tests
python -m pytest -q
# Python 3.14 Core environment
python -m astra_core.dependency_check --profile core
# Python 3.12 voice environment, with en_core_web_sm installed
HF_HUB_OFFLINE=1 python -m astra_core.dependency_check --profile voice
# On Linux voice release, additionally require CPU-only Torch
python -m astra_core.dependency_check --profile voice --cpu-only
for script in deployment/ubuntu/*.sh; do bash -n "$script"; done
shellcheck -x deployment/ubuntu/*.sh
```

The 59-test suite passed under both Python 3.12.16 and 3.14.4, and the existing development
environment. Bash syntax checks and ShellCheck passed. An isolated Python 3.14.4 process with a
temporary database passed both liveness and readiness checks. The systemd unit was reviewed and
retained without modification; it has not been executed in an Ubuntu VM in this workspace.
