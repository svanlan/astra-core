import json,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo
import pytest
from astra_core.clock import ClockStore,next_alarm
from astra_core.memory_ext import Store
from test_relay import clients

@pytest.fixture
def clock_env(clients,monkeypatch):
    now=[1900000000.0]
    import astra_core.clock as module
    monkeypatch.setattr(module.time,'time',lambda:now[0])
    return clients,now

def action(env,kind,headers=None,**fields):
    client,app,a,b,model=env
    return client.post('/v1/clock',headers=headers or a,json={'action':kind,**fields})
def snapshot(env,headers=None):return env[0].get('/v1/clock',headers=headers or env[2]).json()

def test_timer_pause_resume_add_receipts_and_owner(clock_env):
    env,now=clock_env
    timer=action(env,'timer_create',label='Garage',seconds=120).json()['timers'][0]
    now[0]+=30
    paused=action(env,'timer_pause',id=timer['id']).json()['timers'][0]
    assert paused['remaining']==90 and paused['state']=='paused'
    now[0]+=500
    assert snapshot(env)['timers'][0]['remaining']==90
    resumed=action(env,'timer_resume',id=timer['id']).json()['timers'][0]
    assert resumed['due']==now[0]+90
    rid=str(uuid4())
    extended=action(env,'timer_add',id=timer['id'],seconds=60,request_id=rid).json()['timers'][0]
    again=action(env,'timer_add',id=timer['id'],seconds=60,request_id=rid).json()['timers'][0]
    assert extended['due']==again['due']==now[0]+150
    assert action(env,'timer_cancel',headers=env[3],id=timer['id']).status_code==409
    shared=env[0].post('/v1/relay/state',headers=env[3],json={'build':98,'sentinel':False,'busy':False}).json()
    assert shared['peers'][0]['timers'][0]['id']==timer['id']
    assert action(env,'timer_cancel',id=timer['id']).json()['timers']==[]

def test_alarm_occurrences_snooze_dismiss_repeat_and_restart(clock_env):
    env,now=clock_env
    created=action(env,'alarm_save',label='Morning',hour=7,minute=30,days=[]).json()
    alarm=created['alarms'][0]
    assert alarm['enabled'] and alarm['next_due']>now[0]
    due=alarm['next_due'];now[0]=due+1
    state=snapshot(env);fired=state['alarms'][0]
    assert fired['due_event']==due and not fired['enabled']
    assert snapshot(env)['events']==state['events']
    assert action(env,'alarm_dismiss',headers=env[3],id=alarm['id'],occurrence=due).status_code==409
    snoozed=action(env,'alarm_snooze',id=alarm['id'],occurrence=due,seconds=90).json()['alarms'][0]
    assert snoozed['snooze_until']==now[0]+90 and not snoozed['due_event']
    assert action(env,'alarm_dismiss',id=alarm['id'],occurrence=due).status_code==409
    now[0]+=91
    fresh=snapshot(env)['alarms'][0]
    restored=ClockStore(Store(env[1].state.clock.memory.path),'America/Chicago')
    assert restored.state(env[2]['X-Astra-Terminal'])['alarms'][0]['due_event']==fresh['due_event']
    rid=str(uuid4())
    assert action(env,'alarm_dismiss',id=alarm['id'],occurrence=fresh['due_event'],request_id=rid).status_code==200
    assert action(env,'alarm_dismiss',id=alarm['id'],occurrence=fresh['due_event'],request_id=rid).status_code==200
    changed=action(env,'alarm_save',id=alarm['id'],label='Weekdays',hour=8,minute=15,days=[0,1,2,3,4]).json()['alarms'][0]
    now[0]=changed['next_due']+1
    recurring=snapshot(env)['alarms'][0]
    assert recurring['enabled'] and recurring['next_due']>now[0] and recurring['due_event']==changed['next_due']
    assert action(env,'alarm_delete',id=alarm['id']).json()['alarms']==[]

def test_dst_folds_and_spring_gap_are_single_occurrences():
    zone=ZoneInfo('America/Chicago')
    before=datetime(2026,11,1,0,0,tzinfo=zone).timestamp()
    due=next_alarm(before,1,30,[],zone)
    assert datetime.fromtimestamp(due,zone).fold==1
    assert next_alarm(due+1,1,30,[],zone)>due+3600
    spring=datetime(2026,3,8,0,0,tzinfo=zone).timestamp()
    assert datetime.fromtimestamp(next_alarm(spring,2,30,[],zone),zone).hour==3

def test_existing_timer_migration_preserves_data(tmp_path):
    path=tmp_path/'old.sqlite'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE terminal(id TEXT PRIMARY KEY,proof TEXT NOT NULL)')
        db.execute('INSERT INTO terminal VALUES(?,?)',('fixture','proof'))
        db.execute('CREATE TABLE assistant_timer(id TEXT PRIMARY KEY,terminal_id TEXT,label TEXT,due REAL,state TEXT,request_id TEXT,UNIQUE(terminal_id,request_id))')
        db.execute('INSERT INTO assistant_timer VALUES(?,?,?,?,?,?)',('old','fixture','Existing',9999999999,'active','request'))
    store=Store(path)
    timers=store.timers('fixture')
    assert timers[0]['id']=='old' and timers[0]['remaining']==0
    store.timers('fixture',pause='old')
    assert Store(path).timers('fixture')[0]['state']=='paused'

def test_voice_operations_share_native_timer_store(clients):
    client,app,a,b,model=clients
    def say(text):return client.post('/v1/ai/turn',headers=a,json={'id':str(uuid4()),'text':text}).json()
    assert say('start a 5 minute timer called Garage')['tool']['status']=='succeeded'
    assert say('pause the garage timer')['tool']['status']=='succeeded'
    assert snapshot(clients)['timers'][0]['state']=='paused'
    remaining=snapshot(clients)['timers'][0]['remaining']
    assert say('add 1 minute to the garage timer')['tool']['status']=='succeeded'
    assert snapshot(clients)['timers'][0]['remaining']==remaining+60
    assert say('resume the garage timer')['tool']['status']=='succeeded'
    assert say('cancel the garage timer')['tool']['status']=='succeeded'
    assert snapshot(clients)['timers']==[] and model.calls==[]

def test_clock_administration_is_locked_and_never_sets_volume(clients):
    client,app,a,b,model=clients
    assert client.get('/nexus-api/clock').status_code in (401,404)
    assert action(clients,'alarm_save',days=[7]).status_code==422
    native=Path('android/src/org/astra/terminal/ClockAlerts.java').read_text()
    assert 'USAGE_ALARM' in native and 'SENTINEL' not in native # priority uses explicit boolean, not audio control
    assert all(word not in native for word in ('setStreamVolume','adjustStreamVolume','setVolume('))
    assert 'SystemClock.elapsedRealtime()' in native and 'fired:' in native
