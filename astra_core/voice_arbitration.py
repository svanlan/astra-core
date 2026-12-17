"""Bounded metadata-only wake coordination. No audio or transcripts are accepted."""
import asyncio,time
from dataclasses import dataclass,field
from uuid import UUID,uuid4
from pydantic import BaseModel,ConfigDict,Field
from fastapi import Request
class Detection(BaseModel):
 model_config=ConfigDict(extra='forbid')
 event:UUID
 group:str=Field(default='household',pattern=r'^[A-Za-z0-9_-]{1,40}$')
 level_dbfs:float=Field(ge=-120,le=0,allow_inf_nan=False)
 priority:int=Field(default=0,ge=0,le=10,strict=True)
class Release(BaseModel):
 model_config=ConfigDict(extra='forbid')
 claim:UUID
@dataclass
class Lease:
 token:str
 group:str
 owner:str
 event:str
 expires:float
 request:str=''
@dataclass
class Round:
 closes:float
 candidates:dict=field(default_factory=dict)
 lease:Lease|None=None
class Coordinator:
 def __init__(self,window=.25,lifetime=195,microphone=lambda tid: None):
  self.microphone=microphone
  self.window,self.lifetime=window,lifetime;self.rounds={};self.leases={};self.events={}
 def prune(self):
  now=time.monotonic()
  self.leases={k:v for k,v in self.leases.items() if v.expires>now}
  self.rounds={k:v for k,v in self.rounds.items() if (v.lease is None and v.closes>now-2) or (v.lease is not None and v.lease.expires>now)}
  self.events={k:v for k,v in self.events.items() if v[0]>now-120}
 async def claim(self,terminal,event):
  self.prune();key=(terminal,str(event.event))
  if key in self.events:return self.events[key][1]
  if len(self.events)>=256:return {'accepted':False,'reason':'capacity'}
  mic=self.microphone(terminal)
  if mic and not mic['available']:return {'accepted':False,'reason':'microphone_unavailable'}
  existing=next((x for x in self.leases.values() if x.group==event.group),None)
  if existing:return {'accepted':False,'reason':'another_terminal_responding'}
  if event.group not in self.rounds and len(self.rounds)>=32:return {'accepted':False,'reason':'capacity'}
  r=self.rounds.setdefault(event.group,Round(time.monotonic()+self.window))
  if key not in r.candidates and len(r.candidates)>=16:return {'accepted':False,'reason':'capacity'}
  r.candidates[key]=(terminal,event,time.monotonic(),mic and mic["room"].casefold())
  await asyncio.sleep(max(0,r.closes-time.monotonic()))
  if r.lease is None and self.rounds.get(event.group) is not r:
   return {'accepted':False,'reason':'microphone_unavailable'}
  if r.lease is None:
   # Recheck ownership, freshness and room after the contention window.
   eligible=[]
   for candidate in r.candidates.values():
    current=self.microphone(candidate[0])
    if current and not current['available']:continue
    if (current and current['room'].casefold())==candidate[3]:eligible.append(candidate)
   if not eligible:
    self.rounds.pop(event.group)
    return {'accepted':False,'reason':'microphone_unavailable'}
   # Only real detections compete. Retain priority within 3 dB in the
   # strongest detector's room, and original arbitration for legacy leads.
   lead=max(eligible,key=lambda x:x[1].level_dbfs)
   candidates=[x for x in eligible if x[1].level_dbfs>=lead[1].level_dbfs-3
               and (lead[3] is None or x[3]==lead[3])]
   winner=min(candidates,key=lambda x:(-x[1].priority,x[2],x[0]))
   r.lease=Lease(str(uuid4()),event.group,winner[0],str(winner[1].event),time.monotonic()+self.lifetime)
   self.leases[r.lease.token]=r.lease
  lease=r.lease
  result={'accepted':lease.owner==terminal and lease.event==str(event.event),'reason':'selected' if lease.owner==terminal else 'another_terminal_selected'}
  if result['accepted']:result.update(claim=lease.token,lease_seconds=self.lifetime)
  self.events[key]=(time.monotonic(),result)
  return result
 def awaiting_transcription(self,terminal):
  self.prune()
  return any(lease.owner == terminal and not lease.request for lease in self.leases.values())
 def authorize(self,terminal,token,request):
  self.prune();lease=self.leases.get(token)
  if not lease or lease.owner!=terminal or (lease.request and lease.request!=request):return False
  lease.request=request;return True
 def release(self,terminal,token):
  lease=self.leases.get(token)
  if not lease or lease.owner!=terminal:return False
  self.leases.pop(token);self.rounds.pop(lease.group,None);return True

def install_voice_routes(app,identity,read_json,ApiError):
 def microphone(tid):
  mic=app.state.audio_endpoints.microphone(tid)
  relay=getattr(app.state,'relay',None)
  if relay and relay.microphone_blocked(tid):
   return {**(mic or {}),'available':False,'blocked':True}
  return mic
 coordinator=Coordinator(microphone=microphone)
 @app.post('/v1/voice/claim')
 async def claim(request:Request):
  terminal=await identity(request);event=await read_json(request,Detection)
  return await coordinator.claim(terminal,event)
 @app.post('/v1/voice/release')
 async def release(request:Request):
  terminal=await identity(request);change=await read_json(request,Release)
  if not coordinator.release(terminal,str(change.claim)):raise ApiError(404,'claim_missing','No active wake claim belongs to this terminal.')
  return {'status':'released'}
 return coordinator
