#!/usr/bin/env python3
"""Same-condition synthetic pipeline measurements; production conversations are never read."""
import argparse,asyncio,io,json,statistics,sys,tempfile,time,urllib.request,wave
from dataclasses import replace
from pathlib import Path
from uuid import uuid4
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',type=Path,default=Path.cwd());p.add_argument('--output',type=Path,required=True)
p.add_argument('--samples',type=int,default=20);p.add_argument('--ollama-url',default='http://127.0.0.1:18770');p.add_argument('--label',default='baseline')
a=p.parse_args();sys.path.insert(0,str(a.source))
import httpx
from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router,SYSTEM_PROMPT
from astra_core.assistant_tools import parse_command
from astra_core.home.client import HomeConfig,HomeAssistant
from astra_core.home.lighting import Lighting
from astra_core.engines import Whisper,KokoroWorker

def stats(values):
 values=sorted(values);n=len(values)
 return {'samples':n,'p50_seconds':statistics.median(values),'p95_seconds':values[max(0,__import__('math').ceil(.95*n)-1)] if n>=20 else None,'min_seconds':values[0],'max_seconds':values[-1]}
report={'label':a.label,'hardware':'AMD Ryzen 7 6800H / Ubuntu / CPU','samples':a.samples,'synthetic_only':True,'capture':'Manual push-to-talk in baseline; no automatic endpoint','first_audible_seconds':None,'first_audible_note':'Requires native tablet playback instrumentation; HTTP completion is not acoustic output.'}
cfg=replace(AIConfig.from_env(),db=Path('/tmp/unused-benchmark.db'),ollama_url=a.ollama_url,cloud_enabled=False,openai_key='',mode='LOCAL_ONLY')
router=Router(cfg)
provider=router.local
calls=[]
original=provider._request
async def request(method,path,**kwargs):
 start=time.perf_counter();data=await original(method,path,**kwargs)
 row={'path':path,'seconds':time.perf_counter()-start}
 if method=='POST':
  row.update({k:data.get(k) for k in ['load_duration','prompt_eval_duration','eval_duration','prompt_eval_count','eval_count']})
  row['prompt_characters']=sum(len(m.get('content','')) for m in kwargs.get('json',{}).get('messages',[]))
 calls.append(row);return data
provider._request=request
prompt='What is a neutron star? Answer in two sentences.'
with tempfile.TemporaryDirectory(prefix='astra-perf-') as work:
 cfg=replace(cfg,db=Path(work)/'conversation.db');router.config=cfg
 home=HomeConfig()
 with TestClient(create_app(Config(api_key='synthetic-benchmark-only'),router=router,lighting=Lighting(home,HomeAssistant(home)))) as client:
  terminal=str(uuid4());headers={'Authorization':'Bearer synthetic-benchmark-only','X-Astra-Terminal':terminal,'X-Astra-Terminal-Secret':'e'*64}
  client.post('/v1/terminals',headers=headers,json={'id':terminal,'name':'Isolated performance benchmark','profile':'Command'}).raise_for_status()
  prefs=client.get('/v1/ai/state',headers=headers).json()['preferences'];prefs.update(memory_enabled=False,mode='LOCAL_ONLY',verbosity='Concise');client.post('/v1/ai/preferences',headers=headers,json=prefs).raise_for_status()
  values=[];reply_sizes=[]
  for index in range(a.samples+1):
   start=time.perf_counter();r=client.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':prompt,'allow_cloud':False});r.raise_for_status();j=r.json();elapsed=time.perf_counter()-start
   if index==0:report['pipeline_first_request_seconds']=elapsed
   else:values.append(elapsed);reply_sizes.append(len(j['response']))
   print(f'{a.label}: pipeline sample {index}/{a.samples}: {elapsed:.3f}s',flush=True)
  report['pipeline_complete']=stats(values);report['reply_characters']=reply_sizes
report['provider_calls']=calls
report['model_loading_seconds']=[x.get('load_duration',0)/1e9 for x in calls if x['path']=='/api/chat']
report['generation_tokens_per_second']=[x['eval_count']/(x['eval_duration']/1e9) for x in calls if x.get('eval_duration') and x.get('eval_count')]
# A separate streaming upstream probe measures genuine TTFT under the same model settings.
stream_rows=[]
for index in range(a.samples):
 body={'model':cfg.ollama_model,'stream':True,'think':False,'keep_alive':'5m','messages':[{'role':'system','content':SYSTEM_PROMPT+'\nPrefer a brief answer.'},{'role':'user','content':prompt}],'options':{'num_ctx':provider.context,'num_predict':provider.predict,'num_thread':provider.threads,'num_gpu':0}}
 req=urllib.request.Request(a.ollama_url+'/api/chat',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 start=time.perf_counter();first=None;last={}
 with urllib.request.urlopen(req,timeout=120) as response:
  for line in response:
   last=json.loads(line)
   if last.get('message',{}).get('content') and first is None:first=time.perf_counter()-start
 if first is None:raise RuntimeError('No streamed content received')
 stream_rows.append({'first_token_seconds':first,'total_seconds':time.perf_counter()-start,'tokens':last.get('eval_count'),'load_seconds':last.get('load_duration',0)/1e9})
report['upstream_stream_samples']=stream_rows;report['upstream_first_token']=stats([x['first_token_seconds'] for x in stream_rows])
commands=['ASTRA, turn off the garage lights.','Pause the music','Set a 10-minute oven timer',"What's the time?",'Show me Earth']
report['deterministic_classification']={}
for command in commands:
 times=[];matched=None
 for _ in range(1000):
  start=time.perf_counter();matched=parse_command(command);times.append(time.perf_counter()-start)
 report['deterministic_classification'][command]={'matched':matched.name if matched else None,**stats(times)}
# Only synthetic speech is sent; existing server credentials remain inside this process.
core=Config.from_env();worker=KokoroWorker(core.kokoro_socket)
start=time.perf_counter();audio=worker.synthesize('ASTRA, what is a neutron star?',core.default_voice,1.0);report['existing_worker_first_request_seconds']=time.perf_counter()-start
with wave.open(io.BytesIO(audio),'rb') as wav:pcm=wav.readframes(wav.getnframes());rate=wav.getframerate()
recognizer=Whisper(core);stt=[];tts=[]
for index in range(a.samples+1):
 start=time.perf_counter();text,language=recognizer.transcribe(pcm,rate);elapsed=time.perf_counter()-start
 if index==0:report['stt_fresh_instance_seconds']=elapsed
 else:stt.append(elapsed)
 start=time.perf_counter();worker.synthesize('ASTRA is ready.',core.default_voice,1.0);elapsed=time.perf_counter()-start
 if index:tts.append(elapsed)
report['stt_warm']=stats(stt);report['tts_warm']=stats(tts);report['synthetic_transcript']=text
report['limitations']=['No microphone initialization or silence endpoint measurement in this server-only run','No tablet rendering or acoustic output measurement','Cloud disabled; no paid provider calls','Synthetic command classification measures parsing, not external device execution']
a.output.write_text(json.dumps(report,indent=2)+'\n');print(a.output,flush=True)
