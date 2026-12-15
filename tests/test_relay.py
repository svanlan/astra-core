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
