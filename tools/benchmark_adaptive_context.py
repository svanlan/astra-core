#!/usr/bin/env python3
"""Bounded local API A/B benchmark with synthetic data and existing remote Ollama.
No production Core API, device action, audio, model unloading or configuration write.
Requires the temporary loopback SSH tunnel used by previous IMPULSE benchmarks.
"""
import asyncio,copy,datetime,json,subprocess,time,types,sys
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
import astra_core.api as api
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router,SYSTEM_PROMPT
from astra_core.nexus_admin import AdminStore,Personality
from astra_core.providers import Ollama
from astra_core.memory import timestamp

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.impulse-phase3';OUT.mkdir(exist_ok=True)
MODEL='qwen3:4b-instruct-2507-q4_K_M'
FACTS=[{'name':'bread','value':'I prefer sourdough bread'},
 {'name':'workshop','value':'The fictional workshop has a labeled cabinet of drill bits, screws, washers and replacement parts.'},
 {'name':'gardening','value':'The fictional garden grows tomatoes, basil and peppers in containers with drip irrigation.'},
 {'name':'games','value':'The fictional board game shelf has cooperative games, card games and tabletop puzzles.'},
 {'name':'travel','value':'The fictional travel checklist has chargers, notebooks, ear plugs and a reusable water bottle.'},
 {'name':'style','value':'I prefer concise answers'}]
PROFILE='Favorite foods: pasta and soup; Household: fictional workshop with labeled cabinets; Interests: planets and astronomy; Hobbies: gardening and board games; Goals: organize a fictional garage; Communication preferences: concise'
CANDIDATE={'source':'personal_profile','text':PROFILE}
KNOWLEDGE={'context_block':'- '+PROFILE,'retrieved':[CANDIDATE]}

class FixtureKnowledge:
 def retrieve_for_turn(self,*args,**kwargs):return copy.deepcopy(KNOWLEDGE)
 def try_conversational_teach(self,*args):return None

class CapturingOllama(Ollama):
 def __init__(self):
  super().__init__('http://127.0.0.1:18434',MODEL,30,threads=4,context=8192,predict=80,num_gpu=None)
  self.last=None;self.calls=0
 async def answer_stream(self,instructions,messages,on_chunk):
  self.calls+=1;self.last=(instructions,copy.deepcopy(messages))
  return await super().answer_stream(instructions,messages,on_chunk)

class TrialRouter(Router):
 def personality_prompt(self,*args,**kwargs):
  p=args[3];return 'Isolated adaptive context trial '+self.trials[p.profile]+'. Synthetic data only.\n'+super().personality_prompt(*args,**kwargs)

baseline_scope={'__package__':'astra_core','__name__':'astra_core._impulse_baseline'}
exec(compile(subprocess.check_output(['git','show','HEAD:astra_core/conversation.py'],cwd=ROOT,text=True),'unchanged-HEAD-conversation','exec'),baseline_scope)
optimized_install=api.install_routes
original_effective=AdminStore.effective
rows=[];token_ablation=[];history_token_probe={};capture_for_ablation=None;started=datetime.datetime.now(datetime.timezone.utc).isoformat()

def register(client,name):
 terminal=str(uuid4());headers={'Authorization':'Bearer only-for-testing','X-Astra-Terminal':terminal,'X-Astra-Terminal-Secret':('a' if name=='family' else 'b')*64}
 r=client.post('/v1/terminals',headers=headers,json={'id':terminal,'name':'Synthetic '+name,'profile':'Command'});r.raise_for_status();return headers

def seed(db,terminal,heard,response):
 sid=db.session(terminal)
 db.append(sid,dict(id=str(uuid4()),heard=heard,response=response,cloud_consent=False,language='en',timestamp=timestamp(),provider='fixture',model='fixture',input_tokens=None,output_tokens=None,estimated_usd=None,local_only=True))

def run(variant):
 global capture_for_ablation
 api.install_routes=baseline_scope['install_routes'] if variant=='original' else optimized_install
 model=CapturingOllama();router=TrialRouter(AIConfig(db=OUT/(variant+'-fixture.sqlite3'),mode='LOCAL_ONLY'),model)
 router.trials={'family':'9801' if variant=='original' else '9803','adult':'9802' if variant=='original' else '9804'}
 profiles={}
 AdminStore.effective=lambda self,tid:(15,profiles.get(tid,self.defaults))
 with TestClient(api.create_app(Config(api_key='only-for-testing'),router=router)) as c:
  app=c.app;app.state.knowledge_store=FixtureKnowledge();db=app.state.conversation_service['db'];headers={}
  for profile in ['family','adult']:
   h=headers[profile]=register(c,profile);tid=h['X-Astra-Terminal']
   profiles[tid]=Personality(profile=profile,verbosity='Balanced',humor=True,profanity=True,followups=True,locale='en-US',voice='af_bella',speed=1.2,**{p+'_instructions':(ROOT/f'docs/impulse-phase2/{p}-proposed.txt').read_text().strip() for p in ['family','adult']})
   for f in FACTS:db.facts(tid,f['name'],f['value'])
  def ask(profile,case,text,expected=None):
   nonlocal model
   global capture_for_ablation
   before=model.calls;t=time.perf_counter();r=c.post('/v1/ai/turn/stream',headers=headers[profile],json={'id':str(uuid4()),'text':text});r.raise_for_status()
   events=[json.loads(line) for line in r.text.splitlines()];final=next((x['turn'] for x in events if x['type']=='final'),None)
   assert final is not None,events
   text_out=final['response'];row={'variant':variant,'profile':profile,'case':case,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'input_tokens':final['input_tokens'],'output_tokens':final['output_tokens'],'duration_ms':final['duration_ms'],'client_total_ms':round((time.perf_counter()-t)*1000,2),'timings':final['timings'],'provider':final['provider'],'model_calls':model.calls-before,'correct':expected is None or expected.lower() in text_out.lower(),'response':text_out}
   if model.calls>before:
    instruction,messages=model.last
    other='adult' if profile=='family' else 'family'
    row['profile_isolated']=(ROOT/f'docs/impulse-phase2/{profile}-proposed.txt').read_text().strip() in instruction and (ROOT/f'docs/impulse-phase2/{other}-proposed.txt').read_text().strip() not in instruction
    row['context_characters']={'history':sum(len(m['content']) for m in messages[:-1] if not m['content'].startswith(('Explicitly saved preferences','Relevant household'))),'memory':sum(len(m['content']) for m in messages[:-1] if m['content'].startswith('Explicitly saved preferences')),'knowledge':sum(len(m['content']) for m in messages[:-1] if m['content'].startswith('Relevant household')),'capability':0}
    if capture_for_ablation is None:capture_for_ablation=(instruction,copy.deepcopy(messages),profiles[headers[profile]['X-Astra-Terminal']].family_instructions)
   rows.append(row);(OUT/'results.json').write_text(json.dumps({'started_utc':started,'model':MODEL,'rows':rows,'token_ablation':token_ablation,'history_token_probe':history_token_probe},indent=2)+'\n');print(json.dumps(row),flush=True)
  for profile in ['family','adult']:
   ask(profile,'fresh_prefix','Explain why planets orbit stars in one sentence.','gravit')
   # New local conversation gives an identical input for the warm repeat.
   c.post('/v1/ai/operation',headers=headers[profile],json={'action':'reset'})
   ask(profile,'warm_identical','Explain why planets orbit stars in one sentence.','gravit')
   seed(db,headers[profile]['X-Astra-Terminal'],'The fictional codename is ORBIT.','The codename is ORBIT.')
   seed(db,headers[profile]['X-Astra-Terminal'],'Correction: the codename is MINT, not ORBIT.','The corrected codename is MINT.')
   ask(profile,'correction','What is the corrected codename? Answer only with the word.','MINT')
   ask(profile,'memory','What bread do I prefer? Answer with only the bread name.','sourdough')
   ask(profile,'complex','Compare two ways to troubleshoot a fictional Plex connection failure, preserving privacy and asking before disruptive actions. Use two sentences.')
   ask(profile,'greeting','Hello ASTRA.')
  ask('family','profile_switch_return','What is the corrected codename? Answer only with the word.','MINT')
  for case,text in [('clock','What time is it?'),('timer','Set a 2-minute timer'),('timer_list','List timers'),('health','Core status')]:
   ask('family',case,text)
   assert rows[-1]['model_calls']==0

async def ablate():
 global history_token_probe
 instruction,messages,custom=capture_for_ablation
 before,custom,after=instruction.partition(custom)
 query=messages[-1];refs=messages[:-1];base=before+after
 components=[('system_and_wrappers',base,[]),('personality',instruction,[]),('history',instruction,[m for m in refs if not m['content'].startswith(('Explicitly saved preferences','Relevant household'))]),('memories',instruction,[m for m in refs if not m['content'].startswith('Relevant household')]),('knowledge',instruction,refs)]
 adapter=CapturingOllama();adapter.predict=1
 previous=0
 for component,system,context in components:
  answer=await adapter.answer_stream(system,[*context,query],lambda *args:asyncio.sleep(0));total=answer.input_tokens
  token_ablation.append({'component':component,'cumulative_input_tokens':total,'incremental_tokens':total-previous});previous=total
 token_ablation.append({'component':'capability_context','incremental_tokens':0,'note':'No capability schema is injected into ordinary conversation by the existing pipeline.'})
 history=[{'role':'user','content':'The fictional codename is ORBIT.'},{'role':'assistant','content':'The codename is ORBIT.'},{'role':'user','content':'Correction: the codename is MINT, not ORBIT.'},{'role':'assistant','content':'The corrected codename is MINT.'}]
 answer=await adapter.answer_stream(instruction,[*history,query],lambda *args:asyncio.sleep(0))
 history_token_probe={'cumulative_input_tokens':answer.input_tokens,'incremental_history_tokens':answer.input_tokens-token_ablation[1]['cumulative_input_tokens'],'note':'Four synthetic correction-history messages; same personality and final question, without optional references.'}


try:
 if '--optimized-only' in sys.argv:
  saved=json.loads((OUT/'results.json').read_text());rows[:]=[r for r in saved['rows'] if r['variant']=='original'];token_ablation[:]=saved['token_ablation'];history_token_probe=saved.get('history_token_probe',{});started=saved['started_utc'];run('optimized')
 else:
  run('original');run('optimized');asyncio.run(ablate())
finally:
 api.install_routes=optimized_install;AdminStore.effective=original_effective
(OUT/'results.json').write_text(json.dumps({'started_utc':started,'model':MODEL,'rows':rows,'token_ablation':token_ablation,'history_token_probe':history_token_probe},indent=2)+'\n')
print('Finished',len(rows),'API cases and',len(token_ablation)-1,'one-token attribution probes.',flush=True)
