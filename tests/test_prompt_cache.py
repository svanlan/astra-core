from uuid import uuid4
from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.context_cache import LocalContext,with_references
from astra_core.intelligence import AIConfig,Router
from astra_core.providers import Answer
from test_intelligence import terminal

def test_history_prefix_reference_order_and_isolation():
 cache=LocalContext()
 turns=[{'id':'one','heard':'Codename ORBIT','response':'Understood','local_only':True}]
 history=cache.get('atlas','family',turns)
 refs=[{'role':'user','content':'New displayed data','_local_only':True}]
 combined=with_references(history,refs)
 assert combined[:len(history)]==history and combined[-1]==refs[0]
 assert combined[-1]['_local_only'] is True
 assert cache.get('sovereign','family',[])==[]
 assert cache.get('atlas','adult',[])==[]
 assert cache.get('atlas','family',turns)==history
 assert refs==[{'role':'user','content':'New displayed data','_local_only':True}]

def test_turn_keeps_system_history_then_reference_then_current_request(tmp_path):
 class Capture:
  def __init__(self):self.calls=[]
  async def answer(self,instructions,messages):
   self.calls.append((instructions,messages));return Answer('A blue sky.','ollama','fixture')
 model=Capture()
 with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),model))) as c:
  headers,_=terminal(c)
  for text,display in [('Explain a blue sky.','OLD DISPLAY'),('Explain that further.','NEW DISPLAY')]:
   r=c.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':text,'language':'en','visual_context':display})
   assert r.status_code==200,r.text
  first,second=model.calls
  assert first[0]==second[0]  # System/personality instructions remain byte-for-byte unchanged.
  messages=second[1]
  assert messages[0]=={'role':'user','content':'Explain a blue sky.'}
  assert messages[1]=={'role':'assistant','content':'A blue sky.'}
  assert messages[2]['content'].endswith('NEW DISPLAY')
  assert messages[-1]=={'role':'user','content':'Explain that further.'}
  assert not any('OLD DISPLAY' in m['content'] for m in messages)
