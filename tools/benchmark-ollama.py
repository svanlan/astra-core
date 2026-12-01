#!/usr/bin/env python3
"""Measure genuine isolated Ollama CPU inference. No production configuration is read."""
import argparse
import concurrent.futures
import json
import platform
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--pid',type=int,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--url',default='http://127.0.0.1:11434')
p.add_argument('--hardware',default=f'{platform.system()} {platform.release()} / {platform.machine()}')
p.add_argument('--threads',type=int,default=4,choices=range(1,17))
p.add_argument('--models',nargs='+',default=['qwen3:4b-instruct-2507-q4_K_M','qwen3:8b-q4_K_M'])
a=p.parse_args()
base=a.url.rstrip('/')
models=a.models
metrics=[];done=threading.Event()

def request(path,data=None):
    req=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
    return urllib.request.urlopen(req,timeout=180)

def sample():
    while not done.is_set():
        rows=[]
        for line in subprocess.check_output(['ps','-axo','pid=,ppid=,rss=,%cpu='],text=True).splitlines():
            parts=line.split()
            if len(parts)==4:rows.append((int(parts[0]),int(parts[1]),int(parts[2]),float(parts[3])))
        owned={a.pid}
        for _ in range(4):owned.update(pid for pid,parent,_,_ in rows if parent in owned)
        metrics.append({'rss_kib':sum(rss for pid,parent,rss,cpu in rows if pid in owned),'cpu_percent':sum(cpu for pid,parent,rss,cpu in rows if pid in owned)})
        done.wait(.5)

def run(model,prompt):
    start=time.perf_counter();first=None;parts=[];last={}
    payload={'model':model,'messages':[{'role':'user','content':prompt}],'think':False,'stream':True,'keep_alive':'5m','options':{'num_gpu':0,'num_thread':a.threads,'num_ctx':8192,'num_predict':96,'temperature':0}}
    with request('/api/chat',payload) as response:
        for line in response:
            last=json.loads(line)
            if last.get('error'):raise RuntimeError(last['error'])
            content=last.get('message',{}).get('content','')
            if content:
                if first is None:first=time.perf_counter()-start
                parts.append(content)
    if not parts:raise RuntimeError('No answer: benchmark is invalid.')
    return {'prompt':prompt,'first_token_seconds':first,'total_seconds':time.perf_counter()-start,'response':''.join(parts),
            'load_seconds':last.get('load_duration',0)/1e9,'output_tokens':last.get('eval_count'),
            'prompt_eval_seconds':last.get('prompt_eval_duration',0)/1e9,'generation_seconds':last.get('eval_duration',0)/1e9}

with request('/api/version') as response:version=json.load(response).get('version','unknown')
results=[]
for model in models:
    metrics=[];done.clear();monitor=threading.Thread(target=sample,daemon=True);monitor.start()
    try:
        single=[run(model,x) for x in ['What is a neutron star? Answer in two sentences.','The first color is violet. What color did I name? Answer briefly.','Classify: turn off the garage lights. Reply with JSON containing action and target only.']]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            start=time.perf_counter();jobs=[pool.submit(run,model,'Explain black holes in two sentences.') for _ in range(2)]
            parallel=[job.result() for job in jobs];wall=time.perf_counter()-start
        with request('/api/ps') as response:loaded=json.load(response)
        assert all(item.get('size_vram',0)==0 for item in loaded['models']), 'GPU offload was not disabled'
    finally:
        done.set();monitor.join()
    results.append({'model':model,'single':single,'two_concurrent':parallel,'two_concurrent_wall_seconds':wall,
        'peak_ollama_tree_rss_kib':max(x['rss_kib'] for x in metrics),'peak_ollama_tree_cpu_percent':max(x['cpu_percent'] for x in metrics),'loaded_models':loaded})
    with request('/api/generate',{'model':model,'keep_alive':0}) as response:response.read()
    a.output.write_text(json.dumps({'hardware':a.hardware,'runtime':f'Ollama {version}, CPU, {a.threads} threads, 8192 context, 96-token ceiling','cpu_metric':'Peak sampled ps process-lifetime CPU percentage; 100% is one core','measurements':results},indent=2))
print(a.output)
