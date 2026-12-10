"""Clock controls over existing shared timers, plus terminal-owned recurring alarms."""
import asyncio
from datetime import datetime,timedelta,timezone
import hashlib,json,time
from uuid import uuid4
from zoneinfo import ZoneInfo
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,field_validator
from fastapi import Request
from .memory_ext import Store

class ClockChange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['timer_create','timer_pause','timer_resume','timer_add','timer_cancel','timer_ack','alarm_save','alarm_delete','alarm_dismiss','alarm_snooze']
    id:str=Field(default='',max_length=80)
    request_id:str=Field(default_factory=lambda:str(uuid4()),min_length=1,max_length=80)
    label:str=Field(default='Timer',min_length=1,max_length=80)
    seconds:int=Field(default=60,ge=1,le=86400)
    hour:int=Field(default=7,ge=0,le=23)
    minute:int=Field(default=0,ge=0,le=59)
    days:list[int]=Field(default_factory=list,max_length=7)
    enabled:bool=True
    occurrence:float=Field(default=0,ge=0)
    @field_validator('days')
    @classmethod
    def valid_days(cls,value):
        if any(type(day)is not int or not 0<=day<=6 for day in value):raise ValueError('Days must be Monday 0 through Sunday 6.')
        return sorted(set(value))

def next_alarm(now,hour,minute,days,zone):
    local=datetime.fromtimestamp(now,zone)
    for offset in range(9):
        day=local.date()+timedelta(days=offset)
        if days and day.weekday() not in days:continue
        wall=datetime(day.year,day.month,day.day,hour,minute,tzinfo=zone,fold=1)
        back=datetime.fromtimestamp(wall.timestamp(),zone)
        # Spring gaps move forward by the DST gap; fall folds use standard time once.
        if (back.hour,back.minute)!=(hour,minute):wall=datetime(day.year,day.month,day.day,hour,minute,tzinfo=zone,fold=0)
        if wall.timestamp()>now:return wall.timestamp()
    raise ValueError('No next alarm occurrence.')

class ClockStore:
    def __init__(self,memory,zone):
        self.memory=memory;self.zone=ZoneInfo(zone)
        with self.memory.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS clock_alarm(id TEXT PRIMARY KEY,terminal TEXT NOT NULL,label TEXT NOT NULL,hour INTEGER,minute INTEGER,days TEXT,enabled INTEGER,next_due REAL,due_event REAL DEFAULT 0,snooze_until REAL DEFAULT 0)')
            db.execute('CREATE TABLE IF NOT EXISTS clock_receipt(terminal TEXT,request_id TEXT,digest TEXT,status TEXT,PRIMARY KEY(terminal,request_id))')
    def state(self,tid):
        now=time.time();timers=self.memory.timers(tid)
        with self.memory.connect() as db:
            rows=db.execute('SELECT * FROM clock_alarm WHERE terminal=?',(tid,)).fetchall()
            for row in rows:
                if row['enabled'] and row['next_due']<=now:
                    days=json.loads(row['days'])
                    db.execute('UPDATE clock_alarm SET due_event=?,enabled=?,next_due=? WHERE id=?',(row['next_due'],bool(days),next_alarm(now,row['hour'],row['minute'],days,self.zone) if days else 0,row['id']))
                if row['snooze_until'] and row['snooze_until']<=now:
                    db.execute('UPDATE clock_alarm SET due_event=snooze_until,snooze_until=0 WHERE id=?',(row['id'],))
            alarms=[dict(r) for r in db.execute('SELECT * FROM clock_alarm WHERE terminal=? ORDER BY hour,minute,id',(tid,))]
        events=[]
        for t in timers:
            if t['state']!='paused':events.append({'uid':'timer:'+t['id']+':'+str(int(t['due']*1000)),'id':t['id'],'kind':'timer','label':t['label'],'due':t['due']})
        for a in alarms:
            a['days']=json.loads(a['days']);a['enabled']=bool(a['enabled'])
            for due,repeat in ((a['next_due'] if a['enabled'] else 0,True),(a['due_event'],False),(a['snooze_until'],False)):
                if due:events.append({'uid':'alarm:'+a['id']+':'+str(int(due*1000)),'id':a['id'],'kind':'alarm','label':a['label'],'due':due,'hour':a['hour'],'minute':a['minute'],'days':a['days'] if repeat else [],'timezone':str(self.zone)})
        return {'server_time':now,'timers':timers,'alarms':alarms,'events':events,'timezone':str(self.zone)}
    def change(self,tid,command):
        digest=hashlib.sha256(command.model_dump_json().encode()).hexdigest()
        with self.memory.connect() as db:
            row=db.execute('SELECT digest,status FROM clock_receipt WHERE terminal=? AND request_id=?',(tid,command.request_id)).fetchone()
            if row:
                if row['digest']!=digest:raise ValueError('Request ID belongs to another Clock action.')
                if row['status']!='done':raise ValueError('Previous action outcome is uncertain. Refresh before repeating it.')
                return self.state(tid)
            db.execute('INSERT INTO clock_receipt VALUES(?,?,?,?)',(tid,command.request_id,digest,'started'))
        if command.action.startswith('timer_'):
            action=command.action[6:]
            if action=='create':self.memory.timers(tid,label=command.label,seconds=command.seconds,request_id=command.request_id)
            else:
                if not any(t['id']==command.id for t in self.memory.timers(tid)):raise ValueError('No matching timer belongs to this terminal.')
                args={('acknowledge' if action=='ack' else 'add' if action=='add' else action):command.id}
                if action=='add':args['extra_seconds']=command.seconds
                self.memory.timers(tid,**args)
        else:
            with self.memory.connect() as db:
                alarm=db.execute('SELECT * FROM clock_alarm WHERE id=? AND terminal=?',(command.id,tid)).fetchone()
                if command.action=='alarm_save':
                    if command.id and not alarm:raise ValueError('No matching alarm belongs to this terminal.')
                    if not alarm and db.execute('SELECT COUNT(*) FROM clock_alarm WHERE terminal=?',(tid,)).fetchone()[0]>=32:raise ValueError('At most 32 alarms per terminal.')
                    key=command.id or str(uuid4())
                    due=next_alarm(time.time(),command.hour,command.minute,command.days,self.zone) if command.enabled else 0
                    db.execute('INSERT OR REPLACE INTO clock_alarm VALUES(?,?,?,?,?,?,?,?,0,0)',(key,tid,command.label,command.hour,command.minute,json.dumps(command.days),command.enabled,due))
                elif not alarm:raise ValueError('No matching alarm belongs to this terminal.')
                elif command.action=='alarm_delete':db.execute('DELETE FROM clock_alarm WHERE id=? AND terminal=?',(command.id,tid))
                elif command.occurrence and command.occurrence==alarm['due_event']:
                    db.execute('UPDATE clock_alarm SET due_event=0,snooze_until=? WHERE id=? AND terminal=?',(time.time()+command.seconds if command.action=='alarm_snooze' else 0,command.id,tid))
                else:raise ValueError('This alarm occurrence is no longer pending. Refresh its state.')
        with self.memory.connect() as db:
            db.execute("UPDATE clock_receipt SET status='done' WHERE terminal=? AND request_id=?",(tid,command.request_id))
            db.execute('DELETE FROM clock_receipt WHERE terminal=? AND rowid NOT IN (SELECT rowid FROM clock_receipt WHERE terminal=? ORDER BY rowid DESC LIMIT 2000)',(tid,tid))
        return self.state(tid)

def install_clock(app,router,identity,read_json,ApiError,zone,check_origin,require_admin):
    clock=ClockStore(Store(router.config.db),zone);app.state.clock=clock
    @app.get('/v1/clock',include_in_schema=False)
    async def state(request:Request):return await asyncio.to_thread(clock.state,await identity(request))
    @app.post('/v1/clock',include_in_schema=False)
    async def change(request:Request):
        tid=await identity(request);params=await read_json(request,ClockChange,4096)
        try:return await asyncio.to_thread(clock.change,tid,params)
        except ValueError as exc:raise ApiError(409,'clock_action',str(exc)) from None
    @app.get('/nexus-api/clock',include_in_schema=False)
    async def administration(request:Request):
        check_origin(request);await require_admin(request)
        return {'terminals':[{'id':str(tid),'name':entry[0].name,'clock':await asyncio.to_thread(clock.state,str(tid))} for tid,entry in app.state.relay.terminals.items()]}
    @app.post('/nexus-api/clock/{terminal}',include_in_schema=False)
    async def administration_change(request:Request,terminal:str):
        check_origin(request);await require_admin(request)
        if not any(str(tid)==terminal for tid in app.state.relay.terminals):raise ApiError(404,'terminal_missing','Unknown terminal.')
        params=await read_json(request,ClockChange,4096)
        try:return await asyncio.to_thread(clock.change,terminal,params)
        except ValueError as exc:raise ApiError(409,'clock_action',str(exc)) from None
