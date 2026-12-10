import datetime,io,json,sqlite3
from pathlib import Path
import pytest

SOURCE=(Path(__file__).parents[1]/'deployment/ubuntu/maintenance-gate.sh').read_text().split("<<'PY'\n",1)[1].rsplit('\nPY',1)[0]

@pytest.mark.parametrize('unsafe',['armed','active','voice','media','live_incident',None])
def test_final_gate_requires_fresh_idle_disarmed_terminals(tmp_path,monkeypatch,unsafe):
 import time,urllib.request
 path=tmp_path/'admin.sqlite3'
 with sqlite3.connect(path) as db:
  db.executescript('CREATE TABLE terminal_reported_state(terminal_id TEXT,state_json TEXT,reported_at TEXT); CREATE TABLE terminal_commands(id TEXT,terminal_id TEXT,command TEXT,args_json TEXT,status TEXT,created_at TEXT,expires_at TEXT,acked_at TEXT);')
  db.execute("INSERT INTO terminal_reported_state VALUES('fixture','{}','2000-01-01T00:00:00+00:00')")
 def report(_):
  state={'connected':True,'security':{'sentinelArmed':unsafe=='armed','sentinelActive':unsafe=='active'},'echo':{'phase':'SPEAKING' if unsafe=='voice' else 'IDLE'},'media':{'playing':unsafe=='media'}}
  with sqlite3.connect(path) as db:db.execute('UPDATE terminal_reported_state SET state_json=?,reported_at=?',(json.dumps(state),datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()))
  with sqlite3.connect(path) as db:db.execute("UPDATE terminal_commands SET status='succeeded',acked_at=?",(datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),))
 monkeypatch.setattr(time,'sleep',report)
 monkeypatch.setattr(urllib.request,'urlopen',lambda *a,**kw:io.StringIO(json.dumps({'armed_cameras':{},'active_incidents':[{}] if unsafe=='live_incident' else []})))
 body=SOURCE.replace("'/var/lib/astra/nexus-admin.sqlite3'",repr(str(path)))
 if unsafe:
  with pytest.raises(SystemExit,match='Maintenance blocked'):exec(compile(body,'maintenance-fixture','exec'),{})
 else:exec(compile(body,'maintenance-fixture','exec'),{})
 with sqlite3.connect(path) as db:assert db.execute('SELECT command FROM terminal_commands').fetchone()[0]=='get_diagnostics'


def test_gate_runs_before_service_stop():
 text=(Path(__file__).parents[1]/'deployment/ubuntu/deploy.sh').read_text()
 assert text.index('/maintenance-gate.sh')<text.index('systemctl stop "$astra_unit"')
