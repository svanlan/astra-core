from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4
import json
import sqlite3
import time
import pytest
from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.relay import Permissions
from test_intelligence import Model, terminal


@pytest.fixture
def clients(tmp_path):
    model=Model('ollama')
    app=create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'memory.sqlite'),model))
    with TestClient(app) as client:
        a,_=terminal(client);b,_=terminal(client)
        relay=app.state.relay
        for headers,name in ((a,'ATLAS'),(b,'SOVEREIGN')):
            tid=headers['X-Astra-Terminal']
            # Use the normal registered terminal model, preserving its UUID key.
            for key,(term,seen) in relay.terminals.items():
                if str(key)==tid: term.name=name
            relay.settings[tid]=Permissions(quiet_enabled=False)
            assert client.post('/v1/relay/state',headers=headers,json={'build':95,'sentinel':False,'busy':False}).status_code==200
        yield client,app,a,b,model


def offer(client,a,kind='intercom',target='SOVEREIGN',request_id=None,**extra):
    return client.post('/v1/relay/request',headers=a,json={'id':request_id or str(uuid4()),'kind':kind,'target':target,**extra})


def control(client,headers,sid,action):
    return client.post('/v1/relay/session/'+sid+'/control',headers=headers,json={'action':action})


def test_intercom_requires_consent_push_to_talk_and_participant_auth(clients):
    client,app,a,b,_=clients
    response=offer(client,a,instant=False);assert response.status_code==200
    sid=response.json()['id'];url='/v1/relay/session/'+sid+'/audio'
    assert client.post(url,headers=a,content=b'\0'*3200).status_code==409
    assert control(client,a,sid,'accept').status_code==409
    assert control(client,b,sid,'accept').json()['status']=='active'
    assert control(client,a,sid,'talk_start').status_code==200
    assert control(client,b,sid,'talk_start').status_code==409
    assert client.post(url,headers=a,content=b'\1\0'*1600).status_code==200
    result=client.get(url,headers=b).json()
    import base64
    assert base64.b64decode(result['pcm'])==b'\1\0'*1600
    assert client.get(url+'?after='+str(result['sequence']),headers=b).json()['pcm']==''
    assert control(client,a,sid,'mute').status_code==200
    assert client.post(url,headers=a,content=b'\0'*3200).status_code==409
    assert control(client,b,sid,'talk_start').status_code==200
    assert control(client,b,sid,'disconnect').json()['status']=='disconnected'
    assert sid not in app.state.relay.audio
    c,_=terminal(client)
    assert client.get('/v1/relay/session/'+sid+'/payload',headers=c).status_code==409


def test_conversation_handoff_uses_context_without_merging_terminal_identity(clients):
    client,app,a,b,model=clients
    first=client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':'The named project is Jupiter.'})
    assert first.status_code==200
    sid=offer(client,a,'conversation').json()['id']
    assert client.get('/v1/ai/state',headers=b).json()['history']==[]
    assert control(client,b,sid,'accept').status_code==200
    history=client.get('/v1/ai/state',headers=b).json()['history']
    assert len(history)==1 and history[0]['heard']=='The named project is Jupiter.'
    assert history[0]['local_only'] is True
    assert len(client.get('/v1/ai/state',headers=a).json()['history'])==1
    assert control(client,b,sid,'completed').status_code==200
    assert 'payload' not in app.state.relay.sessions[sid]


def test_handoff_permission_quiet_sentinel_legacy_and_duplicate_guards(clients):
    client,app,a,b,_=clients
    target=b['X-Astra-Terminal'];relay=app.state.relay
    relay.settings[target]=Permissions(intercom=False,quiet_enabled=False)
    assert offer(client,a).status_code==409
    relay.settings[target]=Permissions(quiet_start=0,quiet_end=0)
    assert offer(client,a).status_code==409
    relay.settings[target]=Permissions(quiet_enabled=False)
    relay.peers[target]['sentinel']=True
    assert offer(client,a).status_code==409
    relay.peers[target]['sentinel']=False;relay.peers[target]['build']=94
    assert offer(client,a).status_code==409
    relay.peers[target]['build']=95
    key=str(uuid4())
    first=offer(client,a,request_id=key)
    assert first.status_code==200
    assert offer(client,a,request_id=key).json()['id']==first.json()['id']
    assert offer(client,a,kind='content',request_id=key).status_code==409


def test_playback_pauses_before_target_delivery_and_never_forwards_stream_credentials(clients):
    client,app,a,b,_=clients
    sid=offer(client,a,'playback').json()['id']
    assert control(client,b,sid,'accept').json()['status']=='preparing'
    url='/v1/relay/session/'+sid+'/prepared'
    assert client.post(url,headers=b,json={}).status_code==409
    assert client.post(url,headers=a,json={'engine':'music','paused':False,'position':45000,'item':{'id':'track:123'}}).status_code==409
    result=client.post(url,headers=a,json={'engine':'music','paused':True,'position':45000,'item':{'id':'track:123','stream_url':'nested-secret'},'stream_url':'secret-token'})
    assert result.status_code==200
    payload=client.get('/v1/relay/session/'+sid+'/payload',headers=b).json()['payload']
    assert payload['position']==45000 and 'stream_url' not in payload
    assert payload['item']=={'id':'track:123'}
    with app.state.relay.db() as db:
        args=[r[0] for r in db.execute("SELECT args_json FROM terminal_commands WHERE command LIKE 'relay_%'")]
    assert all('secret-token' not in args and 'track:123' not in args for args in args)
    assert control(client,b,sid,'failed').json()['status']=='failed'


def test_announcements_rooms_shared_timers_and_voice_fast_path(clients):
    client,app,a,b,model=clients
    tid=b['X-Astra-Terminal'];app.state.relay.settings[tid]=Permissions(room='Kitchen',quiet_enabled=False)
    response=offer(client,a,'announcement',target='Kitchen',text='Dinner is ready.')
    assert response.status_code==200
    assert response.json()['status']=='delivering'
    sid=response.json()['id']
    assert client.get('/v1/relay/session/'+sid+'/payload',headers=b).json()['text']=='Dinner is ready.'
    response=client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':'Call SOVEREIGN'})
    assert response.status_code==200 and response.json()['model']=='RELAY' and model.calls==[]
    app.state.relay.memory.timers(tid,label='Kitchen timer',seconds=60,request_id=str(uuid4()))
    response=client.post('/v1/relay/state',headers=a,json={'build':95,'sentinel':False,'busy':False})
    assert response.json()['peers'][0]['timers'][0]['label']=='Kitchen timer'


def test_sentinel_and_disconnect_preempt_calls_no_audio_persistence(clients):
    client,app,a,b,_=clients
    sid=offer(client,a).json()['id'];control(client,b,sid,'accept')
    client.post('/v1/relay/state',headers=b,json={'build':95,'sentinel':True,'busy':False})
    assert app.state.relay.sessions[sid]['status']=='disconnected'
    assert sid not in app.state.relay.audio
    with app.state.relay.db() as db:
        assert db.execute('SELECT status FROM relay_activity WHERE id=?',(sid,)).fetchone()[0]=='disconnected'
        assert [r[1] for r in db.execute('PRAGMA table_info(relay_activity)')]==['id','source','target','kind','status','updated_at']


def test_adult_content_is_not_sent_to_family_and_preparation_failures_are_final(clients,monkeypatch):
    client,app,a,b,_=clients
    source=a['X-Astra-Terminal']
    admin=app.state.relay.admin
    original=admin.effective
    def effective(tid):
        rev,profile=original(tid)
        return rev,profile.model_copy(update={'profile':'adult' if tid==source else 'family'})
    monkeypatch.setattr(admin,'effective',effective)
    assert offer(client,a,'conversation').status_code==409
    assert offer(client,a,'announcement',text='Private content').status_code==409
    monkeypatch.setattr(admin,'effective',original)
    sid=offer(client,a,'content').json()['id']
    assert control(client,b,sid,'accept').status_code==200
    assert control(client,a,sid,'failed').json()['status']=='failed'


def test_lost_release_expires_floor_without_reopening_microphone(clients):
    client,app,a,b,_=clients
    sid=offer(client,a).json()['id']
    control(client,b,sid,'accept')
    control(client,a,sid,'talk_start')
    session=app.state.relay.sessions[sid]
    session['last_audio']=time.monotonic()-4
    client.post('/v1/relay/state',headers=b,json={'build':95,'sentinel':False,'busy':False})
    assert session['talker']==''
    assert client.post('/v1/relay/session/'+sid+'/audio',headers=a,content=b'\0'*3200).status_code==409
    assert control(client,b,sid,'talk_start').status_code==200
    control(client,b,sid,'disconnect')
    assert sid not in app.state.relay.audio


def test_targeted_audio_uses_one_endpoint_and_pins_delivery(clients):
    client, app, a, b, model = clients

    def announce(target):
        return offer(client, a, 'announcement', target=target, text='Dinner is ready.')

    assert announce({}).status_code == 409
    register_room(client, a, 'Office')
    register_room(client, b, 'Living Room', False)
    assert announce({'room': 'Living Room'}).status_code == 409
    assert announce({'source': b['X-Astra-Terminal']}).status_code == 422
    assert not app.state.relay.sessions

    local = announce({}).json()
    assert local['target'] == a['X-Astra-Terminal']
    assert client.get('/v1/relay/session/'+local['id']+'/payload', headers=a).json()['text'] == 'Dinner is ready.'
    assert control(client, a, local['id'], 'completed').status_code == 200

    register_room(client, b, 'Living Room')
    remote = announce({'room': ' living   ROOM '}).json()
    assert remote['target'] == b['X-Astra-Terminal'] and remote['recipient_count'] == 1
    url = '/v1/relay/session/'+remote['id']+'/payload'
    assert client.get(url, headers=a).status_code == 409
    register_room(client, b, 'Office')
    assert client.get(url, headers=b).status_code == 409
    assert app.state.relay.sessions[remote['id']]['status'] == 'failed'

    register_room(client, a, 'Office', False)
    response = client.post('/v1/ai/turn', headers=a, json={'id': str(uuid4()), 'text': 'Announce here: Hello'})
    assert response.json()['model'] == 'RELAY' and not model.calls
    session = list(app.state.relay.sessions.values())[-1]
    assert session['target'] == b['X-Astra-Terminal'] and session['text'] == 'Hello'


def register_room(client, headers, room, available=True):
    payload = dict(id=headers['X-Astra-Terminal'], name='Speaker', profile='Command',
                   audio=dict(room=room, available=available))
    assert client.post('/v1/terminals', headers=headers, json=payload).status_code == 200


def test_group_announcement_is_explicit_pinned_and_idempotent(clients):
    client, app, a, b, _ = clients
    register_room(client, a, 'Office')
    register_room(client, b, 'Living Room')
    rooms = ['Office', ' office ', 'Living   Room', 'Missing']
    request_id = str(uuid4())

    def announce():
        return offer(client, a, 'announcement', {'rooms': rooms}, request_id, text='Dinner')

    first = announce().json()
    assert first['recipient_count'] == 2 and 'Missing' in first['skipped'][0]
    assert announce().json()['id'] == first['id']
    sessions = list(app.state.relay.sessions.values())
    assert [s['audio_room'] for s in sessions] == ['Office', 'Living Room']
    register_room(client, b, 'Hall')
    assert client.get('/v1/relay/session/'+sessions[1]['id']+'/payload', headers=b).status_code == 409
    assert client.get('/v1/relay/session/'+first['id']+'/payload', headers=a).json()['text'] == 'Dinner'
    for invalid in ([], ['Office', 'office'], ['Office', ' '], ['Room'] * 17):
        assert offer(client, a, 'announcement', {'rooms': invalid}, text='Dinner').status_code == 422
    assert offer(client, a, 'intercom', {'rooms': rooms}).status_code == 409


def test_room_music_exact_group_and_policy_fallback(clients, monkeypatch):
    from astra_core import music
    client, app, a, b, _ = clients
    register_room(client, a, 'Office')
    register_room(client, b, 'Hall')
    players = [dict(player_id='a', name='Office', available=True),
               dict(player_id='b', name='Hall', available=True),
               dict(player_id='both', type='group', group_members=['a', 'b'], available=True)]
    played = []

    async def config(vault):
        return 'http://fixture', '', None

    async def command(client, url, token, name, args=None):
        if name == 'players/all':
            return players
        if name == 'player_queues/shuffle':
            app.state.relay.settings[b['X-Astra-Terminal']] = Permissions(playback=False)
            return
        assert name == 'player_queues/play_media'
        played.append(args['queue_id'])
        if args['queue_id'] == 'b':
            raise ValueError('unreachable')

    monkeypatch.setattr(music, '_ma_config', config)
    monkeypatch.setattr(music, '_ma_command', command)

    def play(**target):
        played.clear()
        return client.post('/v1/music/play', headers=a, json=dict(uri='test://track/123', **target))

    rooms = ['office', 'Hall', 'Offline']
    result = play(rooms=rooms).json()
    assert result['grouped'] and played == ['both'] and 'Offline' in result['skipped'][0]
    assert play(player_id='both').json()['grouped'] and played == ['both']
    players[1]['synced_to'] = 'a'
    assert play(rooms=rooms).json()['grouped'] and played == ['a']
    assert play(rooms=['Office', 'Offline']).status_code == 409 and not played
    players[1].pop('synced_to')
    settings = app.state.relay.settings
    target = b['X-Astra-Terminal']
    assert play(rooms=rooms, shuffle=True).json()['ok'] is False and not played
    for policy in (Permissions(quiet_start=0, quiet_end=0), Permissions(playback=False)):
        settings[target] = policy
        assert play(player_id='both').json()['rooms'] == ['Office'] and played == ['a']
    settings[target] = Permissions(quiet_enabled=False)
    register_room(client, b, 'Hall', False)
    assert play(rooms=rooms).json()['rooms'] == ['Office'] and played == ['a']
    register_room(client, b, 'Hall')
    players[2]['group_members'].append('extra')
    result = play(rooms=rooms).json()
    assert not result['grouped'] and result['rooms'] == ['Office'] and played == ['a', 'b']
    players[0]['active_group'] = 'both'
    players[1]['available'] = False
    assert play(rooms=rooms).status_code == 409 and not played
    players[0].pop('active_group')
    assert play(player_id='a').json()['ok'] and played == ['a']
    settings[a['X-Astra-Terminal']] = Permissions(playback=False)
    assert play(rooms=rooms).status_code == 409 and not played


def test_group_voice_announcement_respects_quiet_hours_and_revocation(clients):
    client, app, a, b, model = clients
    register_room(client, a, 'Office')
    register_room(client, b, 'Hall')
    relay = app.state.relay
    relay.settings[b['X-Astra-Terminal']] = Permissions(quiet_start=0, quiet_end=0)
    result = client.post('/v1/ai/turn', headers=a, json={
        'id': str(uuid4()), 'text': 'Announce in Office, Hall: Dinner'})
    assert result.json()['model'] == 'RELAY' and not model.calls
    session, = relay.sessions.values()
    assert session['audio_room'] == 'Office' and 'quiet hours' in session['skipped'][0]
    relay.settings[a['X-Astra-Terminal']] = Permissions(announcements=False, quiet_enabled=False)
    assert client.get('/v1/relay/session/'+session['id']+'/payload', headers=a).status_code == 409


@pytest.fixture
def duck_players(clients, monkeypatch):
    from astra_core import music

    client, app, a, b, _ = clients
    players = {'a': dict(name='Office', volume_level=80), 'b': dict(name='Hall', volume_level=60),
               'group': dict(type='group', group_members=['a', 'b'], playback_state='playing', volume_level=70)}
    writes = []

    async def config(vault):
        return 'http://fixture', '', None

    async def command(client, url, token, name, args=None):
        if name == 'players/all':
            return [dict(player_id=pid, available=True, **row) for pid, row in players.items()]
        assert name == 'players/cmd/volume_set'
        pid, level = args['player_id'], args['volume_level']
        writes.append((pid, level))
        players[pid]['volume_level'] = level

    monkeypatch.setattr(music, '_ma_config', config)
    monkeypatch.setattr(music, '_ma_command', command)
    for headers, room in ((a, 'Office'), (b, 'Hall')):
        register_room(client, headers, room)
        app.state.relay.settings[headers['X-Astra-Terminal']].duck_music = True
    return players, writes


def test_duck_group_only_during_targeted_speech(clients, duck_players):
    client, app, a, b, _ = clients
    players, writes = duck_players
    sid = offer(client, a, 'announcement', {'rooms': ['Office', 'Hall']}, text='Hello').json()['id']
    other = sid + ':1'
    assert client.get('/v1/relay/session/'+other+'/payload', headers=b).json()['duck_music']
    assert control(client, a, other, 'speaking').status_code == 409
    assert not writes
    assert control(client, a, sid, 'speaking').status_code == 200
    assert control(client, b, other, 'speaking').status_code == 200
    assert writes == [('a', 20), ('b', 15)]
    players['b']['volume_level'] = 51  # Physical control during speech
    assert control(client, b, other, 'completed').status_code == 200
    assert control(client, a, sid, 'failed').status_code == 200
    assert writes == [('a', 20), ('b', 15), ('a', 80)]
    assert not app.state.speech_ducking.outputs


def test_duck_overlap_disconnect_and_explicit_volume(clients, duck_players):
    client, app, a, b, _ = clients
    players, writes = duck_players

    def start():
        sid = offer(client, a, 'announcement', {'room': 'Hall'}, text='Hello').json()['id']
        assert control(client, b, sid, 'speaking').status_code == 200
        return sid

    first, second = start(), start()
    control(client, a, first, 'disconnect')
    assert writes == [('b', 15)]
    control(client, b, second, 'completed')
    assert writes[-1] == ('b', 60)
    third = start()
    assert client.post('/v1/music/control', headers=b, json={
        'player_id': 'b', 'command': 'volume_set', 'volume_level': 15}).status_code == 200
    control(client, b, third, 'failed')
    assert players['b']['volume_level'] == 15


def test_duck_sentinel_expiry_and_opt_in(clients, duck_players):
    client, app, a, b, _ = clients
    players, writes = duck_players
    tid = b['X-Astra-Terminal']
    sid = offer(client, a, 'announcement', {'room': 'Hall'}, text='Hello').json()['id']
    app.state.relay.settings[tid].duck_music = False
    assert control(client, b, sid, 'speaking').status_code == 409
    app.state.relay.settings[tid].duck_music = True
    legacy = offer(client, a, 'announcement', tid, text='Hello').json()['id']
    assert control(client, b, legacy, 'speaking').status_code == 409
    assert not writes
    assert control(client, b, sid, 'speaking').status_code == 200
    client.post('/v1/relay/state', headers=b, json={'build': 95, 'sentinel': True})
    assert control(client, b, sid, 'speaking').status_code == 409
    assert writes == [('b', 15), ('b', 60)]
    client.post('/v1/relay/state', headers=b, json={'build': 95, 'sentinel': False, 'busy': False})
    sid = offer(client, a, 'announcement', {'room': 'Hall'}, text='Hello').json()['id']
    app.state.relay.sessions[sid]['expires'] = time.monotonic() + 0.25
    assert control(client, b, sid, 'speaking').status_code == 200
    for _ in range(50):
        if len(writes) == 4:
            break
        time.sleep(0.02)
    assert writes[2:] == [('b', 15), ('b', 60)]


def test_duck_lost_volume_ack_and_transient_restore_failure(clients, duck_players, monkeypatch):
    from astra_core import music

    client, app, a, b, _ = clients
    players, writes = duck_players
    original = music._ma_command
    failed_read = False

    async def unreliable(client, url, token, name, args=None):
        nonlocal failed_read
        if name == 'players/all' and writes and not failed_read:
            failed_read = True
            raise music.httpx.ReadTimeout('Transient status failure')
        result = await original(client, url, token, name, args)
        if name == 'players/cmd/volume_set' and len(writes) == 1:
            raise music.httpx.ReadTimeout('Volume applied but reply lost')
        return result

    monkeypatch.setattr(music, '_ma_command', unreliable)
    sid = offer(client, a, 'announcement', {'room': 'Hall'}, text='Hello').json()['id']
    assert control(client, b, sid, 'speaking').status_code == 200
    assert writes == [('b', 15), ('b', 60)] and failed_read
    assert app.state.speech_ducking.failures == 1
    assert control(client, b, sid, 'completed').status_code == 200
    assert players['b']['volume_level'] == 60
