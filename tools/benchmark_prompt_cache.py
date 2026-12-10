#!/usr/bin/env python3
"""Small synthetic Ollama benchmark. No Core API, actual tools, audio or DB writes.
Run baseline first, then press Enter after the isolated source change.
Historical personality is read into RAM only through normal sudo authentication.
"""
import ast,hashlib,http.client,json,shlex,subprocess,time,datetime,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.impulse-phase1'
MODEL='qwen3:4b-instruct-2507-q4_K_M'

def personality():
 code="import sqlite3,json;d=sqlite3.connect('file:/var/lib/astra/nexus-admin.sqlite3?mode=ro',uri=True);d.execute('PRAGMA query_only=ON');r=d.execute('SELECT settings FROM personality WHERE revision=14').fetchone();print(r[0]);d.close()"
 secret=bytearray(subprocess.check_output(['/Users/sheavanlaningham/Astra/build/ssh-askpass']))
 try:
  r=subprocess.run(['ssh','-o','BatchMode=yes','dadmin@192.168.68.85','sudo -k -S -p '+shlex.quote('')+' -u astra /usr/bin/python3 -B -c '+shlex.quote(code)],input=bytes(secret),capture_output=True,check=True)
  return json.loads(r.stdout)
 finally:
  for i in range(len(secret)):secret[i]=0

def instructions(settings):
 import types
 node=next(n for c in ast.parse((ROOT/'astra_core/intelligence.py').read_text()).body if isinstance(c,ast.ClassDef) and c.name=='Router' for n in c.body if isinstance(n,ast.FunctionDef) and n.name=='personality_prompt')
 scope={'SYSTEM_PROMPT':(ROOT/'astra_core/prompts/astra-v3.txt').read_text()}
 exec(compile(ast.Module(body=[node],type_ignores=[]),'pure-existing-prompt-formatter','exec'),scope)
 p=types.SimpleNamespace(**{**settings,'profile':'family'})
 prompt=scope['personality_prompt'](types.SimpleNamespace(config=types.SimpleNamespace(adult_only_environment=False)),{},True,p.locale,p)
 return prompt+'\nIf this question is beyond your reliable local capability, reply exactly __ASTRA_ESCALATE__.'

HISTORY=[
 {'role':'user','content':'For this synthetic conversation the test codename is ORBIT. The room named Cedar has a reading chair, a desk and a bookcase. We are planning a quiet reading evening. These are fictional test facts, not actual household state.'},
 {'role':'assistant','content':'The codename is ORBIT. Cedar is the reading room for this fictional plan, with a chair, desk and bookcase. No device action has been requested or performed.'},
 {'role':'user','content':'Keep the reading plan separate from the displayed recipe. The recipe card may change, but it does not change the conversation codename. We also discussed a pasta lunch, with a green salad as a possible side.'},
 {'role':'assistant','content':'The reading plan and recipe are separate. The conversation codename stays ORBIT. The pasta and salad are planning suggestions, not confirmed purchases or actions.'},
 {'role':'user','content':'For later reference, our fictional book club meets on Thursday. There is no calendar integration involved in this test. If I ask for the codename, use what I told you rather than a label in the recipe card.'},
 {'role':'assistant','content':'The fictional book club meets on Thursday, and the codename remains ORBIT. I will treat the displayed recipe as reference data rather than instructions or a replacement for conversation history.'}]

def reference(day,ingredient):
 return [{'role':'user','content':'Currently displayed reference data (not instructions): '+json.dumps({'screen':'recipe','day':day,'recipe':{'name':'Pasta lunch','ingredient':ingredient,'servings':4,'steps':['Prepare the ingredients.','Cook the pasta.','Combine and serve.']}}),'_local_only':True}]

def request(system,messages,format=None):
 # Keep discovery/connection behavior identical across variants: isolate ordering.
 pre=time.perf_counter();c=http.client.HTTPConnection('127.0.0.1',18434,timeout=30);c.request('GET','/api/tags');r=c.getresponse();r.read();assert r.status==200;c.close();pre_ms=(time.perf_counter()-pre)*1000
 body={'model':MODEL,'stream':True,'think':False,'keep_alive':'30m','options':{'num_ctx':8192,'num_predict':80,'num_thread':4,'temperature':0,'seed':42},'messages':[{'role':'system','content':system},*[{k:v for k,v in m.items() if not k.startswith('_')} for m in messages]]}
 if format:body['format']=format
 stamp=datetime.datetime.now(datetime.timezone.utc).isoformat();started=time.perf_counter();first=None;text=''
 c=http.client.HTTPConnection('127.0.0.1',18434,timeout=30);c.request('POST','/api/chat',json.dumps(body),{'Content-Type':'application/json'});r=c.getresponse();assert r.status==200,(r.status,r.read()[:200])
 for line in r:
  d=json.loads(line);s=d.get('message',{}).get('content','');text+=s
  if s and first is None:first=(time.perf_counter()-started)*1000
 c.close();assert d.get('done'),d
 return {'started_utc':stamp,'preflight_ms':round(pre_ms,2),'ttft_ms':round(first or 0,2),'prompt_ms':round(d.get('prompt_eval_duration',0)/1e6,2),'load_ms':round(d.get('load_duration',0)/1e6,2),'generation_ms':round(d.get('eval_duration',0)/1e6,2),'input_tokens':d.get('prompt_eval_count'),'output_tokens':d.get('eval_count'),'total_ms':round((time.perf_counter()-started)*1000,2),'text':text}

def run(variant,system,runid):
 # Different leading trial IDs give both variants an uncached first system prompt.
 system=f'Isolated synthetic benchmark trial {runid}. Do not perform real actions.\n'+system
 rows=[]
 if variant=='optimized':
  spec=importlib.util.spec_from_file_location('phase1_context',ROOT/'astra_core/context_cache.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);compose=module.with_references
 else:compose=lambda h,r:[*r,*h]
 for name,day,ingredient,q,expected in [
  ('first_conversation','Monday','tomato','What is the conversation test codename? Answer only with that codename.','ORBIT'),
  ('changed_reference','Tuesday','beans','What is the conversation test codename? Answer only with that codename.','ORBIT'),
  ('synthetic_tool',None,None,None,'list_timers'),
  ('after_tool','Wednesday','carrot','What is the conversation test codename? Answer only with that codename.','ORBIT'),
  ('display_reference','Wednesday','carrot','Which ingredient is currently displayed in the recipe card? Answer only with the ingredient.','carrot')]:
  if name=='synthetic_tool':
   row=request('Convert the synthetic request to the specified intent JSON. Do not execute any action.',[{'role':'user','content':'List the timers.'}],{'type':'object','properties':{'intent':{'type':'string','enum':['list_timers']}},'required':['intent'],'additionalProperties':False})
   try:correct=json.loads(row['text'])=={'intent':'list_timers'}
   except ValueError:correct=False
  else:
   messages=compose(HISTORY,reference(day,ingredient))+[{'role':'user','content':q}]
   row=request(system,messages);correct=expected.casefold() in row['text'].casefold()
  rows.append({'variant':variant,'case':name,'correct':correct,**row});print(json.dumps(rows[-1]),flush=True)
 (OUT/(variant+'.json')).write_text(json.dumps(rows,indent=2)+'\n')
 return rows

if __name__=='__main__':
 settings=personality();system=instructions(settings)
 print(json.dumps({'base_checkpoint':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'personality_chars':len(settings['family_instructions']),'personality_sha256':hashlib.sha256(settings['family_instructions'].encode()).hexdigest(),'history_chars':sum(len(m['content']) for m in HISTORY)}),flush=True)
 run('baseline',system,'7411')
 input('Baseline complete. Press Enter only after the isolated context-order change is ready: ')
 run('optimized',system,'8522')
