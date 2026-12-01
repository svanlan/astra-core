#!/usr/bin/env python3
"""Bounded synthetic checks against installed Core; credentials never leave this process."""
import argparse,concurrent.futures,json,math,statistics,time
from pathlib import Path
from uuid import uuid4
import httpx,sys
sys.path.insert(0,str(Path.cwd()))
from astra_core.config import Config
p=argparse.ArgumentParser();p.add_argument('--fixture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
config=Config.from_env();terminal=str(uuid4());headers={'Authorization':'Bearer '+config.api_key,'X-Astra-Terminal':terminal,'X-Astra-Terminal-Secret':uuid4().hex+uuid4().hex}
def stats(xs):
 xs=sorted(xs);return dict(samples=len(xs),p50_seconds=statistics.median(xs),p95_seconds=xs[math.ceil(.95*len(xs))-1] if len(xs)>=20 else None,min_seconds=xs[0],max_seconds=xs[-1])
report={'scope':'Installed Ubuntu Core; synthetic audio and isolated benchmark terminal, no user conversations read','stt':{},'tts':{}}
with httpx.Client(base_url='http://127.0.0.1:8765',headers=headers,timeout=120,trust_env=False) as client:
 client.post('/v1/terminals',json={'id':terminal,'name':'M8.5 synthetic acceptance','profile':'Command'}).raise_for_status()
 prefs=client.get('/v1/ai/state').json()['preferences'];prefs.update(mode='LOCAL_ONLY',cloud_allowed=False,memory_enabled=False,verbosity='Concise');client.post('/v1/ai/preferences',json=prefs).raise_for_status()
 for hint in ['auto','en']:
  rows=[];first=None;span=None
  for i in range(21):
   start=time.perf_counter();r=client.post('/v1/stt',headers={'Content-Type':'audio/wav','X-Astra-Transcription-Language':hint},content=a.fixture.read_bytes());r.raise_for_status();elapsed=time.perf_counter()-start
   if not i:first=elapsed
   else:rows.append(elapsed)
   span=r.headers.get('server-timing')
  report['stt'][hint]={**stats(rows),'first_request_seconds':first,'last_server_timing':span}
 tts=[]
 for i in range(21):
  start=time.perf_counter();r=client.post('/v1/tts',json={'text':'ASTRA is ready.','voice':config.default_voice,'speed':1.0});r.raise_for_status();assert r.content.startswith(b'RIFF');elapsed=time.perf_counter()-start
  if i:tts.append(elapsed)
  else:report['tts']['first_request_seconds']=elapsed
 report['tts'].update(stats(tts))
 routing=[]
 for _ in range(20):
  start=time.perf_counter();r=client.post('/v1/ai/turn',json={'id':str(uuid4()),'text':"What's the time?"});r.raise_for_status();assert r.json()['provider']=='local_tool';routing.append(time.perf_counter()-start)
 report['clock']=stats(routing)
 lights=client.get('/v1/home/lights');lights.raise_for_status();items=lights.json();report['home']={'allowlisted_lights':len(items),'available_lights':sum(x['available'] for x in items),'garage_lights':sum('garage' in (x.get('area_name') or '').lower() or 'garage' in x['name'].lower() for x in items)}
 def one(prompt,active=client):
  start=time.perf_counter();first=None;final=None
  with active.stream('POST','/v1/ai/turn/stream',json={'id':str(uuid4()),'text':prompt,'allow_cloud':False}) as response:
   response.raise_for_status()
   for line in response.iter_lines():
    event=json.loads(line)
    if event['type']=='delta' and first is None:first=time.perf_counter()-start
    if event['type']=='error':raise RuntimeError(event['error']['code'])
    if event['type']=='final':final=event['turn']
  assert final and final['provider']=='ollama'
  return {'first_text_seconds':first,'complete_seconds':time.perf_counter()-start,'timings':final.get('timings',{})}
 report['installed_ai']=[one('What is a neutron star? Answer in two sentences.') for _ in range(3)]
 # Same physical server, two concurrent authenticated client requests; not two Fire microphones.
 second=str(uuid4())
 with httpx.Client(base_url='http://127.0.0.1:8765',headers={**headers,'X-Astra-Terminal':second},timeout=120,trust_env=False) as client2:
  client2.post('/v1/terminals',json={'id':second,'name':'M8.5 second synthetic terminal','profile':'Command'}).raise_for_status()
  client2.post('/v1/ai/preferences',json=prefs).raise_for_status()
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   report['two_concurrent_requests']=list(pool.map(lambda item:one(item[0],item[1]),[('Explain a black hole in one sentence.',client),('Explain a comet in one sentence.',client2)]))
  client2.post('/v1/ai/operation',json={'action':'clear_history'}).raise_for_status()
 client.post('/v1/ai/operation',json={'action':'clear_history'}).raise_for_status()
a.output.write_text(json.dumps(report,indent=2)+'\n');print('Completed synthetic installed-Core checks without disclosing credentials or user history.')
