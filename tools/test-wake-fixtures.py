#!/usr/bin/env python3
"""Run real offline native capture with synthetic fixtures, locally or on an ADB device."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--probe',required=True);p.add_argument('--models',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--adb');p.add_argument('--serial');p.add_argument('--threshold',default='.5');a=p.parse_args()
base=[a.adb]+(['-s',a.serial] if a.serial else []) if a.adb else []
if base:
 subprocess.run(base+['push',a.probe,a.models,str(a.fixtures),'/data/local/tmp/astra-m85-wake/'],check=True,stdout=subprocess.DEVNULL)
 subprocess.run(base+['shell','chmod','755','/data/local/tmp/astra-m85-wake/'+Path(a.probe).name],check=True)
rows=[]
for manifest in ['manifest.json','extra-manifest.json','acceptance-manifest.json']:
 if not (a.fixtures/manifest).exists():continue
 for case in json.loads((a.fixtures/manifest).read_text()):
  args=[a.probe,a.models,str(a.fixtures/case['file']),a.threshold]+(['busy'] if case.get('busy') else [])
  if base:
   root='/data/local/tmp/astra-m85-wake/';args=base+['shell','cd '+root+' && LD_LIBRARY_PATH=. ./'+Path(a.probe).name+' '+Path(a.models).name+' '+a.fixtures.name+'/'+case['file']+' '+a.threshold+(' busy' if case.get('busy') else '')]
  result=subprocess.run(args,check=True,text=True,capture_output=True);events=[json.loads(x) for x in result.stdout.splitlines() if x.startswith('{')];row={**case,**events[-1],'events':events[:-1]}
  if case.get('expect_timeout'):ok=row['wakes']==1 and row['timeouts']==1 and row['commands']==0
  elif case.get('busy'):ok=row['stops']==1 and row['wakes']==row['commands']==0
  elif case['expected']:ok=row['wakes']==row['commands']==1
  else:ok=row['wakes']==row['commands']==row['stops']==0
  row['passed']=ok;rows.append(row);print(case['file'], 'PASS' if ok else 'FAIL',flush=True)
a.output.write_text(json.dumps({'scope':'Synthetic file input through native detector; not a microphone acceptance test','passed':sum(x['passed'] for x in rows),'failed':sum(not x['passed'] for x in rows),'cases':rows},indent=2)+'\n')
raise SystemExit(any(not x['passed'] for x in rows))
