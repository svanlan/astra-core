from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from astra_core.adaptive_context import select_facts, selection_mode, needs_knowledge, select_knowledge
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer
from test_intelligence import terminal

FACTS = [{'name':'food','value':'Prefer sourdough bread'},
         {'name':'astronomy','value':'Enjoy viewing planets through a telescope'},
         {'name':'style','value':'Prefer concise answers'}]

@pytest.mark.parametrize('query',['What did I prefer?', 'Explain that again.', 'Actually, not ORBIT: MINT.',
 'Recommend dinner.', 'Compare these two approaches.', 'What about the garage?', 'Which one?', 'Help me troubleshoot Plex.', 'What is the corrected codename?', 'What is the first thing?'])
def test_uncertain_requests_do_not_inject_every_preference(query):
 assert selection_mode(query)=='full'
 assert select_facts(query,FACTS)==([FACTS[0],FACTS[2]] if query=="Recommend dinner." else [FACTS[2]])


def test_only_unrelated_facts_removed_without_mutating_input():
 assert select_facts('Explain how telescopes view planets.',FACTS)==FACTS[1:]
 assert select_facts('Hello ASTRA.',FACTS)==FACTS[2:]
 assert select_facts('What is sourdough bread?',FACTS)==[FACTS[0],FACTS[2]]
 assert len(FACTS)==3
 assert select_facts('What did I prefer?',FACTS,budget=0)==[]
 assert not needs_knowledge('Thank you.')
 assert needs_knowledge('Thanks, what is my saved recipe?')


def test_profile_fields_narrowed_only_after_authorized_retrieval():
 result={'retrieved':[{'source':'personal_profile','text':'Favorite foods: pasta; Interests: telescope astronomy; Communication preferences: concise'},
                      {'source':'knowledge_entries','text':'Telescope guide'}], 'context_block':'UNCHANGED'}
 assert select_knowledge('Explain telescope optics.',result)=='- Interests: telescope astronomy; Communication preferences: concise\n- Telescope guide'
 assert select_knowledge('Explain that again.',result)=='- Communication preferences: concise\n- Telescope guide'
 assert result['context_block']=='UNCHANGED'
 assert select_knowledge('Explain telescope optics.',{'context_block':'Legacy retrieval'})=='Legacy retrieval'


def test_api_keeps_history_corrections_visual_context_and_deterministic_routes(tmp_path):
 class Capture:
  def __init__(self):self.calls=[]
  async def answer(self,instructions,messages):
   self.calls.append((instructions,messages));return Answer('MINT','ollama','fixture')
 model=Capture()
 with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),model))) as c:
  headers,_=terminal(c)
  store=c.app.state.conversation_service['db']
  for fact in FACTS:store.facts(headers['X-Astra-Terminal'],fact['name'],fact['value'])
  for text in ['The codename is ORBIT.', 'Correction: the codename is MINT.', 'Explain that again.']:
   r=c.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':text,'visual_context':'Displayed test card'})
   assert r.status_code==200,r.text
  assert any('MINT' in m['content'] for m in model.calls[-1][1][:-1])
  assert any('Displayed test card' in m['content'] for m in model.calls[-1][1])
  assert all(x[0]==model.calls[0][0] for x in model.calls)
  count=len(model.calls)
  for text in ['What time is it?', 'What is today\'s date?', 'What time zone are we in?', 'Set a 2-minute timer', 'List timers', 'Core status']:
   r=c.post('/v1/ai/turn',headers=headers,json={'id':str(uuid4()),'text':text});assert r.status_code==200,r.text
  assert len(model.calls)==count
  other,_=terminal(c,proof='c'*64)
  c.post('/v1/ai/turn',headers=other,json={'id':str(uuid4()),'text':'Explain planetary orbits.'})
  assert not any('MINT' in m['content'] for m in model.calls[-1][1])


def test_actual_api_filters_facts_but_preserves_memory_retrieval_and_privacy(tmp_path):
 from test_intelligence import Model
 model=Model('ollama')
 with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),model))) as c:
  h,_=terminal(c);db=c.app.state.conversation_service['db']
  for fact in FACTS:db.facts(h['X-Astra-Terminal'],fact['name'],fact['value'])
  def ask(text):
   r=c.post('/v1/ai/turn',headers=h,json={'id':str(uuid4()),'text':text});assert r.status_code==200,r.text
   return r.json()
  result=ask('Explain planetary orbits around stars.')
  assert result['timings']['context_facts_selected']==1
  assert c.app.state.performance[-1]['timings']['context_facts_selected']==1
  # Conservative lexical selection retains style globally and topic-matched facts.
  ask('Explain how telescopes view planets.')
  refs=[m['content'] for m in model.calls[-1][1] if m['content'].startswith('Explicitly saved preferences')]
  assert refs and 'sourdough' not in refs[0] and 'telescope' in refs[0]
  ask('What bread do I prefer?')
  assert any('sourdough' in m['content'] for m in model.calls[-1][1])
  c.post('/v1/ai/preferences',headers=h,json={'memory_enabled':False})
  ask('What bread do I prefer?')
  assert not any(m['content'].startswith('Explicitly saved preferences') for m in model.calls[-1][1])


def test_safety_and_explicit_constraints_are_never_filtered_as_irrelevant():
 constraints=[{'name':'allergy','value':'Peanut allergy'}, {'name':'constraint','value':'Never use the workshop heater'}]
 assert select_facts('Explain planetary orbits around stars.',constraints)==constraints
 result={'retrieved':[{'source':'personal_profile','text':'Medical: gluten intolerance; Favorite foods: pasta'}]}
 assert select_knowledge('Explain planetary orbits around stars.',result)=='- Medical: gluten intolerance'


def test_unrelated_personal_pronouns_and_jokes_do_not_pull_food_or_bars():
 facts=[{'name':'food','value':'Enjoy pizza'}, {'name':'nightlife','value':'Like dive bars'}]
 for text in ['Tell me a joke.', 'What do you think of black holes?', 'Explain that again.', 'Recommend a novel.', 'Why is my screen dark?']:
  assert select_facts(text,facts)==[]
 assert select_facts('What food do I like?',facts)==facts[:1]
 assert select_facts('What about that?',facts,previous_request='Which bars do I like?')==facts[1:]
 assert select_facts('What do you know about me?',facts)==facts
 assert len(facts)==2
