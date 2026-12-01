"""Authenticated live speech checks; no credential or household data is printed."""
import asyncio,io,json,sys,time,wave
from pathlib import Path
sys.path.insert(0,'/opt/astra/current')
import httpx
from astra_core.operations import load_configuration,diagnostics
from astra_core.home.client import HomeAssistant,HomeError
from astra_core.home.lighting import Lighting
s=load_configuration()
report={'diagnostics':asyncio.run(diagnostics(s)),'checks':[]}
async def inventory():
 service=Lighting(s.home,HomeAssistant(s.home))
 try:
  await service.refresh(age=0)
  lights=service.lights()
  return {'status':service.status,'allowlisted_lights':len(lights),'available_lights':sum(light.available for light in lights.values()),'scope':'Read-only registry and state requests; no household actions'}
 except HomeError as error:return {'status':error.code}
 finally:await service.close()
report['home_inventory']=asyncio.run(inventory())
with httpx.Client(base_url='http://127.0.0.1:8765',headers={'Authorization':'Bearer '+s.core.api_key},timeout=180,trust_env=False) as c:
 response=c.get('/v1/voices');response.raise_for_status()
 assert response.json()['default']==s.core.default_voice
 report['checks'].append({'name':'authenticated_voices','status':response.status_code})
 denied=c.get('/v1/voices',headers={'Authorization':'Bearer deliberately-invalid-test-token'})
 assert denied.status_code==401
 report['checks'].append({'name':'invalid_auth_rejected','status':denied.status_code})
 for voice in s.core.voices:
  start=time.perf_counter();response=c.post('/v1/tts',json={'text':'ASTRA is ready. Turn off the garage lights.','voice':voice,'speed':1.0});response.raise_for_status()
  assert response.content[:4]==b'RIFF'
  report['checks'].append({'name':'live_tts_'+voice,'seconds':time.perf_counter()-start,'bytes':len(response.content),'status':response.status_code})
  if voice==s.core.default_voice:sample=response.content
 start=time.perf_counter();response=c.post('/v1/stt',headers={'Content-Type':'audio/wav'},content=sample);response.raise_for_status()
 heard=response.json()
 assert heard['status']=='ok' and 'garage' in heard['text'].lower()
 report['checks'].append({'name':'live_stt_synthetic_loopback','seconds':time.perf_counter()-start,'status':response.status_code,'recognized':heard['text']})
 for speed in [.8,1.2]:
  response=c.post('/v1/tts',json={'text':'Speech speed check.','speed':speed});response.raise_for_status();assert response.content[:4]==b'RIFF'
  report['checks'].append({'name':'live_tts_rate_'+str(speed),'status':response.status_code})
print(json.dumps(report,indent=2))
