import asyncio,json
from uuid import uuid4
import httpx,pytest
from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router
from astra_core.providers import Ollama,Answer,ProviderError
from astra_core.voice_arbitration import Coordinator,Detection
from astra_core.assistant_tools import parse_command
from test_intelligence import terminal,turn,Model
class StreamingModel(Model):
 async def answer_stream(self,instructions,messages,emit):
  await emit('First sentence. ','ollama');await asyncio.sleep(.001);await emit('Second sentence.','ollama')
  return Answer('First sentence. Second sentence.','ollama','test')
def test_stream_order_final_persistence_and_replay(tmp_path):
 router=Router(AIConfig(db=tmp_path/'db'),StreamingModel('ollama'))
 with TestClient(create_app(Config(api_key='only-for-testing'),router=router)) as client:
  h,_=terminal(client);key=str(uuid4());payload={'id':key,'text':'What is a neutron star?'}
  r=client.post('/v1/ai/turn/stream',headers=h,json=payload);assert r.status_code==200
  rows=[json.loads(x) for x in r.text.splitlines()];assert [x['type'] for x in rows]==['delta','delta','final']
  assert ''.join(x['text'] for x in rows[:-1])==rows[-1]['turn']['response']
  assert client.get('/v1/ai/state',headers=h).json()['history'][0]['response']==rows[-1]['turn']['response']
  again=client.post('/v1/ai/turn/stream',headers=h,json=payload)
  assert [json.loads(x)['type'] for x in again.text.splitlines()]==['final']
  assert client.post('/v1/ai/turn/stream',json=payload).status_code==401

def test_partial_stream_never_falls_back(tmp_path):
 class Broken(StreamingModel):
  async def answer_stream(self,i,m,emit):
   await emit('Incomplete','ollama');raise ProviderError('broken','Failed')
 cloud=Model('openai');router=Router(AIConfig(db=tmp_path/'db',cloud_enabled=True,openai_key='test',openai_model='test',cloud_on_local_failure=True),Broken('ollama'),cloud)
 async def check():
  async def emit(*args):pass
  with pytest.raises(ProviderError,match='interrupted'):await router.answer({'mode':'AUTO','cloud_allowed':True,'verbosity':'Concise'},[],'Hello',True,on_chunk=emit)
 asyncio.run(check());assert not cloud.calls

def test_real_ollama_stream_contract_and_metrics():
 def transport(request):
  if request.method=='GET':return httpx.Response(200,json={'models':[{'name':'test:latest'}]})
  assert json.loads(request.content)['stream'] is True
  data=[{'message':{'content':'One. '}},{'message':{'content':'Two.'}},{'done':True,'model':'test','eval_count':3,'message':{'content':''}}]
  return httpx.Response(200,content='\n'.join(map(json.dumps,data)))
 chunks=[]
 async def check():
  async def emit(text,provider):chunks.append(text)
  return await Ollama('http://localhost:11434','test',10,httpx.MockTransport(transport)).answer_stream('prompt',[],emit)
 result=asyncio.run(check());assert chunks==['One. ','Two.'];assert result.text=='One. Two.' and result.metrics['first_token_ms']>=0

def test_fast_aliases_and_clock_bypass_model(tmp_path):
 assert parse_command('Set a 10-minute oven timer').arguments['seconds']==600
 assert parse_command("What's the time?").name=='clock'
 assert parse_command('Do not set a 10-minute oven timer') is None
 model=Model('ollama')
 with TestClient(create_app(Config(api_key='only-for-testing'),router=Router(AIConfig(db=tmp_path/'db'),model))) as c:
  h,_=terminal(c)
  for text in ['Set a 10-minute oven timer',"What's the time?"]:
   r=turn(c,h,text);assert r.status_code==200 and r.json()['provider']=='local_tool'
 assert not model.calls

def test_two_terminal_arbitration_priority_and_replays():
 async def check():
  coordinator=Coordinator(window=.01,lifetime=1)
  a=Detection(event=uuid4(),level_dbfs=-20,priority=0);b=Detection(event=uuid4(),level_dbfs=-21,priority=2)
  first,second=await asyncio.gather(coordinator.claim('a',a),coordinator.claim('b',b))
  assert not first['accepted'] and second['accepted']
  assert await coordinator.claim('b',b)==second
  assert not coordinator.authorize('a',second['claim'],'turn')
  assert coordinator.authorize('b',second['claim'],'turn')
  assert coordinator.authorize('b',second['claim'],'turn')
  assert not coordinator.authorize('b',second['claim'],'different')
  assert not coordinator.release('a',second['claim'])
  assert coordinator.release('b',second['claim'])
 asyncio.run(check())

def test_local_context_preserves_prefix_compacts_and_isolates_sessions():
 from astra_core.context_cache import LocalContext
 cache=LocalContext(capacity=2,limit=2000)
 turns=[{'id':str(i),'heard':f'question {i}','response':'Answer '+str(i),'local_only':True} for i in range(12)]
 first=cache.get('a','one',turns[:4]);second=cache.get('a','one',turns[:5]);assert second[:len(first)]==first
 assert cache.get('b','two',[])==[]
 assert cache.get('a','new',[])==[]
 for i in range(5,12):context=cache.get('a','one',turns[:i])
 assert len(cache.entries)<=2
 assert all(item['_local_only'] for item in context)
 assert len(turns)==12  # Compaction never alters persistent input records.

@pytest.mark.parametrize('text',['Set a two-minute oven timer','Could you set a five minute timer for me','Pause the movie'])
def test_spoken_fast_path_variants(text):
 assert parse_command(text) is not None


def test_expired_claim_rejects_new_turn_and_audio_metadata_is_forbidden():
 from pydantic import ValidationError
 async def check():
  c=Coordinator(window=.001,lifetime=.001)
  result=await c.claim('terminal',Detection(event=uuid4(),level_dbfs=-20))
  await asyncio.sleep(.005)
  assert not c.authorize('terminal',result['claim'],'new-turn')
 asyncio.run(check())
 with pytest.raises(ValidationError):Detection(event=uuid4(),level_dbfs=-20,audio='forbidden')

def test_voice_round_capacity_is_bounded():
 async def check():
  c=Coordinator(window=.01)
  tasks=[asyncio.create_task(c.claim(str(i),Detection(event=uuid4(),group='g'+str(i),level_dbfs=-20))) for i in range(40)]
  results=await asyncio.gather(*tasks)
  assert len(c.rounds)<=32
  assert sum(x.get('reason')=='capacity' for x in results)==8
 asyncio.run(check())

def test_fast_english_reuses_local_model_and_auto_keeps_configured_model(monkeypatch):
 import sys,types,numpy as np
 from astra_core.engines import Whisper
 made=[]
 class Fake:
  def __init__(self,name,**options):made.append((name,options));self.name=name
  def transcribe(self,audio,**kwargs):return iter([types.SimpleNamespace(text='Recognized')]),types.SimpleNamespace(language='en')
 monkeypatch.setitem(sys.modules,'faster_whisper',types.SimpleNamespace(WhisperModel=Fake))
 engine=Whisper(Config());pcm=(np.ones(16000)*3000).astype('<i2').tobytes()
 assert engine.transcribe_english(pcm,16000)[0]=='Recognized'
 engine.transcribe_english(pcm,16000);engine.transcribe(pcm,16000)
 assert [x[0] for x in made]==['tiny.en','base']
 assert made[0][1]['local_files_only'] is True

def test_missing_fast_model_falls_back_without_repeated_load_attempts(monkeypatch):
 import sys,types,numpy as np
 from astra_core.engines import Whisper
 made=[]
 class Fake:
  def __init__(self,name,**options):
   made.append(name)
   if name=='tiny.en':raise ValueError('Not cached')
  def transcribe(self,audio,**kwargs):return iter([types.SimpleNamespace(text='Recognized')]),types.SimpleNamespace(language='en')
 monkeypatch.setitem(sys.modules,'faster_whisper',types.SimpleNamespace(WhisperModel=Fake))
 engine=Whisper(Config());pcm=(np.ones(16000)*3000).astype('<i2').tobytes()
 engine.transcribe_english(pcm,16000);engine.transcribe_english(pcm,16000)
 assert made==['tiny.en','base']


@pytest.mark.parametrize('text',['Turn on the living room','Turn on the living ground','Check the garage light status'])
def test_room_power_and_status_bypass_model(text):
 assert parse_command(text).name=='lighting'

def test_simple_room_command_does_not_guess_complex_exclusions():
 assert parse_command('Turn on the living room except the corner') is None
 assert parse_command('Turn on the living room and turn off the garage') is None



def test_time_date_and_identity_use_core_runtime_tools():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from astra_core.assistant_tools import AssistantTools, parse_command

    async def run():
        tools = AssistantTools(None, None, None, None, None)
        now = datetime.now(ZoneInfo("America/Chicago"))
        for question, name, expected in (
            ("What time is it?", "clock", now.tzname()),
            ("after what time is it?", "clock", now.tzname()),
            ("What time is it right now?", "clock", now.tzname()),
            ("What time zone are we in?", "timezone", "America/Chicago"),
            ("And what's today's date?", "date", str(now.year)),
            ("What day is it?", "date", now.strftime("%A")),
            ("What is your name?", "identity", "ASTRA"),
        ):
            call = parse_command(question)
            assert call.name == name
            result = await tools.run(call, question, None, None, None, None, None)
            assert result.provider == "local_tool" and expected in result.text

    asyncio.run(run())


def test_only_authenticated_wake_capture_is_biased_and_normalized(tmp_path):
    import io
    import wave

    class Recognition:
        text = "Ask the what is two plus two?"

        def transcribe(self, pcm, rate):
            return self.text, "en"

        def transcribe_wake(self, pcm, rate, english):
            assert english
            return self.transcribe(pcm, rate)

    sample = io.BytesIO()
    with wave.open(sample, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(bytes(3200))
    router = Router(AIConfig(db=tmp_path / "db"), Model("ollama"))
    recognizer = Recognition()
    with TestClient(create_app(Config(api_key="only-for-testing"), recognizer=recognizer, router=router)) as client:
        headers, _ = terminal(client)
        speech_headers = {**headers, "Content-Type": "audio/wav", "X-Astra-Transcription-Language": "en"}
        assert client.post("/v1/stt", content=sample.getvalue(), headers=speech_headers).json()["text"].startswith("Ask the")
        claim = client.post("/v1/voice/claim", headers=headers, json={"event": str(uuid4()), "level_dbfs": -20})
        assert claim.json()["accepted"]
        assert client.post("/v1/stt", content=sample.getvalue(), headers=speech_headers).json()["text"] == "ASTRA, what is two plus two?"
        assert client.post("/v1/stt", content=sample.getvalue(), headers={**speech_headers, "X-Astra-Terminal-Secret": "0" * 64}).status_code == 403
        recognizer.text = "Tell me another dirty joke."
        assert client.post("/v1/stt", content=sample.getvalue(), headers=speech_headers).json()["text"] == "ASTRA, Tell me another dirty joke."
        recognizer.text = ""
        assert client.post("/v1/stt", content=sample.getvalue(), headers=speech_headers).json()["status"] == "no_speech"


def test_wake_aliases_keep_meaningful_command_words():
    from astra_core.speech_text import normalize_wake_prefix
    assert normalize_wake_prefix("As star tell me a joke.") == "ASTRA, tell me a joke."
    assert normalize_wake_prefix("Ask Astra, what's your name?") == "ASTRA, what's your name?"
    assert normalize_wake_prefix("Ask the technician.") == "Ask the technician."
    assert normalize_wake_prefix("What is used as star notation?") == "What is used as star notation?"
    assert normalize_wake_prefix("1 is 2 plus 2.") == "ASTRA, What is 2 plus 2?"
    assert normalize_wake_prefix("ASTRA, one is nine minus eight.") == "ASTRA, What is nine minus eight?"
    assert normalize_wake_prefix("One is two plus two in this riddle.") == "One is two plus two in this riddle."


def test_voice_identity_is_authoritative_and_not_sent_to_model(tmp_path):
    model = Model("ollama")
    router = Router(AIConfig(db=tmp_path / "db"), model)
    config = Config(api_key="only-for-testing", shared_voice="af_bella")
    with TestClient(create_app(config, router=router)) as client:
        headers, _ = terminal(client)
        for question, expected in (("What voice are you using?", "Bella, a Kokoro voice that speaks American English"),
                                   ("Are you British?", "American English"),
                                   ("What's your name?", "I’m ASTRA.")):
            r = client.post("/v1/ai/turn", headers=headers, json={"id":str(uuid4()), "text":question, "language":"en"})
            assert r.status_code == 200 and expected in r.json()["response"]
        assert not model.calls


def test_count_request_is_local_without_changing_list_semantics():
    count = parse_command("ASTRA, how many lights are on?")
    assert count.name == "lighting" and count.arguments["count_only"] and count.arguments["only_on"]
    listing = parse_command("Which lights are on?")
    assert listing.name == "lighting" and not listing.arguments["count_only"]


def test_completed_spoken_reply_closes_provider_stream_without_continuation():
 from astra_core.speech_text import SpokenStream
 consumed=[]
 class Stream(httpx.AsyncByteStream):
  async def __aiter__(self):
   for text in ['The Earth rotates. ', 'That creates day and night. ', 'Unsolicited tangent about pizza. ']:
    consumed.append(text)
    yield (json.dumps({'message':{'content':text}})+'\n').encode()
  async def aclose(self):consumed.append('closed')
 def transport(request):
  if request.method=='GET':return httpx.Response(200,json={'models':[{'name':'test:latest'}]})
  return httpx.Response(200,stream=Stream())
 spoken=SpokenStream('Why is there day and night?',early_clause=True);chunks=[]
 async def check():
  async def emit(text,provider):
   chunks.append(spoken.push(text));return not spoken.complete
  return await Ollama('http://localhost:11434','test',10,httpx.MockTransport(transport)).answer_stream('prompt',[],emit)
 result=asyncio.run(check())
 assert ''.join(chunks)=='The Earth rotates. That creates day and night.'
 assert result.metrics['response_bounded'] and consumed[-1]=='closed'
 assert len(consumed)==3 and 'pizza' not in result.text


def test_early_clause_never_drops_rest_of_completed_answer():
 from astra_core.speech_text import SpokenStream
 stream=SpokenStream('Explain stars.',early_clause=True)
 answer='Stars generate light through nuclear fusion, while planets reflect it. Their energy comes from their cores.'
 chunks=[stream.push(answer),stream.push('',final=True)]
 assert ''.join(chunks)==answer
 assert stream.complete
