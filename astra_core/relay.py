"""RELAY: consent-based handoffs and live push-to-talk in the existing Core process.

Payloads and intercom audio are RAM-only; persistent activity contains metadata only.
No relay operation changes system volume or enables a microphone remotely.
"""
from __future__ import annotations
import asyncio
import base64
from collections import deque
from datetime import datetime, timezone
import json
import re
import sqlite3
import time
from typing import Annotated, Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .audio_endpoints import Destination, RoomGroup, RoomRequest
from .nexus_actions import ActionSpec
from .providers import Answer


class Permissions(BaseModel):
    model_config = ConfigDict(extra='forbid')
    enabled: bool = True
    conversation: bool = True
    content: bool = True
    playback: bool = True
    intercom: bool = True
    instant_intercom: bool = True
    announcements: bool = True
    duck_music: bool = False
    shared_timers: bool = True
    room: str = Field(default='', max_length=60)
    quiet_enabled: bool = True
    quiet_start: int = Field(default=1320, ge=0, le=1439)
    quiet_end: int = Field(default=420, ge=0, le=1439)


class RelayRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{8,80}$')
    kind: Literal['conversation', 'content', 'playback', 'intercom', 'announcement']
    # String targets retain RELAY fan-out. Structured targets select one audio endpoint per room.
    target: Annotated[str, Field(min_length=1, max_length=80)] | RoomRequest | RoomGroup
    text: str = Field(default='', max_length=600)
    instant: bool = True


class RelayControl(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['accept', 'decline', 'disconnect', 'mute', 'unmute', 'talk_start', 'talk_stop', 'speaking', 'delivered', 'completed', 'failed']


class RelaySettings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    terminal_id: str = Field(min_length=2, max_length=80)
    settings: Permissions


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Relay:
    def __init__(self, app, path, terminals, admin, memory, timezone_name='America/Chicago'):
        self.app, self.path, self.terminals, self.admin, self.memory = app, path, terminals, admin, memory
        self.zone = ZoneInfo(timezone_name)
        self.peers, self.sessions, self.audio, self.settings = {}, {}, {}, {}
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS relay_settings(terminal_id TEXT PRIMARY KEY,settings TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS relay_activity(id TEXT PRIMARY KEY,source TEXT,target TEXT,kind TEXT,status TEXT,updated_at TEXT)')
            db.execute("UPDATE relay_activity SET status='interrupted',updated_at=? WHERE status IN ('offered','preparing','ready','active','delivering')", (stamp(),))
            for tid, settings in db.execute('SELECT terminal_id,settings FROM relay_settings'):
                self.settings[tid] = Permissions.model_validate_json(settings)

    def db(self):
        return sqlite3.connect(self.path, timeout=10)

    def permission(self, tid):
        return self.settings.get(tid, Permissions())

    def quiet(self, tid):
        p = self.permission(tid)
        minute = datetime.now(self.zone).hour * 60 + datetime.now(self.zone).minute
        return p.quiet_enabled and (p.quiet_start <= minute < p.quiet_end if p.quiet_start < p.quiet_end else minute >= p.quiet_start or minute < p.quiet_end)

    def name(self, tid):
        return next((entry[0].name for key, entry in self.terminals.items() if str(key) == tid), tid[:12])

    def profile(self, tid):
        return self.admin.effective(tid)[1].profile

    def microphone_blocked(self, tid):
        if self.peers.get(tid, {}).get('sentinel'):
            return True
        return any(s['kind'] == 'intercom' and s['status'] in ('offered', 'active')
                   and tid in (s['source'], s['target']) for s in self.sessions.values())

    def eligible(self, tid, kind, incoming=False):
        p, peer = self.permission(tid), self.peers.get(tid)
        field = 'announcements' if kind == 'announcement' else kind
        if not p.enabled or not getattr(p, field):
            raise ValueError('RELAY permission disabled for ' + self.name(tid))
        if not peer or time.monotonic() - peer['seen'] > 12 or peer.get('build', 0) < 95:
            raise ValueError(self.name(tid) + ' is unavailable or needs the RELAY APK.')
        if peer.get('sentinel'):
            raise ValueError('SENTINEL has priority on ' + self.name(tid))
        if incoming and self.quiet(tid):
            raise ValueError(self.name(tid) + ' is in quiet hours.')
        return peer

    def targets(self, source, name, announcement=False):
        folded = name.strip().casefold()
        found = [str(tid) for tid, (term, _) in self.terminals.items() if str(tid) != source and (
            term.name.casefold() == folded or str(tid) == name or
            (announcement and (folded in ('all', 'all terminals', 'everywhere') or self.permission(str(tid)).room.casefold() == folded)))]
        if not found or (not announcement and len(found) != 1):
            raise ValueError('Choose a single available terminal, or a configured room for announcements.')
        return found

    def log(self, session, status):
        session['status'], session['updated'] = status, time.monotonic()
        with self.db() as db:
            db.execute('INSERT OR REPLACE INTO relay_activity VALUES(?,?,?,?,?,?)', (session['id'], session['source'], session['target'], session['kind'], status, stamp()))
            db.execute('DELETE FROM relay_activity WHERE id IN (SELECT id FROM relay_activity ORDER BY updated_at DESC LIMIT -1 OFFSET 1000)')
        if status in ('completed', 'declined', 'disconnected', 'failed', 'expired', 'interrupted'):
            if session.get('audio_room'):
                self.app.state.speech_ducking.finish(session['id'])
            session.pop('payload', None)
            self.audio.pop(session['id'], None)

    def sweep(self):
        for sid, session in list(self.sessions.items()):
            if session['status'] not in ('offered','preparing','ready','active','delivering') and time.monotonic()-session['updated']>120:
                self.sessions.pop(sid,None)
                continue
            if time.monotonic() > session['expires']:
                if session['status'] in ('offered', 'preparing', 'ready', 'active', 'delivering'):
                    self.log(session, 'expired')
                elif time.monotonic() - session['updated'] > 120:
                    self.sessions.pop(sid, None)
            elif session['status'] == 'active' and session['kind'] == 'intercom':
                if session['talker'] and time.monotonic()-session.get('last_audio',session.get('talk_started',0))>3:
                    session['talker']=''
                try:
                    self.eligible(session['source'], 'intercom')
                    self.eligible(session['target'], 'intercom')
                except ValueError:
                    self.log(session, 'disconnected')

    def command(self, tid, command, args, *, command_id=None):
        # Reuse the authenticated terminal queue and client TTL/replay guard.
        with self.db() as db:
            db.execute("INSERT INTO terminal_commands(id,terminal_id,command,args_json,status,created_at,expires_at) VALUES(?,?,?,?, 'queued',?,?)", (
                command_id or 'tcmd_' + uuid4().hex[:12], tid, command, json.dumps(args), stamp(),
                datetime.fromtimestamp(time.time() + 90, timezone.utc).isoformat(timespec='seconds')))

    def check_recipient(self, source, target, kind):
        self.eligible(target, kind, incoming=True)
        if kind != 'intercom' and self.profile(source) == 'adult' and self.profile(target) != 'adult':
            raise ValueError('Adult-profile content cannot be sent to a family-profile terminal.')

    def audio_targets(self, source, rooms, kind):
        selected, skipped = {}, []
        matches = self.app.state.audio_endpoints.resolve_rooms(UUID(source), rooms)
        for room, match in matches.items():
            if not match:
                skipped.append(f"{room or 'Local room'}: no available audio endpoint.")
                continue
            target, assigned = match
            try:
                self.check_recipient(source, target, kind)
                selected[target] = assigned
            except ValueError as exc:
                skipped.append(f"{assigned}: {exc}")
        return selected, skipped

    async def request(self, source, request):
        self.sweep()
        sid = source + ':' + request.id
        if sid in self.sessions:
            old = self.sessions[sid]
            if old['kind'] != request.kind or old['request_target'] != request.target or old.get('text','') != request.text:
                raise ValueError('RELAY request ID was reused for different content.')
            return old
        self.eligible(source, request.kind)
        audio_rooms = {}
        skipped = []
        if isinstance(request.target, (RoomRequest, RoomGroup)):
            if request.kind != 'announcement':
                raise ValueError('Audio destinations require an announcement.')
            rooms = request.target.rooms if isinstance(request.target, RoomGroup) else [request.target.room]
            audio_rooms, skipped = self.audio_targets(source, rooms, request.kind)
            targets = list(audio_rooms)
        else:
            targets = []
            for target in self.targets(source, request.target, request.kind == 'announcement'):
                try:
                    self.check_recipient(source, target, request.kind)
                    targets.append(target)
                except ValueError as exc:
                    if request.kind != 'announcement':
                        raise
                    skipped.append(str(exc))
        if not targets:raise ValueError('No eligible announcement recipients: '+'; '.join(skipped))
        if len(self.sessions) + len(targets) > 128:
            raise ValueError('RELAY capacity reached; wait for previous requests to expire.')
        if request.kind == 'intercom' and any(s['status'] in ('offered','active') and s['kind']=='intercom' and ({source, targets[0]} & {s['source'],s['target']}) for s in self.sessions.values()):
            raise ValueError('A terminal is already in a call.')
        if request.kind == 'announcement' and not request.text.strip():
            raise ValueError('An announcement needs spoken text.')
        for index, target in enumerate(targets):
            key = sid if index == 0 else sid + ':' + str(index)
            instant_call = request.kind == 'intercom' and request.instant and self.permission(target).instant_intercom
            session = {'id': key, 'source': source, 'target': target, 'kind': request.kind, 'request_target': request.target,
                       'source_profile':self.profile(source),'text': request.text, 'recipient_count':len(targets),'skipped':skipped,
                       'expires': time.monotonic()+(1800 if instant_call else 90), 'updated':time.monotonic(),
                       'muted':[], 'talker':'', 'sequence':0, 'instant': instant_call}
            if target in audio_rooms:
                session['audio_room'] = audio_rooms[target]
            self.sessions[key] = session
            if request.kind == 'conversation':
                session['payload'] = await self.app.state.relay_export(source)
            if instant_call:
                # Authorized instant-receive intercom: immediate listen-only audio on recipient,
                # receiving microphone stays hard-OFF until explicit talk_start.
                self.audio[key] = deque(maxlen=12)
                self.log(session, 'active')
            else:
                self.log(session, 'offered')
            if request.kind == 'announcement' and not self.peers[target].get('busy'):
                self.command(target,'relay_apply',{'id':key,'kind':'announcement'})
                self.log(session,'delivering')
        return self.sessions[sid]

    def session(self, sid, tid):
        self.sweep()
        session = self.sessions.get(sid)
        if not session or tid not in (session['source'], session['target']):
            raise ValueError('No RELAY session belongs to this terminal.')
        return session

    def check_profile(self,session):
        if session['kind']!='intercom' and session.get('source_profile')=='adult' and self.profile(session['target'])!='adult':
            raise ValueError('Adult-profile content cannot be sent to a family-profile terminal.')

    def check_audio_endpoint(self, session):
        # Never redirect an accepted or queued message if the room changes.
        if room := session.get('audio_room'):
            pinned = Destination(terminal=UUID(session['target']), room=room)
            if not self.app.state.audio_endpoints.resolve(pinned):
                self.log(session, 'failed')
                raise ValueError('The selected audio endpoint is no longer available.')

    def stop_ducking(self, tid):
        for session in self.sessions.values():
            if session['target'] == tid and session.get('audio_room'):
                self.app.state.speech_ducking.finish(session['id'])

    def can_duck(self, session):
        target = session['target']
        if (session['status'] != 'delivering' or not session.get('audio_room')
                or not self.permission(target).duck_music or time.monotonic() >= session['expires']):
            return False
        try:
            self.eligible(session['source'], 'announcement')
            self.check_recipient(session['source'], target, 'announcement')
            self.check_profile(session)
            self.check_audio_endpoint(session)
            return True
        except ValueError:
            return False

    async def control(self, tid, sid, action):
        s = self.session(sid, tid)
        if action == 'speaking':
            if tid != s['target'] or not self.can_duck(s):
                raise ValueError('No eligible room announcement.')
            await self.app.state.speech_ducking.begin(s, lambda: self.can_duck(s))
            return s
        if s.get('audio_room') and (action == 'disconnect' or
                (tid == s['target'] and action in ('failed', 'completed', 'delivered'))):
            # Restore even when permissions or priority changed during speech.
            task = self.app.state.speech_ducking.finish(sid)
            if task:
                await asyncio.shield(task)
        if action in ('decline','disconnect'):
            if action == 'decline' and (tid != s['target'] or s['status'] != 'offered'):
                raise ValueError('Only the recipient can decline an incoming request.')
            self.log(s, 'declined' if action == 'decline' else 'disconnected')
            return s
        if action == 'failed' and ((tid == s['source'] and s['status'] == 'preparing') or
                                   (tid == s['target'] and s['status'] in ('ready','delivering'))):
            self.log(s,'failed')
            return s
        self.eligible(s['source'],s['kind'])
        self.eligible(s['target'],s['kind'], incoming=action=='accept')
        if action == 'accept':
            self.check_profile(s)
            if tid != s['target'] or s['status'] != 'offered':
                raise ValueError('Only the recipient can accept an offered request.')
            if s['kind'] == 'intercom':
                s['expires'] = time.monotonic()+1800
                self.log(s, 'active')
                self.audio[sid] = deque(maxlen=12)
            elif s['kind'] == 'conversation':
                await self.app.state.relay_import(tid,s['payload'])
                self.command(tid,'relay_apply',{'id':sid,'kind':'conversation'})
                self.command(s['source'],'relay_stop',{'id':sid,'kind':'conversation'})
                self.log(s,'delivering')
            elif s['kind'] == 'announcement':
                self.check_audio_endpoint(s)
                self.command(tid,'relay_apply',{'id':sid,'kind':'announcement'})
                self.log(s,'delivering')
            else:
                self.command(s['source'],'relay_prepare',{'id':sid,'kind':s['kind']})
                self.log(s,'preparing')
        elif action in ('mute','unmute','talk_start','talk_stop'):
            if s['kind'] != 'intercom' or s['status'] != 'active':
                raise ValueError('No active intercom call.')
            if action == 'mute' and tid not in s['muted']: s['muted'].append(tid)
            if action == 'unmute' and tid in s['muted']: s['muted'].remove(tid)
            if action in ('mute','talk_stop') and s['talker']==tid: s['talker']=''
            if action == 'talk_start':
                if tid in s['muted'] or (s['talker'] and s['talker'] != tid):
                    raise ValueError('Microphone muted or other terminal is speaking.')
                s['talker']=tid
                s['talk_started']=time.monotonic()
                s['last_audio']=s['talk_started']
        elif action in ('delivered','completed','failed'):
            if tid != s['target'] or s['status'] not in ('delivering','ready'):
                raise ValueError('Unexpected delivery acknowledgment.')
            self.log(s,'failed' if action=='failed' else 'completed')
        else:
            raise ValueError('Unsupported RELAY control.')
        return s

    def public(self,s,tid):
        return {k:s.get(k) for k in ('id','source','target','kind','status','muted','talker','instant')} | {
            'source_name':self.name(s['source']),'target_name':self.name(s['target']),
            'incoming':s['target']==tid,'recipient_count':s.get('recipient_count',1),'skipped':s.get('skipped',[]),'text':s['text'] if s['kind']=='announcement' and tid==s['target'] and not s.get('audio_room') else ''}

    async def voice(self, tid, text, request_id):
        clean=text.strip().rstrip('.!?')
        match=re.fullmatch(r'(?:send|show) (?:this|that)(?: recipe| content| calendar)? (?:to|on) (.+)',clean,re.I)
        kind='content'
        if not match:
            match=re.fullmatch(r'(?:continue|move|transfer|send) (?:this |the |our )?conversation (?:to|on) (.+)',clean,re.I); kind='conversation'
        if not match:
            match=re.fullmatch(r'(?:move|transfer|send) (?:this |the |my )?(?:music|playback|movie|plex)(?: playback)? (?:to|on) (.+)',clean,re.I);kind='playback'
        if not match:
            match=re.fullmatch(r'(?:call|intercom) (.+)',clean,re.I);kind='intercom'
        announcement=None
        names={entry[0].name for entry in self.terminals.values()} | {p.room for p in self.settings.values() if p.room} | {'all terminals','all','everywhere'}
        for name in sorted(names,key=len,reverse=True):
            found=re.fullmatch(r'(?:announce|announcement|broadcast) to '+re.escape(name)+r'(?:\s*:\s*|\s+)(.+)',clean,re.I)
            if found:
                announcement=(name,found[1]);break
        routed = re.fullmatch(r'announce (?:here|in (.+?))\s*:\s*(.+)', clean, re.I)
        if routed:
            try:
                rooms = routed[1]
                target = (RoomGroup(rooms=[part.strip() for part in rooms.split(',')])
                          if rooms and ',' in rooms else RoomRequest(room=rooms))
            except ValueError:
                return Answer('Choose a valid room name.', 'core', 'RELAY')
            spoken, kind = routed[2], 'announcement'
        elif announcement:
            target, spoken=announcement;kind='announcement'
        elif match:
            target,spoken=match[1],''
            if kind=='content' and self.peers.get(tid,{}).get('activity','').startswith(('Music','Plex')):
                kind='playback'
        else:
            return None
        try:
            session=await self.request(tid,RelayRequest(id=request_id,kind=kind,target=target,text=spoken))
            if kind=='announcement':
                response=f"Announcement requested for {session['recipient_count']} terminal(s)."
                if session['status']=='offered': response+=' Accept it on the busy recipient when ready.'
                if session['skipped']:response+=' Some recipients were unavailable or blocked by policy.'
            else:response='Request sent to '+self.name(session['target'])+'. It needs to be accepted there.'
            return Answer(response,'core','RELAY')
        except ValueError as exc:
            return Answer(str(exc),'core','RELAY')


def install_relay(app, store, terminals, admin, memory, identity, read_json, ApiError, check_origin, require_admin, timezone_name):
    relay = Relay(app, store.path, terminals, admin, memory, timezone_name)
    app.state.relay = relay

    async def bounded_body(request, limit):
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>limit:raise ApiError(413,'relay_too_large','RELAY payload exceeds its size limit.')
            data.extend(block)
        return bytes(data)

    @app.post('/v1/relay/state', include_in_schema=False)
    async def state(request:Request):
        tid=await identity(request)
        body=await bounded_body(request,1024)
        if len(body)>1024: raise ApiError(422,'relay_invalid','Presence is too large.')
        data=json.loads(body or '{}')
        relay.peers[tid]={'seen':time.monotonic(),'sentinel':bool(data.get('sentinel',True)), 'busy':bool(data.get('busy',True)),
                          'activity':str(data.get('activity',''))[:60],'build':int(data.get('build',0))}
        relay.sweep()
        if relay.peers[tid]['sentinel']:
            relay.stop_ducking(tid)
        roster=[]
        for key,(terminal,seen) in terminals.items():
            other=str(key)
            if other==tid:continue
            p=relay.peers.get(other,{})
            timers=[]
            if relay.permission(other).enabled and relay.permission(tid).enabled and relay.permission(other).shared_timers and relay.permission(tid).shared_timers:
                timers=await asyncio.to_thread(memory.timers,other)
            roster.append({'id':other,'name':terminal.name,'online':time.monotonic()-p.get('seen',0)<12,
                           'room':relay.permission(other).room,'activity':p.get('activity',''), 'sentinel':p.get('sentinel',False),
                           'timers':timers[:8]})
        return {'peers':roster,'sessions':[relay.public(s,tid) for s in relay.sessions.values() if tid in (s['source'],s['target']) and (s['status'] in ('offered','preparing','active','ready','delivering') or time.monotonic()-s['updated']<120)],
                'settings':relay.permission(tid).model_dump()}

    @app.post('/v1/relay/request', include_in_schema=False)
    async def request_relay(request:Request):
        tid=await identity(request)
        params=await read_json(request,RelayRequest,4096)
        try:return relay.public(await relay.request(tid,params),tid)
        except ValueError as exc:raise ApiError(409,'relay_unavailable',str(exc)) from None

    @app.post('/v1/relay/session/{sid}/control', include_in_schema=False)
    async def control(request:Request,sid:str):
        tid=await identity(request);params=await read_json(request,RelayControl,1024)
        try:return relay.public(await relay.control(tid,sid,params.action),tid)
        except ValueError as exc:raise ApiError(409,'relay_unavailable',str(exc)) from None

    @app.post('/v1/relay/session/{sid}/prepared', include_in_schema=False)
    async def prepared(request:Request,sid:str):
        tid=await identity(request)
        try:
            s=relay.session(sid,tid)
            if tid!=s['source'] or s['status']!='preparing': raise ValueError('No handoff is awaiting this terminal.')
            relay.eligible(tid,s['kind']);relay.eligible(s['target'],s['kind'])
            relay.check_profile(s)
            body=await bounded_body(request,60000)
            if len(body)>60000:raise ValueError('Content exceeds handoff limit.')
            payload=json.loads(body)
            if s['kind']=='content' and (not isinstance(payload.get('visual'),dict) or payload['visual'].get('type') not in ('recipe','calendar','agenda','school','briefing','calendar_month','calendar_day','school_briefing','daily_briefing','calendar_agenda','checklist','summary')):
                raise ValueError('No supported visual content is currently displayed.')
            if s['kind']=='playback':
                if payload.get('engine') not in ('music','plex') or not payload.get('paused') or not isinstance(payload.get('position'),(int,float)):
                    raise ValueError('Source must confirm supported playback is paused before handoff.')
                if not 0<=payload['position']<=86400000:raise ValueError('Invalid playback position.')
                # No stream credentials/URLs are forwarded. Destination resolves its own stream.
                payload={k:payload[k] for k in ('engine','position','item') if k in payload}
                item=payload.get('item')
                if not isinstance(item,dict) or not re.fullmatch(r'[A-Za-z0-9_:/.-]{1,300}',str(item.get('id',''))):raise ValueError('Invalid media identity.')
                payload['item']={k:str(item[k])[:300 if k=='id' else 200] for k in ('id','title','source_name') if k in item}
            s['payload']=payload
            relay.command(s['target'],'relay_apply',{'id':sid,'kind':s['kind']})
            relay.log(s,'delivering')
            return {'ok':True}
        except (ValueError,TypeError) as exc:raise ApiError(409,'relay_unavailable',str(exc)) from None

    @app.get('/v1/relay/session/{sid}/payload', include_in_schema=False)
    async def payload(request:Request,sid:str):
        tid=await identity(request)
        try:
            s=relay.session(sid,tid)
            if tid!=s['target'] or s['status']!='delivering':raise ValueError('No incoming delivery belongs to this terminal.')
            relay.eligible(tid,s['kind'],incoming=s['kind']=='announcement')
            relay.check_profile(s)
            if s.get('audio_room'):
                relay.eligible(s['source'], 'announcement')
            relay.check_audio_endpoint(s)
            result = {'id': sid, 'kind': s['kind'],
                      'payload': {} if s['kind'] == 'conversation' else s.get('payload', {}),
                      'text': s['text'] if s['kind'] == 'announcement' else ''}
            if s.get('audio_room') and relay.permission(tid).duck_music:
                result['duck_music'] = True
            return result
        except ValueError as exc:raise ApiError(409,'relay_unavailable',str(exc)) from None

    @app.post('/v1/relay/session/{sid}/audio', include_in_schema=False)
    async def audio_send(request:Request,sid:str):
        tid=await identity(request)
        try:
            s=relay.session(sid,tid)
            relay.eligible(s['source'],'intercom');relay.eligible(s['target'],'intercom')
            if s['status']!='active' or s['talker']!=tid or tid in s['muted']:raise ValueError('Microphone is not authorized to transmit.')
            if time.monotonic()-s.get('talk_started',0)>30:
                s['talker']='';raise ValueError('Push-to-talk limit reached; release and press again.')
            data=await bounded_body(request,6400)
            if not 0<len(data)<=6400 or len(data)%2:raise ValueError('Expected bounded 16kHz mono signed 16-bit PCM.')
            s['sequence']+=1
            s['last_audio']=time.monotonic()
            relay.audio[sid].append((s['sequence'],tid,time.monotonic(),data))
            return {'sequence':s['sequence']}
        except ValueError as exc:raise ApiError(409,'relay_audio',str(exc)) from None

    @app.get('/v1/relay/session/{sid}/audio', include_in_schema=False)
    async def audio_receive(request:Request,sid:str,after:int=0):
        tid=await identity(request)
        try:
            s=relay.session(sid,tid)
            relay.eligible(tid,'intercom')
            if s['status']!='active':raise ValueError('Call is not active.')
            frames=[(seq,data) for seq,owner,at,data in relay.audio.get(sid,[]) if owner!=tid and seq>after and time.monotonic()-at<1]
            return {'sequence':s['sequence'],'pcm':base64.b64encode(b''.join(data for _,data in frames)).decode()}
        except ValueError as exc:raise ApiError(409,'relay_audio',str(exc)) from None

    async def settings(params,target,request):
        tid=params['terminal_id'];value=Permissions.model_validate(params['settings'])
        with relay.db() as db:
            db.execute('INSERT OR REPLACE INTO relay_settings VALUES (?,?)', (tid, value.model_dump_json()))
        relay.settings[tid] = value
        if not value.enabled or not value.announcements or not value.duck_music:
            relay.stop_ducking(tid)
        relay.sweep()
        return {'verified':True,'summary':'RELAY permissions and quiet hours saved.'}
    app.state.nexus_actions.register(ActionSpec('relay.settings.save','astra','sensitive',True,8,'Set terminal RELAY permissions and quiet hours',RelaySettings,settings))

    @app.get('/nexus-api/relay', include_in_schema=False)
    async def admin_state(request:Request):
        await require_admin(request)
        relay.sweep()
        with relay.db() as db:
            db.row_factory=sqlite3.Row
            history=[dict(r) for r in db.execute('SELECT * FROM relay_activity ORDER BY updated_at DESC LIMIT 100')]
        return {'terminals':[{'id':str(tid),'name':term.name,'settings':relay.permission(str(tid)).model_dump(),
                'microphone':app.state.voice_coordinator.microphone(str(tid)),
                'online':time.monotonic()-relay.peers.get(str(tid),{}).get('seen',0)<12,
                'status':{k:v for k,v in relay.peers.get(str(tid),{}).items() if k!='seen'}} for tid,(term,_) in terminals.items()],
                'ducking':{'active_outputs':len(app.state.speech_ducking.outputs),
                           'failures':app.state.speech_ducking.failures},
                'history':history,'wake_arbitration':{'active_leases':len(app.state.voice_coordinator.leases),'status':'Strongest signal selects room · one wake lease per group'},
                'audio_policy':'Push-to-talk; audio is never recorded or sent to AI; SENTINEL preempts calls; system volume is never changed.'}
    return relay
