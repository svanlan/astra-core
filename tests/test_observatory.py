import asyncio
import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from datetime import datetime, timezone
import astra_core.observatory as module
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.observatory import MAX_MEDIA, Observatory, SOURCES, safe_url, xml

@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 19, 20, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(module, "datetime", FixedDatetime)


JPEG = b'\xff\xd8\xff' + b'synthetic-image-fixture'


class PublicProviders:
    def __init__(self):
        self.requests = []
        self.offline = False
        self.credit = True
        self.gibs_default = "2026-11-18"

    def __call__(self, request):
        assert 'authorization' not in request.headers
        assert 'x-astra-terminal-secret' not in request.headers
        self.requests.append(str(request.url))
        if self.offline:
            raise httpx.ConnectError('unavailable', request=request)
        host, path = request.url.host, request.url.path
        if '/archive/' in path or host.startswith('cdn.') or host == 'images-assets.nasa.gov':
            return httpx.Response(200, content=JPEG, headers={'Content-Type': 'image/jpeg'})
        if host == 'epic.gsfc.nasa.gov':
            return httpx.Response(200, json=[dict(date='2026-11-18 10:20:30', image='epic_1b_20261118102030', caption='Test Earth')])
        if host == 'www.star.nesdis.noaa.gov':
            sat = '19' if request.url.params['sat'] == 'G19' else '18'
            frames = [f'https://cdn.star.nesdis.noaa.gov/GOES{sat}/ABI/FD/GEOCOLOR/202632210{minute:02d}_GOES{sat}-ABI-FD-GEOCOLOR-1808x1808.jpg'
                      for minute in (0, 10, 20)]
            return httpx.Response(200, text=' '.join(frames))
        if host == 'gibs.earthdata.nasa.gov':
            if request.url.params.get('REQUEST') == 'GetMap':
                return httpx.Response(200, content=JPEG)
            return httpx.Response(200, text='<WMS_Capabilities xmlns="http://www.opengis.net/wms"><Capability><Layer><Layer>'
                f'<Name>MODIS_Terra_CorrectedReflectance_TrueColor</Name><Dimension name="time" default="{self.gibs_default}">'
                f'2000-02-24/{self.gibs_default}/P1D</Dimension></Layer></Layer></Capability></WMS_Capabilities>')
        if host in ('esawebb.org', 'esahubble.org'):
            if path.endswith('/feed/'):
                return httpx.Response(200, text=f'<rss><channel><item><title>Test nebula</title><link>https://{host}/images/test/</link>'
                    '<description>&lt;p&gt;Synthetic scientific caption&lt;/p&gt;</description><pubDate>Wed, 18 Nov 2026 16:00:00 +0000</pubDate>'
                    f'<enclosure type="image/jpeg" url="https://cdn.{host}/archives/images/screen/test.jpg"/></item></channel></rss>')
            return httpx.Response(200, text='<div class="credit"><p>NASA, ESA, Test investigator</p></div>' if self.credit else 'No credit')
        if host == 'images-api.nasa.gov':
            return httpx.Response(200, json={'collection': {'items': [dict(data=[dict(nasa_id='test-nebula', title='Test nebula',
                description='Test caption', date_created='2010-01-01T00:00:00Z', center='TEST')],
                links=[dict(rel='preview', href='https://images-assets.nasa.gov/image/test/thumb.jpg')])]}})
        raise AssertionError('Unexpected provider request')


def service(tmp_path, public=None):
    public = public or PublicProviders()
    return Observatory(tmp_path / 'cache', httpx.AsyncClient(transport=httpx.MockTransport(public))), public


def run(awaitable):
    return asyncio.run(awaitable)


def test_all_provider_contracts_and_real_time_semantics(tmp_path):
    observatory, upstream = service(tmp_path)
    result = run(observatory.catalog())
    assert len(result['items']) == 7
    assert next(s for s in result['sources'] if s['id'] == 'telescope-live')['status'] == 'pending'
    assert all(s['status'] == 'available' for s in result['sources'] if s['id'] != 'telescope-live')
    epic = next(i for i in result['items'] if i['source'] == 'epic')
    assert epic['observed_at'] == '2026-11-18T10:20:30Z'
    assert epic['original_url'].endswith('/2026/11/18/png/epic_1b_20261118102030.png')
    goes = next(i for i in result['items'] if i['source'] == 'goes-east')
    assert len(goes['frames']) == 3
    assert goes['observed_at'] == '2026-11-18T10:20:00Z'
    for item in result['items']:
        assert item['credits'] and item['provider_url'].startswith('https://')
        assert len(item['thumbnail']) == 64
        if item['category'] == 'Space':
            assert item['observed_at'] is None
            assert 'observation time not supplied' in item['time_label']
            assert 'live' not in item['kind'].lower()
    count = len(upstream.requests)
    run(observatory.catalog())
    assert len(upstream.requests) == count  # TTL avoids repeated outbound work.
    assert run(observatory.media(epic['thumbnail'])) == (JPEG, 'image/jpeg')
    upstream.offline = True
    assert run(observatory.media(epic['thumbnail'])) == (JPEG, 'image/jpeg')


def test_offline_stale_disk_cache_and_backoff(tmp_path):
    observatory, upstream = service(tmp_path)
    initial = run(observatory.catalog('epic'))
    path = observatory.cache / 'epic.json'
    cached = json.loads(path.read_bytes())
    cached['epoch'] -= 86400
    path.write_text(json.dumps(cached))
    upstream.offline = True
    fresh, _ = service(tmp_path, upstream)
    result = run(fresh.catalog('epic'))
    assert result['items'][0]['observed_at'] == initial['items'][0]['observed_at']
    assert result['items'][0]['stale'] is True
    assert result['sources'][0]['status'] == 'cached'
    count = len(upstream.requests)
    run(fresh.catalog('epic'))
    assert len(upstream.requests) == count
    cached['epoch'] -= 31 * 86400
    path.write_text(json.dumps(cached))
    expired, _ = service(tmp_path, upstream)
    assert run(expired.catalog('epic'))['items'] == []


def test_unavailable_sources_no_fabricated_items(tmp_path):
    public = PublicProviders()
    public.offline = True
    observatory, _ = service(tmp_path, public)
    result = run(observatory.catalog('goes-east'))
    assert result['items'] == []
    assert result['sources'][0]['status'] == 'unavailable'
    public.offline = False
    public.credit = False
    assert run(observatory.catalog('webb'))['items'] == []  # Do not omit mandatory image credits.


def test_ssrf_redirects_bounds_and_markup(tmp_path):
    for url in ('http://epic.gsfc.nasa.gov/test', 'https://127.0.0.1/', 'https://epic.gsfc.nasa.gov.evil.invalid/',
                'https://user:password@epic.gsfc.nasa.gov/', 'https://epic.gsfc.nasa.gov:444/'):
        assert not safe_url(url)
    def redirect(request):
        return httpx.Response(302, headers={'Location': 'http://169.254.169.254/latest/'})
    observatory = Observatory(tmp_path, httpx.AsyncClient(transport=httpx.MockTransport(redirect)))
    try:
        run(observatory.fetch('https://epic.gsfc.nasa.gov/api/natural'))
        assert False
    except ValueError:
        pass
    assert not Observatory.image(b'<html>error page</html>')
    assert run(observatory.media('a' * 64)) is None
    try:
        xml(b'<!DOCTYPE test [<!ENTITY x "x">]><root/>')
        assert False
    except ValueError:
        pass
    def oversized(request):
        return httpx.Response(200, content=b'x' * 33)
    bounded = Observatory(tmp_path, httpx.AsyncClient(transport=httpx.MockTransport(oversized)))
    try:
        run(bounded.fetch('https://epic.gsfc.nasa.gov/api/natural', 32))
        assert False
    except ValueError:
        pass


def test_routes_auth_identity_rate_limits_and_media(tmp_path):
    observatory, _ = service(tmp_path)
    router = Router(replace(AIConfig(), db=tmp_path / 'memory.sqlite3'))
    config = replace(Config(), api_key='synthetic-observatory-token')
    auth = {'Authorization': 'Bearer synthetic-observatory-token', 'X-Astra-Terminal': str(uuid4()),
            'X-Astra-Terminal-Secret': 'a' * 64}
    with TestClient(create_app(config, router=router, observatory=observatory)) as client:
        assert client.get('/v1/observatory/sources').status_code == 401
        assert client.get('/v1/observatory/catalog', headers=auth).status_code == 403
        assert client.post('/v1/terminals', json={'id': auth['X-Astra-Terminal'], 'name': 'Test', 'profile': 'Media'}, headers=auth).status_code == 200
        assert client.get('/v1/observatory/sources', headers=auth).status_code == 200
        assert client.get('/v1/observatory/catalog?source=unknown', headers=auth).status_code == 404
        result = client.get('/v1/observatory/catalog?source=epic', headers=auth)
        assert result.status_code == 200
        assert result.headers['cache-control'] == 'no-store'
        key = result.json()['items'][0]['thumbnail']
        assert client.get('/v1/observatory/media/' + key).status_code == 401
        image = client.get('/v1/observatory/media/' + key, headers=auth)
        assert image.content == JPEG
        assert image.headers['content-type'] == 'image/jpeg'
        assert client.get('/v1/observatory/media/not-a-key', headers=auth).status_code == 404
        for _ in range(30):
            last = client.get('/v1/observatory/sources', headers=auth)
        assert last.status_code == 429
        assert last.headers["retry-after"] == "60"
    # New feature creates no new SQL tables or migrations; cache is a separate filesystem directory.


def test_corrupt_cache_is_ignored(tmp_path):
    observatory, public = service(tmp_path)
    observatory.cache.mkdir(parents=True)
    for payload in ('[]', '{"epoch":"invalid", "items":[]}', '{"epoch":0, "items":[]}'):
        (observatory.cache / 'epic.json').write_text(payload)
        assert run(observatory.catalog('epic'))['items']
    public.offline = True
    (observatory.cache / 'epic.json').write_text('[]')
    assert run(observatory.catalog('epic'))['items'] == []


def test_gibs_uses_advertised_completed_day_not_future_default(tmp_path):
    public = PublicProviders()
    public.gibs_default = "2099-01-01"
    observatory, _ = service(tmp_path, public)
    result = run(observatory.catalog('gibs'))['items'][0]
    assert result['observed_at'] is None
    assert result['released_at'] is None
    assert 'Requested composite day: 2026-11-18' in result['time_label']
    assert 'TIME=2026-11-18' in result['original_url']


def test_transient_http_failure_retries_once(tmp_path):
    calls = []
    def retry(request):
        calls.append(request)
        return httpx.Response(503 if len(calls) == 1 else 200, content=b'public response')
    observatory = Observatory(tmp_path, httpx.AsyncClient(transport=httpx.MockTransport(retry)))
    assert run(observatory.fetch('https://epic.gsfc.nasa.gov/api/natural'))[0] == b'public response'
    assert len(calls) == 2
