"""No production network calls: exercise packaging and deployment orchestration."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import tarfile

import pytest


def load_tool():
    path = Path(__file__).resolve().parents[1] / 'tools/build-and-push'
    loader = importlib.machinery.SourceFileLoader('astra_build_push', str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_archive_excludes_secrets_databases_symlinks_and_caches(tmp_path, monkeypatch):
    tool = load_tool()
    monkeypatch.setattr(tool, 'ROOT', tmp_path)
    for name in ['astra_core/api.py', 'astra_core/prompts/astra.txt', 'astra_core/.env',
                 'astra_core/private.sqlite3', 'astra_core/__pycache__/hidden.py',
                 'deployment/ubuntu/deploy.sh', 'deployment/ubuntu/common.sh',
                 'deployment/ubuntu/astra-core.env', 'unrelated.py']:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture')
    (tmp_path / 'astra_core/leak.py').symlink_to(tmp_path / 'unrelated.py')
    archive = tmp_path / 'source.tar.gz'
    tool.package(archive)
    with tarfile.open(archive) as source:
        assert set(source.getnames()) == {'astra_core/api.py', 'astra_core/prompts/astra.txt',
                                         'deployment/ubuntu/deploy.sh', 'deployment/ubuntu/common.sh'}


def test_upload_failure_prevents_activation(tmp_path, monkeypatch):
    tool = load_tool()
    monkeypatch.setattr(tool, 'ROOT', tmp_path)
    calls = []
    def fail(args, **kwargs):
        calls.append(args)
        raise subprocess.CalledProcessError(1, args)
    monkeypatch.setattr(tool, 'run', fail)
    with pytest.raises(subprocess.CalledProcessError):
        tool.deploy(tool.DEFAULT_HOST)
    assert len(calls) == 1 and calls[0][0] == 'scp'
    assert not list((tmp_path / 'build/automatic-deploy').glob('*.tar.gz'))


def test_deployment_orders_upload_before_checked_remote_activation(tmp_path, monkeypatch):
    tool = load_tool()
    monkeypatch.setattr(tool, 'ROOT', tmp_path)
    monkeypatch.setattr(tool.sys.stdin, 'isatty', lambda: False)
    calls = []
    monkeypatch.setattr(tool, 'run', lambda args, **kwargs: calls.append(args))
    tool.deploy(tool.DEFAULT_HOST)
    assert [call[0] for call in calls] == ['scp', 'ssh']
    command = calls[1][-1]
    assert command.startswith('set -eu\n')
    assert command.index('tar -xzf') < command.index('deploy.sh') < command.index('healthcheck.sh') < command.index('/version')
    assert 'sudo -n env ASTRA_DEPLOY_PROFILE=core' in command
    assert 'install.sh' not in command and '.env' not in command
    assert not list((tmp_path / 'build/automatic-deploy').glob('*.tar.gz'))


def test_remote_names_and_host_cannot_inject_shell_commands():
    tool = load_tool()
    with pytest.raises(ValueError):
        tool.remote_command('unsafe;whoami', True)
    with pytest.raises(ValueError):
        tool.deploy('-oProxyCommand=whoami')
    command = tool.remote_command('astra-build-' + 'a' * 32, True)
    assert 'sudo env' in command and 'sudo -n' not in command

def test_gui_sudo_uses_private_stdin_never_command_arguments(tmp_path,monkeypatch):
    tool=load_tool();monkeypatch.setattr(tool,'ROOT',tmp_path)
    helper=tmp_path/'askpass';helper.write_text('fixture');helper.chmod(0o700)
    monkeypatch.setenv('ASTRA_SUDO_ASKPASS',str(helper))
    monkeypatch.setattr(tool.subprocess,'check_output',lambda args:b'synthetic-password-only\n')
    calls=[];monkeypatch.setattr(tool,'run',lambda args,**kwargs:calls.append((args,kwargs)))
    tool.deploy(tool.DEFAULT_HOST)
    args,kwargs=calls[-1]
    assert kwargs['input']==b'synthetic-password-only\n'
    assert 'synthetic-password-only' not in ' '.join(map(str,args))
    assert "sudo -S -p ''" in args[-1]
    assert not list((tmp_path/'build/automatic-deploy').glob('*.tar.gz'))


def test_apk_publishes_only_after_health_checks():
    tool = load_tool()
    name = 'astra-build-' + 'a' * 32
    artifact = ('42', 'b' * 64)
    command = tool.remote_command(name, False, artifact=artifact)
    assert command.index('healthcheck.sh') < command.index('/version') < command.index('.publish')
    command = tool.remote_command(name, False, artifact=artifact, publish_only=True)
    assert command.index('/ready') < command.index('.publish')
    assert 'deploy.sh' not in command
    with pytest.raises(ValueError):
        tool.remote_command(name, False, artifact=('42;false', artifact[1]))
