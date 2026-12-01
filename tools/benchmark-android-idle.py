#!/usr/bin/env python3
"""Sample app CPU counters/RAM without microphone recording or transcript inspection."""
import argparse,json,subprocess,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--adb',required=True);p.add_argument('--serial',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();base=[a.adb,'-s',a.serial]
def shell(*args):return subprocess.check_output(base+['shell',*args],text=True)
pid=shell('pidof','org.astra.terminal').strip();assert pid.isdigit()
def sample():
 raw=shell('run-as','org.astra.terminal','cat','/proc/'+pid+'/stat').rsplit(')',1)[1].split();status=shell('run-as','org.astra.terminal','cat','/proc/'+pid+'/status');memory={x.split(':')[0]:int(x.split()[1]) for x in status.splitlines() if x.startswith(('VmRSS:','VmHWM:'))};return {'time':time.monotonic(),'ticks':int(raw[11])+int(raw[12]),**memory}
hz=int(shell('/data/local/tmp/astra-m85-wake/android-audio-probe','--clock-ticks').strip());before=sample();rows=[]
for _ in range(6):
 time.sleep(5);after=sample();rows.append({'seconds':after['time']-before['time'],'cpu_percent_one_core':100*(after['ticks']-before['ticks'])/hz/(after['time']-before['time']),'rss_kib':after['VmRSS'],'peak_rss_kib':after['VmHWM']});before=after
report={'scope':'Actual foreground ASTRA app, whole-process counters including UI/network; live environment, not isolated detector CPU','pid':int(pid),'samples':rows};a.output.write_text(json.dumps(report,indent=2)+'\n');print('Saved CPU/RAM counters for',len(rows),'intervals.')
