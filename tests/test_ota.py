import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from astra_core.ota import DeploymentStore, approved_release, install_ota, run_adb


@pytest.fixture
def setup(tmp_path):
    root = tmp_path / 'apk'
    directory = root / 'build-94'
    directory.mkdir(parents=True)
    apk = directory / 'ASTRA-build-94.apk'
    apk.write_bytes(b'APK payload for resume verification')
    pin = 'a' * 64
    (root / 'trusted-signer.sha256').write_text(pin)
    meta = {'package': 'org.astra.terminal', 'build': '94', 'signature_verified': True,
            'signer_sha256': pin, 'sha256': hashlib.sha256(apk.read_bytes()).hexdigest()}
    (directory / 'release.json').write_text(json.dumps(meta))
    return tmp_path, root, apk, meta


def test_verified_inventory_rejects_tamper_and_wrong_signer(setup):
    _, root, apk, meta = setup
    assert approved_release(root, 94)[0] == meta
    apk.write_bytes(b'tampered')
    with pytest.raises(ValueError, match='checksum'):
        approved_release(root, 94)
    meta['signer_sha256'] = 'b' * 64
    (apk.parent / 'release.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError, match='signing'):
        approved_release(root, 94)


def test_staging_ticket_resume_revoke_and_expiry(setup):
    path, root, _, _ = setup
    store = DeploymentStore(path / 'admin.db', root)
    job = store.create('atlas', 94, 'installer')
    with pytest.raises(ValueError, match='current terminal'):
        store.create('sovereign', 94, 'installer')
    ticket = store.ticket(job)
    assert store.authorize(job, ticket)['terminal_id'] == 'atlas'
    assert store.authorize(job, ticket)['build'] == 94  # reusable for interrupted Range download
    with pytest.raises(ValueError):
        store.authorize(job, 'wrong')
    store.update(job, 'canceled', 'revoked')
    with pytest.raises(ValueError):
        store.authorize(job, ticket)
    job = store.create('sovereign', 94, 'installer')
    with store.db() as db:
        db.execute('UPDATE apk_deployments SET expires=? WHERE id=?', (time.time() - 1, job))
    assert store.jobs()[0]['status'] in ('canceled', 'expired')
    assert any(r['status'] == 'expired' for r in store.jobs())


def test_wireless_endpoint_refuses_usb_public_and_legacy():
    for endpoint in ('SERIAL', '8.8.8.8:40000', '192.168.68.57:5555', '192.168.68.57:22'):
        with pytest.raises((ValueError, IndexError)):
            run_adb(endpoint, 'get-state')


def fixture_app(setup):
    path, root, _, _ = setup
    store = SimpleNamespace(path=path / 'admin.db')
    with sqlite3.connect(store.path) as db:
        db.execute('CREATE TABLE terminal_reported_state(terminal_id TEXT, state_json TEXT, reported_at TEXT)')
        db.execute('CREATE TABLE terminal_commands(id TEXT,terminal_id TEXT,command TEXT,args_json TEXT,status TEXT,created_at TEXT,expires_at TEXT)')
        db.execute('INSERT INTO terminal_reported_state VALUES (?,?,?)', ('atlas', json.dumps({'build_code': 93, 'security': {'sentinelArmed': False, 'sentinelActive': False}}), datetime.now(timezone.utc).isoformat()))
    app = FastAPI()
    specs = {}
    app.state.nexus_actions = SimpleNamespace(register=lambda spec: specs.update({spec.name: spec}))
    fleet = {'atlas': (SimpleNamespace(name='ATLAS'), datetime.now(timezone.utc))}
    async def require(request):
        if request.headers.get('x-test-admin') != 'authorized':
            raise HTTPException(401)
    def error(status, code, message):
        return HTTPException(status, message)
    install_ota(app, store, fleet, lambda r: None, require, error)
    app.state.ota.root = root
    return app, specs, fleet


def test_download_auth_range_sentinel_and_verified_report(setup):
    app, specs, _ = fixture_app(setup)
    ota = app.state.ota
    job = ota.create('atlas', 94, 'installer')
    auth = {'x-test-admin': 'authorized'}
    with TestClient(app, client=('192.168.68.57', 1234)) as client:
        assert client.get('/nexus-api/deployment').status_code == 401
        assert client.get(f'/v1/apk/{job}').status_code == 403
        issued = client.post(f'/nexus-api/deployment/{job}/download', headers=auth)
        assert issued.status_code == 200
        code = issued.json()['code']
        assert len(code) == 8
        assert client.get('/update').status_code == 200
        result = client.post('/update', data={'code': code}, follow_redirects=False)
        assert result.status_code == 303
        url = result.headers['location']
        response = client.get(url, headers={'Range': 'bytes=4-10'})
        assert response.status_code == 206
        assert response.content == setup[2].read_bytes()[4:11]
        assert client.head(url).status_code == 200
        with ota.db() as db:
            db.execute('UPDATE terminal_reported_state SET state_json=?', (json.dumps({'build_code': 93, 'security': {'sentinelArmed': True, 'sentinelActive': False}}),))
        assert client.head(url).status_code == 200  # download never installs or interrupts SENTINEL
        # A fresh newer heartbeat/report is required; mere download never verifies.
        assert client.get('/nexus-api/deployment', headers=auth).json()['history'][0]['status'] == 'awaiting_install'
        with ota.db() as db:
            db.execute('UPDATE terminal_reported_state SET state_json=?,reported_at=?', (json.dumps({'build_code': 94}), datetime.now(timezone.utc).isoformat()))
        data = client.get('/nexus-api/deployment', headers=auth).json()
        assert data['history'][0]['status'] == 'verified'
        assert client.get(url).status_code == 403  # ticket revoked on verified installation


@pytest.mark.anyio
async def test_stage_blocks_stale_armed_downgrade_and_overlapping(setup):
    app, specs, fleet = fixture_app(setup)
    ota = app.state.ota
    start = specs['deployment.start'].handler
    params = {'terminal_id': 'atlas', 'build': 94, 'transport': 'installer'}
    with ota.db() as db:
        db.execute('UPDATE terminal_reported_state SET state_json=?', (json.dumps({'security': {'sentinelArmed': True, 'sentinelActive': False}}),))
    with pytest.raises(HTTPException, match='SENTINEL'):
        await start(params, '', None)
    with ota.db() as db:
        db.execute('UPDATE terminal_reported_state SET state_json=?', (json.dumps({'build_code': 95, 'security': {'sentinelArmed': False, 'sentinelActive': False}}),))
    with pytest.raises(HTTPException, match='downgrade'):
        await start(params, '', None)
    with ota.db() as db:
        db.execute('UPDATE terminal_reported_state SET state_json=?', (json.dumps({'build_code': 93, 'security': {'sentinelArmed': False, 'sentinelActive': False}}),))
    result = await start(params, '', None)
    assert result['verified'] is True
    with pytest.raises(HTTPException, match='current terminal'):
        await start(params, '', None)
    fleet['atlas'] = (fleet['atlas'][0], datetime.fromtimestamp(0, timezone.utc))
    with pytest.raises(HTTPException, match='unavailable'):
        await start(params, '', None)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_no_install_without_admin_and_no_pairing_code_persisted(setup):
    app, _, _ = fixture_app(setup)
    with TestClient(app, client=('192.168.68.57', 1234)) as client:
        assert client.post('/nexus-api/deployment/wireless', json={'code': '123456'}).status_code == 401
    assert not (setup[0] / 'ota-wireless.json').exists()


@pytest.mark.anyio
async def test_wireless_install_failure_preserves_data_and_reports_failure(setup, monkeypatch):
    import asyncio
    from astra_core import ota as module
    app, specs, _ = fixture_app(setup)
    store = app.state.ota
    (setup[0] / 'ota-wireless.json').write_text(json.dumps({'atlas': {'endpoint': '192.168.68.57:40000', 'serial': 'R5TEST', 'paired_tls': True}}))
    monkeypatch.setattr(module.shutil, 'which', lambda name: '/usr/bin/adb')
    monkeypatch.setattr(module, 'connect_adb', lambda endpoint: None)
    calls = []
    def adb(endpoint, *args, **kwargs):
        calls.append(args)
        if args == ('shell', 'getprop', 'ro.serialno'): return 'R5TEST'
        if args == ('shell', 'getprop', 'ro.build.version.sdk'): return '35'
        if args == ('shell', 'getprop', 'ro.product.cpu.abilist'): return 'arm64-v8a'
        if args == ('shell', 'dumpsys', 'package', module.PACKAGE): return 'versionCode=93'
        if args[0] == 'install': raise ValueError('INSTALL_FAILED_UPDATE_INCOMPATIBLE')
        return 'device'
    monkeypatch.setattr(module, 'run_adb', adb)
    result = await specs['deployment.start'].handler({'terminal_id': 'atlas', 'build': 94, 'transport': 'wireless_adb'}, '', None)
    for _ in range(50):
        await asyncio.sleep(.01)
        if store.jobs()[0]['status'] == 'failed': break
    assert store.jobs()[0]['status'] == 'failed'
    assert 'UPDATE_INCOMPATIBLE' in store.jobs()[0]['message']
    install = next(call for call in calls if call[0] == 'install')
    assert install[1] == '-r'
    assert not any('uninstall' in call or 'clear' in call or '-d' in call for call in calls)


def test_real_uuid_terminal_keys_are_normalized(setup):
    import uuid
    app, _, fleet = fixture_app(setup)
    key = uuid.uuid4()
    entry = fleet.pop('atlas'); fleet[key] = entry
    with app.state.ota.db() as db:
        db.execute('UPDATE terminal_reported_state SET terminal_id=?', (str(key),))
    with TestClient(app, client=('127.0.0.1', 1234)) as client:
        response = client.get('/nexus-api/deployment', headers={'x-test-admin': 'authorized'})
        assert response.status_code == 200
        assert response.json()['terminals'][0]['id'] == str(key)
        assert response.json()['terminals'][0]['gate'] == 'ready'


def test_stale_sentinel_cursor_does_not_block_disarmed_terminal(setup):
    app, _, _ = fixture_app(setup)
    app.state.sentinel_hooks = {'armed_terminals': lambda: {'camera': ['ATLAS']}}
    app.state.sentinel_runtime = {'waiting': {}}
    with TestClient(app, client=('127.0.0.1',1234)) as client:
        data = client.get('/nexus-api/deployment', headers={'x-test-admin':'authorized'}).json()
        assert data['terminals'][0]['gate'] == 'ready'
        app.state.sentinel_runtime['waiting']['atlas'] = ('sensor', object())
        data = client.get('/nexus-api/deployment', headers={'x-test-admin':'authorized'}).json()
        assert 'SENTINEL listening activity active' in data['terminals'][0]['gate']


def test_short_codes_are_rate_limited(setup):
    app, _, _ = fixture_app(setup)
    with TestClient(app,client=('192.168.68.57',1234)) as client:
        for _ in range(5):
            assert client.post('/update',data={'code':'12345678'}).status_code == 403
        assert client.post('/update',data={'code':'12345678'}).status_code == 429


def test_authorized_download_remains_available_when_terminal_is_in_browser(setup):
    app, _, fleet = fixture_app(setup)
    job=app.state.ota.create('atlas',94,'installer')
    fleet.clear()
    with TestClient(app,client=('192.168.68.57',1234)) as client:
        ticket=client.post(f'/nexus-api/deployment/{job}/download',headers={'x-test-admin':'authorized'})
        assert ticket.status_code == 200
        result=client.post('/update',data={'code':ticket.json()['code']})
        assert result.status_code == 200
