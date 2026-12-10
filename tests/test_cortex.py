import json
import sqlite3
import time
from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi.responses import JSONResponse
from astra_core.cortex import Cortex, Plan, Step
from test_relay import clients

@pytest.fixture
def env(clients):
    client, app, a, b, model = clients
    for h in (a,b):client.post('/v1/relay/state',headers=h,json={'build':97,'sentinel':False,'busy':False})
    return clients

def call(env, action, key='', text='', headers=None, **extra):
    return env[0].post('/v1/cortex/control',headers=headers or env[2],json={'action':action,'id':key,'text':text,**extra})

def state(env,key):return call(env,'state',key).json()['plan']

def wait_status(env,key,statuses):
    deadline=time.monotonic()+4
    while time.monotonic()<deadline:
        run=state(env,key)
        if run['status'] in statuses:return run
        time.sleep(.03)
    raise AssertionError(run)

def planned(env,text='system status then start a 5 minute timer called CORTEX fixture'):
    r=call(env,'plan',text=text)
    assert r.status_code==200,r.text
    return r.json()['plan']['id']

def model_plan(env,steps):
    async def structured(*args):return SimpleNamespace(text=Plan(title='Fixture plan',steps=steps).model_dump_json())
    env[4].structured=structured
    return planned(env,'Plan the requested conditional fixture task')

def test_review_execution_receipts_replay_and_ownership(env):
    client,app,a,b,model=env
    rid=str(uuid4());text='system status then start a 5 minute timer called CORTEX fixture'
    key=call(env,'plan',text=text,request_id=rid).json()['plan']['id']
    assert state(env,key)['status']=='planned'
    assert client.get('/v1/ai/timers',headers=a).json()['timers']==[]
    assert call(env,'state',key,headers=b).status_code==409
    assert call(env,'start',key).status_code==200
    assert wait_status(env,key,{'succeeded'})['steps'][1]['status']=='succeeded'
    assert len(client.get('/v1/ai/timers',headers=a).json()['timers'])==1
    assert call(env,'start',key).status_code==409
    assert call(env,'plan',text=text,request_id=rid).json()['plan']['id']==key
    assert model.calls==[]

def test_rejects_shell_volume_cycles_unknown_workflows_duplicates(env):
    engine=env[1].state.cortex
    for steps in ([Step(text='run shell rm -rf /')],[Step(text='set volume to 100')],
                  [Step(text='system status',depends_on=[0])],
                  [Step(text='system status'),Step(text='system status')],
                  [Step(kind='workflow',text='restart-everything')]):
        with pytest.raises(ValueError):engine.validate(Plan(title='Unsafe',steps=steps))
    assert call(env,'plan',text='Get the garage ready').status_code==409

def test_failures_skip_dependents_and_explicit_failure_branch(env):
    key=model_plan(env,[Step(kind='recipe',text='show me nonexistent fixture recipe'),
        Step(text='start a 5 minute timer called Must not run',depends_on=[0]),
        Step(text='start a 5 minute timer called Fallback',if_step=0,if_status='failed')])
    call(env,'start',key)
    run=wait_status(env,key,{'partial'})
    assert [s['status'] for s in run['steps']]==['failed','skipped','succeeded']
    timers=env[0].get('/v1/ai/timers',headers=env[2]).json()['timers']
    assert [t['label'] for t in timers]==['fallback']
    assert env[4].calls==[]

def test_sensitive_step_confirmation_is_not_plan_approval(env):
    calls=[]
    async def complete(request,tid,turn,**kwargs):
        calls.append(turn)
        tool={'status':'succeeded'} if turn.confirmed else {'status':'confirmation_required','confirmation':{'id':str(uuid4())}}
        return JSONResponse({'response':'Scene fixture','tool':tool})
    env[1].state.conversation_service['complete_turn']=complete
    key=planned(env,'activate fixture scene');call(env,'start',key)
    wait_status(env,key,{'awaiting_confirmation'})
    assert not calls[0].confirmed and call(env,'start',key).status_code==409
    assert call(env,'confirm',key).status_code==200
    wait_status(env,key,{'succeeded'})
    assert len(calls)==2 and calls[1].confirmed and calls[1].confirmation

def test_playback_requires_real_matching_ack_before_next_step(env):
    client,app,a,b,model=env
    async def catalog():return {'sources':[{'id':'nasa-iss','available':True,'engine':'video'}]}
    app.state.conversation_service['tools'].media=SimpleNamespace(catalog=catalog)
    key=planned(env,'play iss then start a 5 minute timer called After playback');call(env,'start',key)
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        run=state(env,key)
        if run.get('pending_turn'):break
        time.sleep(.02)
    turn=run['pending_turn'];assert run['steps'][1]['status']=='pending'
    assert client.post('/v1/ai/action-ack',headers=b,json={'id':turn['id'],'outcome':'playing'}).status_code==404
    assert client.post('/v1/ai/action-ack',headers=a,json={'id':turn['id'],'outcome':'paused'}).status_code==422
    assert client.post('/v1/ai/action-ack',headers=a,json={'id':turn['id'],'outcome':'playing'}).status_code==200
    wait_status(env,key,{'succeeded'})

def test_cancel_sentinel_and_admin_gates(env):
    key=model_plan(env,[Step(kind='workflow',text='plex-remote-access-check'),Step(text='start a 5 minute timer called Unwanted',depends_on=[0])])
    call(env,'start',key);wait_status(env,key,{'awaiting_admin'})
    assert call(env,'cancel',key).json()['plan']['status']=='cancelled'
    assert call(env,'start',key).status_code==409
    key=planned(env)
    client,app,a,b,model=env
    client.post('/v1/relay/state',headers=a,json={'build':97,'sentinel':True,'busy':False})
    assert call(env,'start',key).status_code==409
    assert client.get('/v1/ai/timers',headers=a).json()['timers']==[]
    assert client.get('/nexus-api/cortex').status_code in (403,404)

def test_routines_modify_privacy_and_restart(env):
    client,app,a,b,model=env
    key=planned(env);assert call(env,'save',key,text='Movie night').status_code==200
    routine=call(env,'state').json()['routines'][0];rid=str(uuid4())
    result=call(env,'routine',routine['id'],request_id=rid).json()['plan']
    assert call(env,'routine',routine['id'],request_id=rid).json()['plan']['id']==result['id']
    modified=call(env,'modify',result['id'],text='system status then show timers').json()['plan']
    assert state(env,result['id'])['status']=='cancelled'
    assert call(env,'save',modified['id'],text='Movie night').status_code==200
    assert len(call(env,'state').json()['routines'])==1
    run=app.state.cortex.runs[modified['id']];run['status']='running';app.state.cortex.persist(run)
    recovered=Cortex(app,app.state.cortex.path,app.state.cortex.admin,app.state.cortex.router,app.state.cortex.error)
    assert recovered.get(a['X-Astra-Terminal'],modified['id'])['status']=='interrupted'
    client.post('/v1/ai/preferences',headers=a,json={'memory_enabled':False})
    private=planned(env,'start a 5 minute timer called PRIVATE_CORTEX_MARKER then show timers')
    assert call(env,'save',private,text='Private routine').status_code==409
    with sqlite3.connect(app.state.cortex.path) as db:stored=db.execute('SELECT data FROM cortex_runs WHERE id=?',(private,)).fetchone()[0]
    assert 'private_cortex_marker' not in stored.lower()
    assert call(env,'state',private,headers=b).status_code==409

def test_conversational_routines_preserve_simple_fast_commands(env):
    client,app,a,b,model=env
    def say(text):return client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':text})
    r=say('Create routine Movie night: system status then show timers')
    assert r.status_code==200 and r.json()['model']=='CORTEX'
    assert say('Run routine Movie night').json()['tool']['plan_id']
    assert say('Modify routine Movie night: system status then light status').json()['model']=='CORTEX'
    assert say('What time is it?').json()['model']=='astra-tools'
    assert model.calls==[]

def test_cancel_while_waiting_terminal_prevents_dependent_action_even_when_disabled(env):
    client,app,a,b,model=env
    async def catalog():return {'sources':[{'id':'nasa-iss','available':True,'engine':'video'}]}
    app.state.conversation_service['tools'].media=SimpleNamespace(catalog=catalog)
    key=planned(env,'play iss then start a 5 minute timer called Cancelled fixture');call(env,'start',key)
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        run=state(env,key)
        if run.get('pending_turn'):break
        time.sleep(.02)
    from astra_core.cortex import Permissions
    app.state.cortex.permissions[a['X-Astra-Terminal']]=Permissions(enabled=False)
    cancelled=call(env,'cancel',key)
    assert cancelled.status_code==200 and cancelled.json()['plan']['status']=='cancelled'
    time.sleep(.6)
    assert client.get('/v1/ai/timers',headers=a).json()['timers']==[]
    assert not state(env,key).get('pending_turn')

def test_nexus_uses_existing_admin_auth_and_registered_workflow(env,monkeypatch):
    from fastapi.testclient import TestClient
    import astra_core.nexus_admin as admin_module
    from astra_core.nexus_actions import ActionSpec
    client,app,a,b,model=env
    headers={'Host':'127.0.0.1:8766','Origin':'http://127.0.0.1:8766'}
    client._transport.client=('127.0.0.1',50000)
    browser=client
    assert browser.get('/nexus-api/cortex',headers=headers).status_code==401
    assert browser.put('/nexus-api/cortex/permissions/'+a['X-Astra-Terminal'],headers=headers,json={'enabled':False}).status_code==401
    async def fixture_unlocked(request):return request.headers.get('X-Fixture-Admin')=='yes'
    monkeypatch.setattr(admin_module,'terminal_unlocked',fixture_unlocked)
    authorized={**headers,'X-Fixture-Admin':'yes'}
    assert browser.get('/nexus-api/cortex',headers=authorized).status_code==200
    calls=[]
    async def workflow(params,target,request):
        calls.append(params['workflow_id']);return {'verified':True,'summary':'Fixture diagnostic passed.'}
    spec=app.state.nexus_actions._specs['workflow.run']
    app.state.nexus_actions.register(ActionSpec(spec.name,spec.category,spec.risk_tier,spec.confirmation_required,spec.timeout_sec,spec.description,spec.param_model,workflow))
    key=model_plan(env,[Step(kind='workflow',text='plex-remote-access-check')])
    call(env,'start',key);wait_status(env,key,{'awaiting_admin'})
    assert calls==[]
    r=browser.post('/nexus-api/cortex/control',headers=authorized,json={'action':'start','id':key,'terminal':a['X-Astra-Terminal']})
    assert r.status_code==200,r.text
    wait_status(env,key,{'succeeded'})
    assert calls==['plex-remote-access-check']
    r=browser.put('/nexus-api/cortex/permissions/'+a['X-Astra-Terminal'],headers=authorized,json={'enabled':False})
    assert r.status_code==200
    assert call(env,'plan',text='system status').status_code==409
    assert call(env,'state',key).status_code==200

def test_local_context_planning_and_ordinary_and_compounds(env):
    client,app,a,b,model=env
    captured=[]
    async def structured(instructions,messages,schema):
        captured.append(messages)
        return SimpleNamespace(text=Plan(title='Context task',steps=[Step(text='system status')]).model_dump_json())
    model.structured=structured
    r=client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':'Plan a contextual fixture task','visual_context':'PRIVATE_DISPLAY_REFERENCE'})
    assert r.status_code==200 and r.json()['model']=='CORTEX'
    assert 'PRIVATE_DISPLAY_REFERENCE' in str(captured)
    r=client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':'system status and start a 5 minute timer called Compound'})
    assert r.status_code==200 and r.json()['model']=='CORTEX'
    assert client.get('/v1/ai/timers',headers=a).json()['timers']==[]

def test_dropped_model_conditions_are_rejected_and_common_result_branches_are_deterministic(env):
    text='Turn on the garage lights, then start a five minute timer only if the lights succeeded. If the lights fail, check system status instead.'
    plan=Cortex.conditional(text)
    assert plan is not None
    assert [(s.if_step,s.if_status) for s in plan.steps]==[(None,'succeeded'),(0,'succeeded'),(0,'failed')]
    Cortex.validate_conditions(text,plan)
    bad=Plan(title='Lost conditions',steps=[Step(text='turn on garage lights'),Step(text='start 5 minute timer')])
    with pytest.raises(ValueError):Cortex.validate_conditions(text,bad)
    with pytest.raises(ValueError):Cortex.validate_conditions('Turn on garage lights if the door is closed',bad)
    key=planned(env,text)
    assert state(env,key)['steps'][1]['if_step']==0
    assert env[4].calls==[]
