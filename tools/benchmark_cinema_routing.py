#!/usr/bin/env python3
"""Small synthetic Plex-catalog A/B comparison; actual existing Qwen3 inference.
Requires the temporary loopback SSH tunnel from earlier IMPULSE benchmarks.
No production Plex access, playback, Core requests, configuration writes or audio.
"""
import asyncio,copy,json,subprocess,time,types,sys
from pathlib import Path
from astra_core import cinema_discovery as candidate
from astra_core.assistant_tools import AssistantTools
from astra_core.providers import Ollama

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.impulse-phase4';OUT.mkdir(exist_ok=True)
BASE={'type':'movie','year':2007,'duration':105*60000,'position':60000,'watched':False,'watched_count':0,'episode_count':0,'actors':[],'directors':[],'collections':[],'content_rating':'PG-13','critics':8,'audience':8,'added_at':1,'last_watched':0}
ITEMS=[dict(BASE,id='1',name='Night Signal',genres=['Horror','Mystery'],summary='An atmospheric coastal mystery. Restrained violence with no graphic gore.'),dict(BASE,id='2',name='Cabin Rush',genres=['Horror'],summary='A frantic slasher with explicit graphic dismemberment and gore.'),dict(BASE,id='3',name='Midnight Archive',genres=['Horror','Mystery'],summary='A quiet supernatural archive mystery with little violence and no gore.')]
FACTS='Prefer atmospheric low-gore suspense. Avoid graphic violence.'

class MeasuredModel:
 def __init__(self,trial):
  self.adapter=Ollama('http://127.0.0.1:18434','qwen3:4b-instruct-2507-q4_K_M',60,threads=4,context=8192,predict=256,num_gpu=None,keep_alive='-1m');self.calls=[];self.trial=trial
 async def structured(self,prompt,messages,schema):
  stage='ranking' if 'choices' in schema['properties'] else 'extraction';started=time.perf_counter()
  answer=await self.adapter.structured('Isolated Cinema trial '+self.trial+'. Synthetic catalog only.\n'+prompt,messages,schema)
  self.calls.append({'stage':stage,'elapsed_ms':round((time.perf_counter()-started)*1000,2),'input_tokens':answer.input_tokens,'output_tokens':answer.output_tokens})
  return answer

async def run(module,variant,trial,only_context=False):
 model=MeasuredModel(trial);tools=AssistantTools(None,None,None,None,types.SimpleNamespace(local=model,local_gate=asyncio.Semaphore(1)))
 async def begin(*args):pass
 tools.begin=begin
 async def search(title,offset):
  found=[copy.deepcopy(x) for x in ITEMS if title.lower() in x['name'].lower()]
  return {'status':'connected','items':found,'more':False}
 async def candidates(criteria):return [copy.deepcopy(x) for x in ITEMS if module.matches(x,criteria)],False
 async def details(identifier):return {'status':'connected','item':copy.deepcopy(next(x for x in ITEMS if x['id']==identifier))}
 module.search_plex=search;module.candidates=candidates;module.plex_details=details
 rows=[];previous={}
 cases=[('direct_play','Play Night Signal'),('resume','Resume Night Signal'),('title_search','Search Plex for Night Signal'),('objective_listing','Show horror movies under two hours'),('simple_recommendation','Recommend a horror movie under two hours'),('contextual_recommendation','Recommend an atmospheric horror movie with little gore'),('followup','Nothing excessively gory')]
 if only_context:cases=cases[-2:]
 for case,text in cases:
  before=len(model.calls);start=time.perf_counter();answer=await module.discover(tools,text,previous if case=='followup' else {},'fixture-'+case,'fixture-terminal','fixture-digest',FACTS)
  if case=='contextual_recommendation':previous=copy.deepcopy(answer.tool)
  ids=[x['id'] for x in answer.tool.get('items',[])];calls=model.calls[before:]
  checks={'valid_server_ids':all(x in ['1','2','3'] for x in ids),'not_unavailable':answer.tool['status']!='unavailable'}
  if case in ['direct_play','resume']:checks['playback_position_preserved']=answer.tool.get('terminal_action',{}).get('arguments',{}).get('item',{}).get('position')==60000
  if case=='title_search':checks['exact_title_only']=ids==['1']
  if case=='objective_listing':checks['objective_matches_complete']=set(ids)=={'1','2','3'}
  if case in ['simple_recommendation','contextual_recommendation','followup']:checks['avoids_explicitly_unwanted_gore']='2' not in ids and bool(ids)
  row={'variant':variant,'case':case,'elapsed_ms':round((time.perf_counter()-start)*1000,2),'ai_calls':len(calls),'stages':calls,'input_tokens':sum(x['input_tokens'] or 0 for x in calls),'output_tokens':sum(x['output_tokens'] or 0 for x in calls),'selected_ids':ids,'status':answer.tool['status'],'criteria':answer.tool.get('criteria'),'route_reason':answer.route_reason,'checks':checks}
  rows.append(row);print(json.dumps(row),flush=True)
 return rows

async def main():
 if '--context-only' in sys.argv:
  path=OUT/'benchmark.json';data=json.loads(path.read_text());new=await run(candidate,'optimized','9913',only_context=True)
  data['prior_candidate_context_rows']=[r for r in data['rows'] if r['variant']=='optimized' and r['case'] in ['contextual_recommendation','followup']]
  data['rows']=[r for r in data['rows'] if not (r['variant']=='optimized' and r['case'] in ['contextual_recommendation','followup'])]+new
  data['notes'].append('Only the two contextual candidate cases were rechecked after fixing the pre-existing little-gore actor filter; fresh trial 9913. Original failure timings are not equivalent successful-work comparisons.')
  path.write_text(json.dumps(data,indent=2)+'\n');return
 scope={'__name__':'astra_core._cinema_baseline','__package__':'astra_core'}
 exec(compile(subprocess.check_output(['git','show','HEAD:astra_core/cinema_discovery.py'],text=True,cwd=ROOT),'unchanged-cinema-baseline','exec'),scope)
 # Module functions retain their globals; fixture replacements must enter that scope.
 model_rows=[]
 # Use a module object sharing the baseline function namespace for fixture replacement.
 class Baseline:
  def __getattr__(self,key):return scope[key]
  def __setattr__(self,key,value):scope[key]=value
 baseline=Baseline()
 model_rows.extend(await run(baseline,'original','9911'))
 model_rows.extend(await run(candidate,'optimized','9912'))
 data={'base_checkpoint':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'catalog':'three synthetic Plex movie records','model':'qwen3:4b-instruct-2507-q4_K_M','keep_alive':'-1m','notes':['Actual local-model calls; fixture Plex responses have no network latency.','No production Plex, playback, Core or household-data requests.','Stage elapsed includes local model admission, discovery, connection, prompt evaluation and generation; TTFT is unavailable for existing nonstreaming structured calls.','Distinct early trial prefixes prevent cross-variant prompt-cache reuse.'], 'rows':model_rows}
 (OUT/'benchmark.json').write_text(json.dumps(data,indent=2)+'\n')
 print('Completed bounded Cinema comparison.',flush=True)

if __name__=='__main__':asyncio.run(main())
