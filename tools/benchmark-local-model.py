#!/usr/bin/env python3
"""Benchmark a local CPU llama-server. No Core settings, state, or credentials are read."""
import argparse
import concurrent.futures
import json
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--model', required=True)
parser.add_argument('--pid', type=int, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()


def run(prompt):
    started = time.monotonic()
    first = None
    parts = []
    payload = {'model': args.model, 'messages': [{'role': 'user', 'content': prompt}],
               'max_tokens': 96, 'temperature': 0, 'stream': True,
               'chat_template_kwargs': {'enable_thinking': False}}
    request = urllib.request.Request('http://127.0.0.1:18769/v1/chat/completions',
        data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=180) as response:
        for line in response:
            if not line.startswith(b'data: ') or line.strip() == b'data: [DONE]':
                continue
            obj = json.loads(line[6:])
            content = (obj.get('choices') or [{}])[0].get('delta', {}).get('content', '')
            if content:
                if first is None:
                    first = time.monotonic() - started
                parts.append(content)
    if not parts:
        raise RuntimeError('No visible answer: discard this run and check the thinking/template settings.')
    return {'prompt': prompt, 'first_token_seconds': first,
            'total_seconds': time.monotonic() - started, 'response': ''.join(parts)}


metrics = []
finished = threading.Event()


def sample():
    while not finished.is_set():
        output = subprocess.check_output(['ps', '-p', str(args.pid), '-o', 'rss=,%cpu='], text=True).split()
        if len(output) == 2:
            metrics.append({'rss_kib': int(output[0]), 'cpu_percent': float(output[1])})
        finished.wait(.5)


monitor = threading.Thread(target=sample, daemon=True)
monitor.start()
try:
    results = [run(prompt) for prompt in [
        'What is a neutron star? Answer in two sentences.',
        'The first color is violet. What color did I name? Answer briefly.',
        'Classify: turn off the garage lights. Reply with JSON containing action and target only.']]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        start = time.monotonic()
        jobs = [pool.submit(run, 'Explain black holes in two sentences.') for _ in range(2)]
        concurrent = [job.result() for job in jobs]
        elapsed = time.monotonic() - start
finally:
    finished.set()
    monitor.join()
args.output.write_text(json.dumps({
    'model': args.model,
    'runtime': 'Ollama v0.40.17 bundled llama-server; official Qwen3 template, enable_thinking=false; not an Ollama HTTP end-to-end benchmark',
    'hardware': 'Apple M5 / 16 GiB; CPU only, 4 threads, ngl=0, context=8192, one inference slot',
    'single': results, 'concurrent_two': concurrent, 'concurrent_wall_seconds': elapsed,
    'peak_rss_kib': max(sample['rss_kib'] for sample in metrics),
    'peak_process_cpu_percent': max(sample['cpu_percent'] for sample in metrics),
    'samples': metrics}, indent=2))
print(args.output)
