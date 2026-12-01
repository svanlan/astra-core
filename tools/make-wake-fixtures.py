import os,sys,io,wave,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
os.environ['HF_HUB_CACHE']=str(Path('build/milestone8-speech-models/huggingface').resolve());os.environ['HF_HUB_OFFLINE']='0'
os.environ['OMP_NUM_THREADS']='4'
import numpy as np
from scipy.signal import resample_poly
from astra_core.engines import Kokoro
from astra_core.config import Config
engine=Kokoro(Config());root=Path('build/milestone85/wake-fixtures');root.mkdir(exist_ok=True)
def pcm(text,voice):
 data=engine.synthesize(text,voice,1.0)
 with wave.open(io.BytesIO(data),'rb') as f:return resample_poly(np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32),2,3).astype('<i2')
def save(name,samples):
 with wave.open(str(root/(name+'.wav')),'wb') as f:f.setparams((1,2,16000,0,'NONE','not compressed'));f.writeframes(samples.tobytes())
manifest=[]
for voice in Config().voices:
 wake=pcm('Astra.',voice);command=pcm('What is a neutron star?',voice)
 for kind,gap in [('continuous-splice',0),('paused',.7)]:
  name=voice+'-'+kind;samples=np.concatenate([np.zeros(3200,dtype='<i2'),wake,np.zeros(int(gap*16000),dtype='<i2'),command,np.zeros(16000,dtype='<i2')]);save(name,samples);manifest.append({'file':name+'.wav','expected':True,'wake_end_seconds':.2+len(wake)/16000,'scope':'Synthetic splice with exact boundary'})
 name=voice+'-natural';save(name,np.concatenate([np.zeros(3200,dtype='<i2'),pcm('Astra, what is a neutron star?',voice),np.zeros(16000,dtype='<i2')]));manifest.append({'file':name+'.wav','expected':True,'scope':'Natural synthetic continuous utterance; wake endpoint not independently aligned'})
for index,text in enumerate(['A star is bright.','Astronomy is interesting.','Extra salt please.','Turn off the garage lights.','Pause the radio.','An asteroid is approaching.','Ask her about the weather.','Yesterday was Tuesday.','Stop talking.','The master volume is low.']):
 name=f'negative-{index}';save(name,np.concatenate([pcm(text,'am_michael'),np.zeros(16000,dtype='<i2')]));manifest.append({'file':name+'.wav','expected':False,'text':text})
(root/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('Created',len(manifest),'synthetic wake fixtures.')
