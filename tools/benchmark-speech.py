#!/usr/bin/env python3
"""Synthetic loopback speech benchmark. Use a voice-profile Python 3.12 environment."""
import argparse,io,json,os,platform,resource,sys,time,wave
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--cache',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--hardware',default=f'{platform.system()} {platform.release()} / {platform.machine()} / CPU / Python {platform.python_version()}');args=p.parse_args()
args.cache.mkdir(parents=True,exist_ok=True)
os.environ['HF_HUB_CACHE']=str(args.cache.resolve()/'huggingface')
os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
from astra_core.config import Config
from astra_core.engines import Kokoro,Whisper
import torch
torch.set_num_threads(4)
result={'hardware':args.hardware,'input':'Synthetic voice only; no microphone recording retained','threads':4}
try:
    synth=Kokoro(Config());start=time.perf_counter()
    wav=synth.synthesize('ASTRA is ready. Turn off the garage lights.','am_michael',1.0)
    result['tts_first_including_weight_download_seconds']=time.perf_counter()-start
    start=time.perf_counter();synth.synthesize('ASTRA is ready. Turn off the garage lights.','am_michael',1.0);result['tts_warm_seconds']=time.perf_counter()-start
    with wave.open(io.BytesIO(wav),'rb') as f:pcm=f.readframes(f.getnframes());rate=f.getframerate();result['audio_seconds']=f.getnframes()/rate
    from faster_whisper import WhisperModel
    recognizer=Whisper(Config());start=time.perf_counter()
    recognizer.model=WhisperModel('base',device='cpu',compute_type='int8',cpu_threads=4,download_root=str(args.cache/'whisper'))
    result['stt_model_load_including_download_seconds']=time.perf_counter()-start
    start=time.perf_counter();text,language=recognizer.transcribe(pcm,rate)
    result.update(stt_first_seconds=time.perf_counter()-start,recognized=text,language=language)
    start=time.perf_counter();recognizer.transcribe(pcm,rate);result['stt_warm_seconds']=time.perf_counter()-start
except Exception as error:
    result['unavailable']=type(error).__name__
result['process_peak_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
args.output.write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)
