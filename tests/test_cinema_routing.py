import asyncio,json
from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from astra_core import cinema_discovery as d
from astra_core.assistant_tools import AssistantTools
from astra_core.providers import Answer,ProviderError
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router
from test_intelligence import terminal

MOVIE={'id':'1','type':'movie','name':'Dune','year':2021,'summary':'A desert science fiction story.', 'genres':['Science Fiction'],'content_rating':'PG-13','duration':800000,'position':5000,'actors':[],'directors':[],'critics':8,'audience':8}

class Model:
 def __init__(self):self.calls=[]
 async def structured(self,prompt,messages,schema):
  self.calls.append((prompt,json.loads(messages[0]['content'])))
  if 'choices' in schema['properties']:return Answer('{"choices":[1]}','ollama','fixture',25,5)
  return Answer('{"kind":"movie","taste":"low gore"}','ollama','fixture',30,8)

@pytest.fixture
def env(monkeypatch):
 model=Model();router=SimpleNamespace(local=model,local_gate=asyncio.Semaphore(1))
 tools=AssistantTools(None,None,None,None,router)
 async def search(*args):return {'status':'connected','items':[dict(MOVIE)],'more':False}
 async def candidates(criteria):return [dict(MOVIE)],False
 async def details(identifier):return {'status':'connected','item':dict(MOVIE,id=identifier)}
 async def begin(*args):pass
 monkeypatch.setattr(d,'search_plex',search);monkeypatch.setattr(d,'candidates',candidates);monkeypatch.setattr(d,'plex_details',details);monkeypatch.setattr(tools,'begin',begin)
 return tools,model

def run(env,text,previous=None,facts=''):
 return asyncio.run(d.discover(env[0],text,previous or {},str(uuid4()),'fixture','digest',facts))

@pytest.mark.parametrize('text',['Search Plex for Dune','Find the movie Dune','Find Dune in Plex','Show horror movies under two hours','List unwatched horror movies after 2000'])
def test_literal_search_and_objective_listing_use_no_model(env,text):
 answer=run(env,text)
 assert not env[1].calls and answer.metrics['cinema_ai_calls']==0
 assert answer.tool['items'][0]['id']=='1'
 assert 'terminal_action' not in answer.tool
 assert d.is_discovery(text,{})

@pytest.mark.parametrize('text',['Show horror or comedy movies','Show horror and comedy movies','Find a movie like Dune','Show movies after 2000 before 2010','Show movies under two hours but not too gory','Show movies with subtitles','Do not show horror movies'])
def test_unresolved_qualifiers_do_not_take_objective_shortcut(text):
 assert d.objective_criteria(text) is None


def test_recommendation_keeps_ranking_and_preferences_but_skips_redundant_extraction(env):
 answer=run(env,'Recommend a horror movie under two hours',facts='Prefer quiet low-gore stories.')
 assert len(env[1].calls)==1
 assert env[1].calls[0][1]['explicit_preferences']=='Prefer quiet low-gore stories.'
 assert answer.metrics['cinema_ai_calls']==1 and answer.input_tokens==25
 assert 'no language model' not in answer.route_reason
 assert answer.tool['ranking_requested'] is True


def test_complex_and_contextual_recommendations_keep_both_stages(env):
 first=run(env,'Recommend a horror movie like Dune but not too gory')
 assert len(env[1].calls)==2 and first.metrics['cinema_ai_calls']==2
 second=run(env,'Nothing excessively gory',first.tool)
 assert second.metrics['cinema_ai_calls']==2
 assert second.tool['criteria']['taste']
 assert first.metrics['cinema_filter_ms']>=0 and first.metrics['cinema_ranking_ms']>=0


def test_recent_but_qualitative_request_still_extracts_taste(env):
 answer=run(env,'Show recently added movies that are not too gory')
 assert len(env[1].calls)==2 and answer.tool['criteria']['taste']=='low gore'


def test_play_resume_and_restart_keep_server_position_and_ack(env):
 for query,position in [('Play Dune',5000),('Resume Dune',5000),('Play Dune from the beginning',0)]:
  answer=run(env,query)
  assert answer.tool['terminal_action']['arguments']['item']['position']==position
  assert answer.tool['status']=='pending' and not env[1].calls


def test_duplicate_titles_never_start_playback(env,monkeypatch):
 async def search(*args):return {'status':'connected','items':[MOVIE,dict(MOVIE,id='2',year=1984)],'more':False}
 monkeypatch.setattr(d,'search_plex',search)
 answer=run(env,'Play Dune')
 assert answer.tool['status']=='clarification_required'
 assert 'terminal_action' not in answer.tool and not env[1].calls


def test_specific_episode_is_resolved_only_from_server_metadata(env,monkeypatch):
 async def search(*args):return {'status':'connected','items':[dict(MOVIE,type='show',name='Example Show')],'more':False}
 async def episodes(*args):return {'status':'connected','items':[dict(MOVIE,id='22',type='episode',season=2,episode=3)]}
 async def details(identifier):return {'status':'connected','item':dict(MOVIE,id=identifier,type='episode',season=2,episode=3)}
 monkeypatch.setattr(d,'search_plex',search);monkeypatch.setattr(d,'plex_show_episodes',episodes);monkeypatch.setattr(d,'plex_details',details)
 answer=run(env,'Play Example Show season 2 episode 3')
 assert answer.tool['terminal_action']['arguments']['item']['id']=='22'
 assert answer.metrics['cinema_ai_calls']==0


def test_failure_after_inference_is_not_claimed_deterministic(env):
 async def failure(*args):raise ProviderError('fixture','unavailable')
 env[1].structured=failure
 answer=run(env,'Recommend something like Dune')
 assert answer.metrics['cinema_ai_calls']==1 and answer.metrics['cinema_ai_input_tokens'] is None
 assert 'no language model' not in answer.route_reason


def test_nexus_performance_distinguishes_inference_assisted_tools(tmp_path,monkeypatch):
 model=Model()
 async def candidates(criteria):return [dict(MOVIE)],False
 monkeypatch.setattr(d,'candidates',candidates)
 with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),model))) as c:
  h,_=terminal(c)
  r=c.post('/v1/ai/turn',headers=h,json={'id':str(uuid4()),'text':'Recommend a horror movie under two hours'})
  assert r.status_code==200,r.text
  assert r.json()['timings']['cinema_ai_calls']==1
  metric=c.app.state.performance[-1]
  assert metric['stage']=='Inference-assisted tool'
  assert metric['timings']['cinema_ai_calls']==1
  assert 'no language model' not in r.json()['route_reason']


def test_gore_qualifier_is_not_a_literal_actor_filter():
 filters=d.explicit_filters('Recommend an atmospheric horror movie with little gore')
 assert filters['genre']=='Horror' and 'actor' not in filters
 assert d.objective_criteria('Recommend an atmospheric horror movie with little gore') is None


def test_concurrent_discovery_keeps_inference_telemetry_request_scoped(env):
 async def scenario():
  ranked,lookup=await asyncio.gather(
   d.discover(env[0],'Recommend a horror movie',{},'a','fixture','digest',''),
   d.discover(env[0],'Search Plex for Dune',{},'b','fixture','digest',''))
  assert ranked.metrics['cinema_ai_calls']==1
  assert lookup.metrics['cinema_ai_calls']==0
 asyncio.run(scenario())


def test_extraction_cannot_invent_watched_or_runtime_constraints(env,monkeypatch):
 original=env[1].structured
 async def model(prompt,messages,schema):
  if 'choices' in schema['properties']:return await original(prompt,messages,schema)
  return Answer('{"kind":"movie","watch":"watched","under_minutes":120}','ollama','fixture',30,8)
 env[1].structured=model
 async def candidates(criteria):
  assert criteria.watch=='any' and criteria.under_minutes is None
  assert 'gore' in criteria.taste
  return [dict(MOVIE)],False
 monkeypatch.setattr(d,'candidates',candidates)
 result=run(env,'Recommend an atmospheric horror movie with little gore')
 assert result.tool['criteria']['watch']=='any' and result.tool['ranking_requested']


def test_requested_watch_and_duration_remain_enforced(env):
 result=run(env,'Find horror movies I have not watched under two hours')
 assert result.tool['criteria']['watch']=='unwatched'
 assert result.tool['criteria']['under_minutes']==120


def test_literal_search_discloses_bounds_without_promising_recommendation_paging(env,monkeypatch):
 async def search(*args):return {'status':'connected','items':[dict(MOVIE,id=str(i)) for i in range(1,8)],'more':True}
 monkeypatch.setattr(d,'search_plex',search)
 result=run(env,'Search Plex for Dune')
 assert len(result.tool['items'])==5 and result.tool['limited'] is True
 assert result.tool['more'] is False and not env[1].calls


def test_contextual_alternative_needs_unique_server_item(env):
 previous={"items":[MOVIE,dict(MOVIE,id="2")],"selected":MOVIE}
 assert d.is_discovery("Tell me about that movie",previous)
 assert run(env,"Tell me about that movie",previous).tool["terminal_action"]["action"]=="cinema_details"
 assert run(env,"Play another one",previous).tool["selected"]["id"]=="2"
 previous["items"].append(dict(MOVIE,id="3"))
 assert run(env,"Play another one",previous).tool["status"]=="clarification_required"
