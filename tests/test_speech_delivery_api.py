import io,wave
from fastapi.testclient import TestClient
from astra_core.config import Config
from astra_core.intelligence import AIConfig,Router
from test_intelligence import Model


def test_negotiated_speech_delivery_keeps_pcm_auth_and_identity(tmp_path):
 from astra_core.api import create_app
 buffer=io.BytesIO()
 with wave.open(buffer,'wb') as w:w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\x01\x02'*6000)
 audio=buffer.getvalue()
 class Synth:
  def __init__(self):self.calls=[]
  def synthesize(self,text,voice,speed):self.calls.append((text,voice,speed));return audio
 engine=Synth();app=create_app(Config(api_key='only-for-testing',shared_voice='af_bella',shared_speed=1.2),synthesizer=engine,router=Router(AIConfig(db=tmp_path/'db'),Model('ollama')))
 with TestClient(app) as c:
  assert c.post('/v1/tts',json={'text':'Ready'}).status_code==401
  h={'Authorization':'Bearer only-for-testing'}
  compressed=c.post('/v1/tts',headers={**h,'Accept-Encoding':'gzip'},json={'text':'Ready'})
  assert compressed.status_code==200 and compressed.headers['Content-Encoding']=='gzip'
  assert compressed.content==audio  # Standard client transparently decodes HTTP gzip.
  assert compressed.headers['X-Astra-Voice']=='af_bella'
  plain=c.post('/v1/tts',headers={**h,'Accept-Encoding':'gzip;q=0'},json={'text':'Ready'})
  assert plain.content==audio and 'Content-Encoding' not in plain.headers
  assert engine.calls==[('Ready','af_bella',1.2),('Ready','af_bella',1.2)]
  metric=c.app.state.performance[-1]
  assert metric['timings']['audio_raw_bytes']==len(audio)
  assert metric['timings']['audio_wire_bytes']==len(audio)

  from test_intelligence import terminal
  signed,_=terminal(c)
  assert c.post('/v1/tts',headers=signed,json={'text':'Ready'}).status_code==200
  metric=c.app.state.performance[-1]
  assert metric['terminal']=='Test terminal' and metric['profile']=='family'
  assert 'Ready' not in str(metric)
