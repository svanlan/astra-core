"""Milestone 8 integration, privacy, validated tools and durable memory regressions."""
import asyncio
import json
import sqlite3
import time
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.assistant_tools import parse_command
from astra_core.config import Config
from astra_core.conversation import bounded_context
from astra_core.engines import KokoroWorker
from astra_core.intelligence import AIConfig, Router
from astra_core.memory_ext import Store, fingerprint
from astra_core.providers import Answer, ProviderError
from astra_core.voice_worker import create_worker
from test_intelligence import Model, terminal, turn
from test_home import MockHome, register, ask


@pytest.mark.parametrize('text,name',[
 ('ASTRA, turn off the garage lights.','lighting'),('Actually, turn them back on.','lighting'),
 ('Set a 10-minute timer','timer'),('Remind me in 2 minutes to check the oven','timer'),
 ('Show me the latest Earth imagery','observatory'),('Open observatory','observatory'),
 ('Play ISS','media'),('Stop playing video','media'),('Pause radio','media'),('Next media','media'),
 ('What can you do?','health'),('Are you using local AI or GPT?','health'),
 ('Remember that I prefer concise answers','remember'),('Activate the evening scene','scene'),
 ("What's the weather?",'unavailable'),('Play my music','unavailable')])
def test_command_classification(text,name):
    assert parse_command(text).name==name


@pytest.mark.parametrize('text',['What are black holes?','Explain that in more detail.','Do not turn off the garage lights','What if I turn off the garage lights','How do I turn off the garage lights','Say "turn off the garage lights"'])
def test_not_a_deterministic_command(text):
    assert parse_command(text) is None


@pytest.fixture
def client(tmp_path):
    provider=Model('ollama')
    config=AIConfig(db=tmp_path/'memory.db')
    with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(config,provider))) as c:
        headers,_=terminal(c)
        yield c,headers,provider,config


def test_timers_persist_deduplicate_and_are_terminal_scoped(client):
    c,h,model,config=client
    request=str(uuid4())
    result=turn(c,h,'Set a 10-minute timer',request_id=request)
    assert result.status_code==200
    assert result.json()['provider']=='local_tool' and not model.calls
    assert turn(c,h,'Set a 10-minute timer',request_id=request).json()==result.json()
    assert turn(c,h,'Set a 2-minute timer',request_id=request).status_code==409
    timers=c.get('/v1/ai/timers',headers=h).json()['timers']
    assert len(timers)==1
    other,_=terminal(c,proof='c'*64)
    assert c.get('/v1/ai/timers',headers=other).json()['timers']==[]
    # New app process, same SQLite and terminal proof.
    with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(config,Model('ollama')))) as again:
        assert again.get('/v1/ai/timers',headers=h).json()['timers'][0]['id']==timers[0]['id']
        assert turn(again,h,'Set a 10-minute timer',request_id=request).json()==result.json()
    assert turn(c,h,'Set a 100-hour timer').status_code==422
    assert c.get('/v1/ai/timers').status_code==401


def test_explicit_preferences_history_search_selection_and_delete(client):
    c,h,model,config=client
    saved=turn(c,h,'Remember that I prefer concise answers').json()
    assert saved['tool']['status']=='succeeded'
    turn(c,h,'The first color is violet.')
    state=c.get('/v1/ai/state',headers=h).json();old=state['session']
    assert len(state['history'])==2
    c.post('/v1/ai/operation',headers=h,json={'action':'reset'})
    turn(c,h,'What color did I name?')
    assert not any('violet' in msg['content'] for msg in model.calls[-1][1])
    memory=c.get('/v1/ai/memory?q=violet',headers=h).json()
    assert len(memory['conversations'])==2 and memory['facts'][0]['value']=='I prefer concise answers'
    assert memory['matches'][0]['conversation_id']==old
    assert c.post('/v1/ai/memory',headers=h,json={'action':'select','id':old}).json()['session']==old
    turn(c,h,'What color did I name?')
    assert any('violet' in msg['content'] for msg in model.calls[-1][1])
    other,_=terminal(c,proof='d'*64)
    assert c.post('/v1/ai/memory',headers=other,json={'action':'delete','id':old}).status_code==404
    assert c.get('/v1/ai/memory?q=violet',headers=other).json()['matches']==[]
    assert c.post('/v1/ai/memory',headers=h,json={'action':'delete','id':old}).status_code==200
    assert not c.get('/v1/ai/memory?q=violet',headers=h).json()['matches']
    assert turn(c,h,'Remember that I prefer concise answers',request_id=saved['id']).status_code==409
    c.post('/v1/ai/memory',headers=h,json={'action':'forget_fact','name':memory['facts'][0]['name']})
    assert not c.get('/v1/ai/memory',headers=h).json()['facts']


def test_clear_history_scrubs_receipts_without_allowing_repeat(client):
    c,h,_,config=client
    result=turn(c,h,'Set a 1-minute timer').json()
    assert c.post('/v1/ai/operation',headers=h,json={'action':'clear_history'}).status_code==200
    assert turn(c,h,'Set a 1-minute timer',request_id=result['id']).status_code==409
    with sqlite3.connect(config.db) as db:
        assert db.execute('SELECT result FROM action_receipt').fetchone()[0] is None
        assert db.execute('SELECT COUNT(*) FROM assistant_timer').fetchone()[0]==1


def test_disabled_memory_does_not_create_facts_or_history(client):
    c,h,_,_=client
    prefs=c.get('/v1/ai/state',headers=h).json()['preferences'];prefs['memory_enabled']=False
    assert c.post('/v1/ai/preferences',headers=h,json=prefs).status_code==200
    result=turn(c,h,'Remember that I like orange').json()
    assert result['tool']['status']=='unavailable'
    assert c.get('/v1/ai/memory',headers=h).json()['facts']==[]
    assert c.get('/v1/ai/memory',headers=h).json()['conversations'][0]['turns']==0


def test_semantic_routing_modes_and_bounded_context_privacy(tmp_path):
    local,cloud=Model('ollama'),Model('openai')
    cfg=AIConfig(db=tmp_path/'db',cloud_enabled=True,openai_key='test-only',openai_model='test')
    router=Router(cfg,local,cloud)
    prefs={'mode':'AUTO','cloud_allowed':True,'cloud_context':True,'verbosity':'Balanced'}
    context=bounded_context([{'heard':'Local confidential topic','response':'Local reply','cloud_consent':False},{'heard':'Approved topic','response':'Approved reply','cloud_consent':True}])
    result=asyncio.run(router.answer(prefs,context,'Help me debug a program',True))
    assert result.provider=='openai'
    assert [m['content'] for m in cloud.calls[-1][1]]==['Approved topic','Approved reply','Help me debug a program']
    prefs['mode']='LOCAL_ONLY'
    assert asyncio.run(router.answer(prefs,context,'Help me debug a program',True)).provider=='ollama'
    prefs['mode']='GPT_ONLY';cloud.failure=ProviderError('down','Cloud unavailable')
    with pytest.raises(ProviderError,match='Cloud unavailable'):asyncio.run(router.answer(prefs,[], 'hello',True))
    prefs['cloud_allowed']=False
    with pytest.raises(ProviderError,match='requires cloud permission'):asyncio.run(router.answer(prefs,[], 'hello',True))


def test_local_model_capability_escalation_is_permission_gated(tmp_path):
    class Limited(Model):
        async def answer(self,*args):return Answer('__ASTRA_ESCALATE__','ollama','test')
    cloud=Model('openai');router=Router(AIConfig(db=tmp_path/'db',cloud_enabled=True,openai_key='test',openai_model='test'),Limited('ollama'),cloud)
    prefs={'mode':'AUTO','cloud_allowed':True,'verbosity':'Balanced'}
    assert asyncio.run(router.answer(prefs,[],'question',True)).provider=='openai'
    prefs['mode']='LOCAL_ONLY'
    assert 'cloud processing was not used' in asyncio.run(router.answer(prefs,[],'question',True)).text
    assert len(cloud.calls)==1


def test_grounded_lighting_followup_and_replay_after_restart(tmp_path):
    mock=MockHome();cfg=AIConfig(db=tmp_path/'db',mode='GPT_ONLY')
    model=Model('ollama')
    with TestClient(create_app(Config(api_key='test-core-token'),router=Router(cfg,model),lighting=mock.service())) as c:
        h=register(c)
        first=ask(c,h,"ASTRA, turn off the kitchen lights.")
        assert first['provider']=='local_tool' and 'confirmed' in first['response'] and not model.calls
        count=len(mock.calls)
        again=c.post('/v1/ai/turn',headers=h,json={'id':first['id'],'text':first['heard'],'allow_cloud':False})
        assert again.status_code==200 and len(mock.calls)==count
        ask(c,h,'Actually, turn them back on.')
        assert mock.calls[-1][0].endswith('/turn_on')
        assert set(mock.calls[-1][1]['entity_id'])=={'light.kitchen','light.counter'}


def test_interrupted_action_never_repeats(client):
    c,h,_,config=client
    key=str(uuid4());store=Store(config.db)
    store.begin_action(h['X-Astra-Terminal'],key,fingerprint('Set a 1-minute timer',False))
    result=turn(c,h,'Set a 1-minute timer',request_id=key)
    assert result.status_code==409 and result.json()['error']['code']=='action_uncertain'
    assert not c.get('/v1/ai/timers',headers=h).json()['timers']


def test_confirmation_owner_expiry_and_once(client):
    c,h,_,config=client;store=Store(config.db);owner=h['X-Astra-Terminal']
    key=store.pending(owner,{'name':'scene','arguments':{'id':'scene.example'}})
    other,_=terminal(c,proof='c'*64)
    assert c.post('/v1/ai/turn',headers=other,json={'id':str(uuid4()),'text':'Cancel action','confirmation':key,'confirmed':False}).status_code==409
    for expected in (200,409):
        assert c.post('/v1/ai/turn',headers=h,json={'id':str(uuid4()),'text':'Cancel action','confirmation':key,'confirmed':False}).status_code==expected
    expired=store.pending(owner,{},seconds=-1)
    with pytest.raises(ProviderError,match='expired'):store.consume_pending(owner,expired)


def test_terminal_action_ack_is_owner_scoped_and_matches_action(client):
    c,h,_,config=client;store=Store(config.db);key=str(uuid4());owner=h['X-Astra-Terminal']
    store.begin_action(owner,key,fingerprint('play iss'))
    saved={'id':key,'response':'Waiting for terminal','tool':{'name':'media','status':'pending','terminal_action':{'id':key,'action':'media_play','state':'pending','expires':time.time()+60}}}
    store.finish_action(owner,key,saved)
    other,_=terminal(c,proof='e'*64)
    assert c.post('/v1/ai/action-ack',headers=other,json={'id':key,'outcome':'playing'}).status_code==404
    assert c.post('/v1/ai/action-ack',headers=h,json={'id':key,'outcome':'opened'}).status_code==422
    result=c.post('/v1/ai/action-ack',headers=h,json={'id':key,'outcome':'playing'})
    assert result.json()['response']=='Playback started on this terminal.'
    assert c.post('/v1/ai/action-ack',headers=h,json={'id':key,'outcome':'playing'}).json()==result.json()


def test_search_escapes_sql_wildcards(client):
    c,h,_,_=client;turn(c,h,'100% ready')
    assert c.get('/v1/ai/memory?q=100%25',headers=h).json()['matches']
    assert not c.get('/v1/ai/memory?q=100_',headers=h).json()['matches']


def test_worker_validates_voice_and_proxy_audio():
    class Synth:
        def synthesize(self,text,voice,speed):return b'RIFFtestaudio'
    with TestClient(create_worker(synthesizer=Synth())) as c:
        assert c.post('/synthesize',json={'text':'Ready','voice':'am_michael','speed':1}).content.startswith(b'RIFF')
        assert c.post('/synthesize',json={'text':'Ready','voice':'../../secret','speed':1}).status_code==422
        assert c.post('/synthesize',json={'text':'Ready','speed':99}).status_code==422
    proxy=KokoroWorker('/tmp/isolated-astra.sock',httpx.MockTransport(lambda r:httpx.Response(200,content=b'RIFFtest')))
    assert proxy.synthesize('Ready','am_michael',1)==b'RIFFtest'
    with pytest.raises(ValueError):KokoroWorker('relative.sock')


def test_native_speech_thread_gate_survives_http_cancellation(tmp_path):
    import threading
    entered,release=threading.Event(),threading.Event()
    class Blocking:
        calls=0
        def synthesize(self,*args):
            self.calls+=1
            if self.calls==1:entered.set();release.wait(5)
            return b'RIFFtest'
    engine=Blocking()
    app=create_app(Config(api_key='only-for-testing'),synthesizer=engine,router=Router(AIConfig(db=tmp_path/'db'),Model('ollama')))
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test',headers={'Authorization':'Bearer only-for-testing'}) as c:
            first=asyncio.create_task(c.post('/v1/tts',json={'text':'First'}))
            for _ in range(100):
                if entered.is_set():break
                await asyncio.sleep(.01)
            assert entered.is_set()
            first.cancel()
            with pytest.raises(asyncio.CancelledError):await first
            second=await c.post('/v1/tts',json={'text':'Second'})
            assert second.status_code==503 and second.json()['error']['code']=='busy'
            assert engine.calls==1
            release.set()
            await asyncio.sleep(.08)
            assert (await c.post('/v1/tts',json={'text':'Third'})).status_code==200
    try:asyncio.run(scenario())
    finally:release.set()


def test_model_selected_timer_validates_before_execution(tmp_path):
    class Planner(Model):
        async def structured(self,instructions,messages,schema):
            return Answer(json.dumps({'action':'timer_create','target':'Oven','seconds':120}),'ollama','test')
    provider=Planner('ollama')
    with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),provider))) as c:
        h,_=terminal(c)
        result=turn(c,h,'Could you start an oven timer for two minutes?')
        assert result.status_code==200 and result.json()['tool']['name']=='timer'
        assert result.json()['tool']['timers'][0]['label']=='Oven'
        assert not provider.calls


@pytest.mark.parametrize("wire", ['{"action":"shell","target":"rm -rf /","seconds":0}', '{"action":"timer_create","target":"Oven"}'])
def test_invalid_model_plan_cannot_execute_shell_or_external_url(tmp_path, wire):
    class Planner(Model):
        async def structured(self,*args):return Answer(wire,'ollama','test')
    with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),Planner('ollama')))) as c:
        h,_=terminal(c)
        result=turn(c,h,'Could you start a timer?')
        assert result.status_code==502 and result.json()['error']['code']=='invalid_tool_plan'
        assert not c.get('/v1/ai/timers',headers=h).json()['timers']


def test_model_admission_limit_and_queue_timeout(tmp_path):
    class Slow(Model):
        async def answer(self,*args):await asyncio.sleep(2);return Answer('late','ollama','test')
    cfg=AIConfig(db=tmp_path/'db',timeout=.03,max_waiting=1)
    router=Router(cfg,Slow('ollama'))
    prefs={'mode':'LOCAL_ONLY','cloud_allowed':False,'verbosity':'Balanced'}
    async def scenario():
        first=asyncio.create_task(router.answer(prefs,[],'hello',False))
        await asyncio.sleep(.005)
        with pytest.raises(ProviderError) as error:await router.answer(prefs,[],'hello',False)
        assert error.value.code=='ai_capacity'
        with pytest.raises(ProviderError) as error:await first
        assert error.value.code=='local_timeout' and router.waiting==0
    asyncio.run(scenario())


def test_large_lighting_change_requires_confirmation(tmp_path):
    mock=MockHome()
    template=mock.lights['light.kitchen']
    import copy
    for n in range(12):
        item=copy.deepcopy(template)
        entity=f'light.extra_{n}'
        item['state']['entity_id']=entity
        item['state']['attributes']['friendly_name']=f'Extra {n}'
        # Mock registry fields are assembled from this structure by MockHome.
        mock.lights[entity]=item
    service=mock.service()
    service.config=replace(service.config,allow_lights=frozenset(mock.lights),deny_lights=frozenset())
    with TestClient(create_app(Config(api_key='test-core-token'),router=Router(AIConfig(db=tmp_path/'db'),Model('ollama')),lighting=service)) as c:
        h=register(c);answer=ask(c,h,'Turn off all lights.')
        assert answer['tool']['status']=='confirmation_required' and not mock.calls
        key=answer['tool']['confirmation']['id']
        result=c.post('/v1/ai/turn',headers=h,json={'id':str(uuid4()),'text':'Confirm action','confirmation':key,'confirmed':True})
        assert result.status_code==200 and mock.calls


def test_scene_allowlist_confirmation_and_actual_ha_result(tmp_path):
    mock=MockHome();service=mock.service();calls=[]
    service.config=replace(service.config,allow_scenes=frozenset({'scene.evening'}))
    async def choices():return [{'id':'scene.evening','name':'Evening'}]
    async def activate(entity):calls.append(entity);return {'text':'Home Assistant accepted the scene request; activation could not be confirmed.','confirmed':False}
    service.scene_choices=choices;service.activate_scene=activate
    with TestClient(create_app(Config(api_key='test-core-token'),router=Router(AIConfig(db=tmp_path/'db'),Model('ollama')),lighting=service)) as c:
        h=register(c)
        answer=ask(c,h,'Activate the evening scene.')
        assert answer['tool']['status']=='confirmation_required' and not calls
        result=c.post('/v1/ai/turn',headers=h,json={'id':str(uuid4()),'text':'Confirm action','confirmation':answer['tool']['confirmation']['id'],'confirmed':True})
        assert result.status_code==200 and result.json()['tool']['status']=='unconfirmed'
        assert calls==['scene.evening']
        ask(c,h,'Activate the unapproved scene.')
        assert calls==['scene.evening']


def test_pending_lighting_does_not_intercept_later_timer(tmp_path):
    class Planner(Model):
        async def structured(self,*args):return Answer('{"action":"timer_create","target":"Oven","seconds":120}','ollama','test')
        async def lighting_intent(self,*args):return Answer('{"action":"chat","targets":[],"exclude":[],"value":""}','ollama','test')
    mock=MockHome()
    with TestClient(create_app(Config(api_key='test-core-token'),router=Router(AIConfig(db=tmp_path/'db'),Planner('ollama')),lighting=mock.service())) as c:
        h=register(c)
        first=ask(c,h,'Turn off the kitchen lights.')
        assert first.get('lighting')
        second=ask(c,h,'Could you start an oven timer for two minutes?')
        assert second['tool']['name']=='timer' and second['tool']['timers'][0]['label']=='Oven'


def test_concurrent_terminal_api_requests_are_serialized_and_isolated(tmp_path):
    class Slow(Model):
        active=0;peak=0
        async def answer(self,instructions,messages):
            self.active+=1;self.peak=max(self.peak,self.active)
            try:
                await asyncio.sleep(.05)
                return Answer('Reply to '+messages[-1]['content'],'ollama','test')
            finally:self.active-=1
    provider=Slow('ollama');cfg=AIConfig(db=tmp_path/'db',max_local=1)
    app=create_app(Config(api_key='only-for-testing'),router=Router(cfg,provider))
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test') as c:
            headers=[]
            for _ in range(2):
                key=str(uuid4());h={'Authorization':'Bearer only-for-testing','X-Astra-Terminal':key,'X-Astra-Terminal-Secret':'a'*64}
                assert (await c.post('/v1/terminals',headers=h,json={'id':key,'name':'Fixture','profile':'Command'})).status_code==200
                headers.append(h)
            first=asyncio.create_task(c.post('/v1/ai/turn',headers=headers[0],json={'id':str(uuid4()),'text':'First private subject'}))
            await asyncio.sleep(.01)
            duplicate=await c.post('/v1/ai/turn',headers=headers[0],json={'id':str(uuid4()),'text':'Overlapping turn'})
            assert duplicate.status_code==409
            second=asyncio.create_task(c.post('/v1/ai/turn',headers=headers[1],json={'id':str(uuid4()),'text':'Second private subject'}))
            results=await asyncio.gather(first,second)
            assert all(r.status_code==200 for r in results) and provider.peak==1
            for index,h in enumerate(headers):
                history=(await c.get('/v1/ai/state',headers=h)).json()['history']
                assert len(history)==1 and history[0]['heard']==('First private subject' if index==0 else 'Second private subject')
    asyncio.run(scenario())


def test_light_count_reads_state_without_listing_or_inference(tmp_path):
    home = MockHome()
    home.lights["light.kitchen"]["state"]["state"] = "on"
    home.lights["light.living"]["state"]["state"] = "on"
    model = Model("ollama")
    config = AIConfig(db=tmp_path / "db", mode="GPT_ONLY")
    with TestClient(create_app(Config(api_key="test-core-token"),
                               router=Router(config, model), lighting=home.service())) as client:
        headers = register(client)
        result = ask(client, headers, "ASTRA, how many lights are currently on?")
        assert result["response"] == "2 lights are on. One light is unavailable."
        assert result["provider"] == "local_tool" and not model.calls and not home.calls
