#!/usr/bin/env python3
"""CPU beam-search comparison on identical synthetic speech, outside production state."""
import argparse,io,json,re,time,statistics,math,wave
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
from faster_whisper import WhisperModel
import numpy as np
model=WhisperModel('base',device='cpu',compute_type='int8',cpu_threads=4,download_root=str(a.fixtures/'whisper-cache'))
manifest=json.loads((a.fixtures/'manifest.json').read_text())
def words(text,wake=False):
 text=text.lower()
 if wake:text=re.sub(r'^\s*(?:astra|asdra|astro|aster|a star|asra)[, .:!?]*','',text)
 return re.findall(r'[a-z0-9]+',text)
def errors(a,b):
 prev=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  row=[i]
  for j,y in enumerate(b,1):row.append(min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y)))
  prev=row
 return prev[-1]
results=[]
for beam in [5,1,2]:
 rows=[]
 for case in manifest:
  with wave.open(str(a.fixtures/case['file']),'rb') as f:audio=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
  start=time.perf_counter();segments,info=model.transcribe(audio,beam_size=beam,vad_filter=True,condition_on_previous_text=False);text=' '.join(x.text.strip() for x in segments);elapsed=time.perf_counter()-start
  target='What is a neutron star?' if case['expected'] else case['text'];wanted=words(target);heard=words(text,case['expected'])
  rows.append({'file':case['file'],'seconds':elapsed,'text':text,'word_errors':errors(wanted,heard),'reference_words':len(wanted)})
 samples=sorted(x['seconds'] for x in rows)
 results.append({'beam':beam,'samples':len(rows),'p50_seconds':statistics.median(samples),'p95_seconds':samples[math.ceil(.95*len(samples))-1] if len(samples)>=20 else None,'word_errors':sum(x['word_errors'] for x in rows),'reference_words':sum(x['reference_words'] for x in rows),'rows':rows})
 print('beam',beam,'median',results[-1]['p50_seconds'],'word errors',results[-1]['word_errors'],flush=True)
a.output.write_text(json.dumps({'scope':'Same synthetic waveforms, same base CPU int8 model, 4 CPU threads; no production model restart','results':results},indent=2)+'\n')
