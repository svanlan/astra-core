import asyncio
import json
import httpx
import pytest
from astra_core import intelligence
from astra_core.intelligence import AIConfig,Router,primary_keep_alive
from astra_core.providers import Ollama,ProviderError


def test_primary_hot_override_and_rollback_do_not_pin_fallback(tmp_path,monkeypatch):
 path=tmp_path/'routing.json';monkeypatch.setattr(intelligence,'OLLAMA_SETTINGS',path)
 monkeypatch.delenv('ASTRA_OLLAMA_KEEP_ALIVE',raising=False)
 assert primary_keep_alive()=='30m'
 router=Router(AIConfig(ollama_url='http://192.168.68.81:11434',ollama_model='fixture',ollama_fallback_enabled=True,ollama_fallback_url='http://127.0.0.1:11434'))
 assert router.local.primary.keep_alive()=='30m'
 assert router.local.backup.keep_alive=='30m'
 path.write_text(json.dumps({'ASTRA_OLLAMA_KEEP_ALIVE':'-1m'}))
 assert router.local.primary.keep_alive()=='-1m'
 path.write_text('{}')
 assert router.local.primary.keep_alive()=='30m'
 assert router.local.backup.keep_alive=='30m'


@pytest.mark.parametrize('bad',['forever','-2','1s; exit','-1m garbage'])
def test_invalid_trial_duration_rejected(tmp_path,monkeypatch,bad):
 path=tmp_path/'routing.json';path.write_text(json.dumps({'ASTRA_OLLAMA_KEEP_ALIVE':bad}));monkeypatch.setattr(intelligence,'OLLAMA_SETTINGS',path)
 with pytest.raises(ValueError,match='keep-alive'):primary_keep_alive()


def test_supported_duration_serialized_for_both_request_paths():
 sent=[]
 def respond(request):
  if request.method=='GET':return httpx.Response(200,json={'models':[{'name':'fixture:latest'}]})
  body=json.loads(request.content);sent.append(body['keep_alive'])
  if body['stream']:
   return httpx.Response(200,text=json.dumps({'message':{'content':'Ready.'},'done':True})+'\n')
  return httpx.Response(200,json={'message':{'content':'Ready.'}})
 adapter=Ollama('http://localhost:11434','fixture',10,httpx.MockTransport(respond),keep_alive=lambda:'-1m')
 async def run():
  await adapter.answer('Fixture',[])
  await adapter.answer_stream('Fixture',[],lambda *args:asyncio.sleep(0))
 asyncio.run(run());assert sent==['-1m','-1m']
