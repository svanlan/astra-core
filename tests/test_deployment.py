import subprocess
import shlex
from dataclasses import dataclass
from pathlib import Path

import pytest

from astra_core.dependency_check import DependencyError, validate_metadata, validate_profile


COMMON = Path(__file__).resolve().parents[1] / "deployment/ubuntu/common.sh"


def shell(body):
    return subprocess.run(["bash", "-c", 'source "$1"; ' + body, "deployment-test", str(COMMON)],
                          capture_output=True, text=True)


@pytest.mark.parametrize("release,expected", [("24.04", "3.12"), ("26.04", "3.14")])
def test_ubuntu_desktop_and_server_use_version_id(release, expected):
    result = shell(f'validate_platform ubuntu {release} x86_64; printf "%s" "$astra_python_minor"')
    assert result.returncode == 0
    assert result.stdout == expected


@pytest.mark.parametrize("os_id,release,architecture", [
    ("ubuntu", "25.10", "x86_64"), ("debian", "26.04", "x86_64"),
    ("ubuntu", "26.04", "aarch64"), ("ubuntu", "26.04.1", "x86_64"),
])
def test_unsupported_platforms_fail(os_id, release, architecture):
    # Ubuntu point releases retain VERSION_ID=26.04, while VERSION may contain 26.04.1.
    assert shell(f"validate_platform {os_id} {release} {architecture}").returncode != 0


def test_voice_profile_rejects_python314_and_core_is_explicit():
    result = shell("validate_platform ubuntu 26.04 x86_64; deployment_profile")
    assert result.returncode != 0 and "Kokoro" in result.stderr
    assert shell("validate_platform ubuntu 26.04 x86_64; ASTRA_DEPLOY_PROFILE=core; deployment_profile").returncode == 0
    assert shell("validate_platform ubuntu 24.04 x86_64; deployment_profile").returncode == 0
    assert shell("validate_platform ubuntu 24.04 x86_64; ASTRA_DEPLOY_PROFILE=typo; deployment_profile").returncode != 0


def test_python_version_must_match_the_os():
    check = 'python3() { printf "3.12\\n"; }; VERSION_ID=26.04; astra_python_minor=3.14; validate_python'
    assert shell(check).returncode != 0


@dataclass
class Distribution:
    metadata: dict
    version: str


def test_metadata_constraints_enforced_independently_of_installer():
    packages = [
        Distribution({"Name": "kokoro", "Requires-Python": "<3.13,>=3.10"}, "0.9.4"),
        Distribution({"Name": "misaki", "Requires-Python": "<3.13,>=3.8"}, "0.9.4"),
    ]
    validate_metadata(packages, "3.12.16")
    with pytest.raises(DependencyError, match="kokoro.*requires Python.*misaki"):
        validate_metadata(packages, "3.14.4")
    with pytest.raises(DependencyError, match="invalid Requires-Python"):
        validate_metadata([Distribution({"Name": "broken", "Requires-Python": "not a range"}, "1")], "3.14.4")


def test_profile_constraints():
    validate_profile("core", "3.14.4")
    validate_profile("voice", "3.12.16")
    with pytest.raises(DependencyError, match="Kokoro"):
        validate_profile("voice", "3.14.4")


def test_preflight_precedes_service_stop_and_release_activation():
    source = (COMMON.parent / "deploy.sh").read_text()
    preflight = source.index('"$release/astra_core/dependency_check.py"')
    assert preflight < source.index('select_release "$release"')
    assert preflight < source.index('systemctl stop "$astra_unit"')
    assert source.index("deployment_profile") < source.index("mktemp -d")
    install = (COMMON.parent / "install.sh").read_text()
    assert install.index("deployment_profile") < install.index("apt-get update")
    assert "Desktop or Server" in COMMON.read_text()


def test_administration_uses_same_optional_runtime_launcher(tmp_path):
    launcher = tmp_path / "launcher"
    launcher.write_text("#!/bin/sh\nexec \"$@\"\n")
    setup = ('systemd-run() { printf "<%s>\\n" "$@"; }; '
             'stat() { printf "0:755"; }; '
             f'astra_launcher={shlex.quote(str(launcher))}; ')
    result = shell(setup + 'as_astra /release -m astra_core "argument with spaces"')
    assert result.returncode == 0
    assert f"<{launcher}>\n</release/.venv/bin/python>" in result.stdout
    assert '<argument with spaces>' in result.stdout
    launcher.unlink()
    result = shell(setup + 'as_astra /release --check-ready')
    assert result.returncode == 0
    assert f"<{launcher}>" not in result.stdout
    assert '</release/.venv/bin/python>' in result.stdout


def test_runtime_launcher_rejects_symlinks_and_nonroot_ownership(tmp_path):
    launcher = tmp_path / "launcher"
    launcher.write_text("fixture")
    setup = f'astra_launcher={shlex.quote(str(launcher))}; '
    result = shell(setup + 'stat() { printf "1000:755"; }; as_astra /release --check-ready')
    assert result.returncode != 0 and 'root-owned' in result.stderr
    link = tmp_path / "link"
    link.symlink_to(launcher)
    result = shell(f'astra_launcher={shlex.quote(str(link))}; '
                   'stat() { printf "0:755"; }; as_astra /release --check-ready')
    assert result.returncode != 0 and 'regular file' in result.stderr
