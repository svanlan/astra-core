import asyncio
import json
from dataclasses import replace
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.media import MediaSources, embed_allowed, receiver_allowed
from astra_core.observatory import Observatory


class PublicMedia:
    def __init__(self):
        self.calls=[]
        self.receivers_down=False
    def __call__(self, request):
        assert 'authorization' not in request.headers
        assert 'x-astra-terminal-secret' not in request.headers
        self.calls.append(str(request.url))
        host,path=request.url.host,request.url.path
        if host=='eol.jsc.nasa.gov':return httpx.Response(200,text='<iframe src="https://www.youtube.com/embed/abcdefghijk"></iframe>')
        if host=='radiojove.gsfc.nasa.gov':
            if path.endswith('.mp3'):return httpx.Response(200,content=b'ID3test archive audio',headers={'content-type':'audio/mpeg'})
            if '/library/' in path:return httpx.Response(200,text='ufsamples.mp3 wcc0921002304utsolarburst.mp3 wcc_typeiii_21sep2000.png')
            return httpx.Response(200,text='<iframe src="https://www.youtube.com/embed/live_stream?channel=UCtawz3MnMBwjz9ShhSC0ygQ"></iframe>')
        if host=='www.youtube.com':return httpx.Response(200,json={'thumbnail_url':'https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg'})
        if host=='rag.mbo.org.au':return httpx.Response(200,text='<audio><source src="http://raps.mbo.org.au:8000/jove.ogg"></audio><img src="https://raps.mbo.org.au/archive/jove_temp_10_min.png">')
        if host=='www.aj4co.org':return httpx.Response(200,text='<a href="http://aj4co.org:88/broadwave.m3u">Audio</a>')
        if host in ('raps.mbo.org.au','aj4co.org'):
            if self.receivers_down:raise httpx.ConnectError('offline',request=request)
            if path.endswith('.m3u'):return httpx.Response(200,text='#EXTM3U\nhttp://aj4co.org:88/broadwavehigh.mp3?src=1&rate=1\n')
            return httpx.Response(200,content=b'OggS'+b'audio fixture'*300)
        if host=='www.star.nesdis.noaa.gov':
            sat=request.url.params['sat'][1:]
            return httpx.Response(200,text=' '.join(f'https://cdn.star.nesdis.noaa.gov/GOES{sat}/ABI/FD/GEOCOLOR/202632310{minute:02d}_GOES{sat}-ABI-FD-GEOCOLOR-1808x1808.jpg' for minute in (0,10)))
        raise AssertionError('Unexpected public media URL')


def run(task):return asyncio.run(task)

def setup(tmp_path, public=None):
    public=public or PublicMedia()
    obs=Observatory(tmp_path/'cache',httpx.AsyncClient(transport=httpx.MockTransport(public)))
    return MediaSources(obs),public


def test_catalog_sources_and_honest_classification(tmp_path):
    service,public=setup(tmp_path)
    result=run(service.catalog())
    by_id={source['id']:source for source in result['sources']}
    assert by_id['nasa-iss']['engine']=='youtube'
    assert by_id['nasa-iss']['classification']=='LIVE VIDEO'
    assert 'not by this catalog' in by_id['nasa-iss']['description']
    assert by_id['jove-spectrograph']['classification']=='LIVE DATA'
    assert by_id['mbo-radio']['available'] and receiver_allowed(by_id['mbo-radio']['stream_url'])
    assert not by_id['jove-solar-2000']['live']
    assert by_id['jove-solar-2000']['classification']=='RECORDED RADIO'
    assert '2000' in by_id['jove-solar-2000']['time_label']
    assert by_id['loop:goes-east']['classification']=='SATELLITE LOOP'
    assert len(by_id['loop:goes-east']['frames'])==2
    assert not by_id['vlf-pending']['available']
    assert not result['music']['enabled']
    assert result['music']['status']=='not_configured'
    count=len(public.calls)
    run(service.catalog())
    assert len(public.calls)==count


def test_unavailable_receiver_is_not_replaced_or_called_playing(tmp_path):
    public=PublicMedia();public.receivers_down=True
    service,_=setup(tmp_path,public)
    result=run(service.catalog())
    mbo=next(source for source in result['sources'] if source['id']=='mbo-radio')
    assert not mbo['available']
    assert 'unreachable' in mbo['status']
    assert mbo['stream_url']=='http://raps.mbo.org.au:8000/jove.ogg'  # Published, tryable; never called verified.
    assert 'no replacement' in mbo['status'].lower()


def test_allowlists_block_watch_urls_protected_extraction_and_ssrf():
    assert embed_allowed('https://www.youtube.com/embed/abcdefghijk')
    for url in ('https://www.youtube.com/watch?v=abcdefghijk','https://www.youtube.com.evil.invalid/embed/abcdefghijk',
                'http://www.youtube.com/embed/abcdefghijk','https://www.youtube.com/embed/abcdefghijk?cookie=bad'):
        assert not embed_allowed(url)
    assert receiver_allowed('http://raps.mbo.org.au:8000/jove.ogg')
    for url in ('http://127.0.0.1:8000/jove.ogg','http://user:secret@raps.mbo.org.au:8000/jove.ogg',
                'http://raps.mbo.org.au:80/jove.ogg','https://www.youtube.com/watch?v=abcdefghijk'):
        assert not receiver_allowed(url)


def test_recording_cache_and_bounded_fixed_endpoints(tmp_path):
    service,public=setup(tmp_path)
    data=run(service.audio('jove-solar-2000'))
    assert data.startswith(b'ID3')
    count=len(public.calls)
    assert run(service.audio('jove-solar-2000'))==data
    assert len(public.calls)==count
    assert run(service.audio('../private')) is None


def test_media_routes_use_existing_terminal_auth(tmp_path):
    service,_=setup(tmp_path)
    config=replace(Config(),api_key='synthetic-media-test-token')
    router=Router(replace(AIConfig(),db=tmp_path/'memory.sqlite3'))
    app=create_app(config,router=router,observatory=service.obs)
    headers={'Authorization':'Bearer synthetic-media-test-token','X-Astra-Terminal':str(uuid4()),'X-Astra-Terminal-Secret':'b'*64}
    with TestClient(app) as client:
        assert client.get('/v1/media/catalog').status_code==401
        assert client.get('/v1/media/catalog',headers=headers).status_code==403
        assert client.post('/v1/terminals',json={'id':headers['X-Astra-Terminal'],'name':'Test','profile':'Media'},headers=headers).status_code==200
        result=client.get('/v1/media/catalog',headers=headers)
        assert result.status_code==200
        assert result.headers['cache-control']=='no-store'
        assert not result.json()['music']['enabled']
        assert client.get('/v1/media/audio/jove-solar-2000').status_code==401
        assert client.get('/v1/media/audio/jove-solar-2000',headers=headers).content.startswith(b'ID3')
        assert client.get('/v1/media/audio/unknown',headers=headers).status_code==404


def test_video_feature_flag_also_filters_warm_cache(tmp_path, monkeypatch):
    service,_=setup(tmp_path)
    assert any(s['engine']=='youtube' for s in run(service.catalog())['sources'])
    monkeypatch.setenv('ASTRA_MEDIA_VIDEO_ENABLED','0')
    result=run(service.catalog())
    assert not any(s['engine']=='youtube' for s in result['sources'])
    assert not result['features']['youtube_embed']


def test_music_preflight_does_not_mistake_api_inventory_for_playback():
    from tools.music_assistant_preflight import inspect
    def respond(request):
        if request.url.path=='/info':return httpx.Response(200,json={'server_version':'test'})
        assert request.headers['authorization']=='Bearer synthetic-ma-token'
        return httpx.Response(200,json=[{'player_id':'test','private_cookie':'must-never-be-reported'}])
    client=httpx.Client(transport=httpx.MockTransport(respond))
    report=inspect('http://music-assistant.invalid:8095','synthetic-ma-token',client)
    assert report['registered_player_count']==1
    assert report['server_reachable']
    assert report['music_ui_must_remain_gated']
    assert not report['playback_proven']
    assert 'must-never' not in json.dumps(report)
    assert 'synthetic-ma-token' not in json.dumps(report)
