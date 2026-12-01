"""Real Ryzen/Ollama/Core conversations using an isolated synthetic database."""
import concurrent.futures,json,secrets,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,'/opt/astra/current')
import httpx
from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router
from astra_core.home.client import HomeConfig,HomeAssistant
from astra_core.home.lighting import Lighting
class ForbiddenCloud:
 calls=0
 async def answer(self,*args):
  self.calls+=1
  raise AssertionError('Local-only routing attempted cloud inference')
 async def plan(self,*args):
  self.calls+=1
  raise AssertionError('Local-only routing attempted cloud planning')
report={'scope':'Real Ubuntu CPU model and Core; isolated synthetic database; household actions disabled','checks':[]}
with tempfile.TemporaryDirectory(prefix='astra-m8-smoke-') as work:
 cloud=ForbiddenCloud()
 cfg=AIConfig(db=Path(work)/'memory.sqlite3',mode='LOCAL_ONLY',ollama_url='http://127.0.0.1:11434',ollama_model='qwen3:4b-instruct-2507-q4_K_M',cloud_enabled=True,openai_key='synthetic-test-only',openai_model='synthetic-test-only',timeout=90)
 home=HomeConfig()
 router=Router(cfg,cloud=cloud)
 with TestClient(create_app(Config(api_key='synthetic-smoke-token'),router=router,lighting=Lighting(home,HomeAssistant(home)))) as client:
  def register():
   terminal=str(uuid4());headers={'Authorization':'Bearer synthetic-smoke-token','X-Astra-Terminal':terminal,'X-Astra-Terminal-Secret':secrets.token_hex(32)}
   r=client.post('/v1/terminals',headers=headers,json={'id':terminal,'name':'Isolated Ryzen verification','profile':'Command'});r.raise_for_status()
   return headers
  first=register();second=register()
  def turn(headers,text,key=None):
   start=time.perf_counter();r=client.post('/v1/ai/turn',headers=headers,json={'id':key or str(uuid4()),'text':text,'allow_cloud':True});r.raise_for_status();j=r.json()
   report['checks'].append({'text':text,'status':r.status_code,'provider':j.get('provider'),'tool':j.get('tool',{}).get('name') if j.get('tool') else None,'seconds':time.perf_counter()-start,'response':j.get('response')})
   print('Passed: '+text,flush=True)
   return j
  r=turn(first,'What is a neutron star? Answer in two sentences.');assert r['provider']=='ollama' and r['response']
  r=turn(first,'Explain that in more detail in two sentences.');assert r['provider']=='ollama'
  turn(first,'The first color is violet. Acknowledge in one word.')
  r=turn(first,'What color did I name? Answer in one word.');assert 'violet' in r['response'].lower()
  r=turn(first,'Remember that I prefer concise answers');assert r['tool']['status']=='succeeded'
  key=str(uuid4());timer=turn(first,'Set a 10-minute oven timer',key)
  repeat=turn(first,'Set a 10-minute oven timer',key);assert repeat==timer
  timers=client.get('/v1/ai/timers',headers=first).json()['timers'];assert len(timers)==1
  assert client.get('/v1/ai/timers',headers=second).json()['timers']==[]
  memory=client.get('/v1/ai/memory?q=violet',headers=first).json();assert memory['facts'] and memory['matches']
  assert client.get('/v1/ai/memory?q=violet',headers=second).json()['matches']==[]
  turn(first,'Are you using local AI or GPT?')
  start=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   list(pool.map(lambda h:turn(h,'Explain black holes in one sentence.'),[first,second]))
  report['two_terminals_wall_seconds']=time.perf_counter()-start
  assert cloud.calls==0
  report['cloud_calls']=cloud.calls
  report['timer_deduplication']='passed';report['memory_and_terminal_isolation']='passed'
 report['passed']=True
Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
