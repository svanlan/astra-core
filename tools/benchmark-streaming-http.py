#!/usr/bin/env python3
"""Comparable real HTTP before/after latency, with isolated synthetic conversations."""
import argparse,json,sys,time,tempfile,socket,threading,statistics,math
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--stream',action='store_true');p.add_argument('--samples',type=int,default=20);a=p.parse_args();sys.path.insert(0,str(a.source))
import uvicorn,httpx
from uuid import uuid4
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router
from astra_core.home.client import HomeConfig,HomeAssistant
from astra_core.home.lighting import Lighting

def stats(xs):
 xs=sorted(xs);return {'samples':len(xs),'p50_seconds':statistics.median(xs),'p95_seconds':xs[math.ceil(.95*len(xs))-1] if len(xs)>=20 else None,'min_seconds':xs[0],'max_seconds':xs[-1]}
with tempfile.TemporaryDirectory(prefix='astra-http-benchmark-') as work:
 ai=AIConfig(db=Path(work)/'db',mode='LOCAL_ONLY',ollama_url='http://127.0.0.1:11434',ollama_model='qwen3:4b-instruct-2507-q4_K_M',timeout=90)
 home=HomeConfig();app=create_app(Config(api_key='synthetic-benchmark-only'),router=Router(ai),lighting=Lighting(home,HomeAssistant(home)))
 sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False,loop='asyncio'));thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start()
 for _ in range(100):
  if server.started:break
  time.sleep(.02)
 assert server.started
 terminal=str(uuid4());headers={'Authorization':'Bearer synthetic-benchmark-only','X-Astra-Terminal':terminal,'X-Astra-Terminal-Secret':'d'*64}
 first=[];full=[];rows=[];fast=[]
 try:
  with httpx.Client(base_url=f'http://127.0.0.1:{port}',headers=headers,timeout=120,trust_env=False) as client:
   client.post('/v1/terminals',json={'id':terminal,'name':'Synthetic HTTP benchmark','profile':'Command'}).raise_for_status()
   prefs=client.get('/v1/ai/state').json()['preferences'];prefs.update(mode='LOCAL_ONLY',memory_enabled=False,verbosity='Concise');client.post('/v1/ai/preferences',json=prefs).raise_for_status()
   for index in range(a.samples+1):
    text='What is a neutron star? Answer in two sentences.';payload={'id':str(uuid4()),'text':text,'allow_cloud':False};start=time.perf_counter();initial=None;answer=''
    with client.stream('POST','/v1/ai/turn/stream' if a.stream else '/v1/ai/turn',json=payload) as response:
     response.raise_for_status()
     if a.stream:
      for line in response.iter_lines():
       if not line:continue
       event=json.loads(line)
       if event['type']=='delta' and event['text'] and initial is None:initial=time.perf_counter()-start
       if event['type']=='error':raise RuntimeError(event['error']['code'])
       if event['type']=='final':answer=event['turn']['response']
     else:
      data=b''.join(response.iter_bytes());initial=time.perf_counter()-start;answer=json.loads(data)['response']
    complete=time.perf_counter()-start
    assert answer and initial is not None
    if index: first.append(initial);full.append(complete);rows.append({'first_text_seconds':initial,'complete_seconds':complete,'reply_characters':len(answer)})
    print(('stream' if a.stream else 'buffered'),index,round(initial,3),round(complete,3),flush=True)
   if a.stream:
    for _ in range(a.samples):
     start=time.perf_counter();r=client.post('/v1/ai/turn',json={'id':str(uuid4()),'text':"What's the time?",'allow_cloud':False});r.raise_for_status();assert r.json()['provider']=='local_tool';fast.append(time.perf_counter()-start)
 finally:server.should_exit=True;thread.join(10)
 report={'source':str(a.source),'streamed':a.stream,'scope':'Actual loopback HTTP on the Ryzen, identical prompts and unchanged model settings, isolated synthetic database','first_text':stats(first),'complete':stats(full),'samples':rows}
 if fast:report['deterministic_clock_full_http']=stats(fast)
 a.output.write_text(json.dumps(report,indent=2)+'\n')
