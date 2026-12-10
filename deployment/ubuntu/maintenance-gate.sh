#!/usr/bin/env bash
# Recheck immediately before Core stops: staging dependencies can take minutes.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Maintenance gate requires root.' >&2; exit 1; }
runuser -u astra -- /usr/bin/python3 -B - <<'PY'
import datetime,json,sqlite3,time,urllib.request,uuid
path='/var/lib/astra/nexus-admin.sqlite3'
now=lambda:datetime.datetime.now(datetime.timezone.utc)
with sqlite3.connect('file:'+path+'?mode=rw',uri=True,timeout=5) as db:
    ids=[r[0] for r in db.execute('SELECT terminal_id FROM terminal_reported_state')]
    if not ids:raise SystemExit('Maintenance blocked: no terminal diagnostics available.')
    started=now();expiry=(started+datetime.timedelta(seconds=90)).isoformat()
    commands={}
    for tid in ids:
        commands[tid]='tcmd_'+uuid.uuid4().hex[:12]
        db.execute("INSERT INTO terminal_commands(id,terminal_id,command,args_json,status,created_at,expires_at) VALUES (?,?,'get_diagnostics','{}','queued',?,?)",(commands[tid],tid,started.isoformat(),expiry))
    db.commit()
    deadline=time.monotonic()+25
    while True:
        ready=True
        for tid in ids:
            row=db.execute('SELECT state_json,reported_at FROM terminal_reported_state WHERE terminal_id=?',(tid,)).fetchone()
            ack=db.execute('SELECT status,acked_at FROM terminal_commands WHERE id=?',(commands[tid],)).fetchone()
            # Terminal reports and acknowledgments use whole-second timestamps.
            # Require this request's acknowledgment, not a microsecond comparison.
            if (row is None or ack is None or ack[0]!='succeeded' or not ack[1]
                    or datetime.datetime.fromisoformat(row[1])<started.replace(microsecond=0)
                    or datetime.datetime.fromisoformat(ack[1])<started.replace(microsecond=0)):
                ready=False;continue
            state=json.loads(row[0]);sec=state.get('security') or {};echo=state.get('echo') or {};media=state.get('media') or {}
            if sec.get('sentinelArmed') is not False or sec.get('sentinelActive') is not False:
                raise SystemExit('Maintenance blocked: SENTINEL is armed or active.')
            if state.get('connected') is not True or echo.get('phase')!='IDLE' or media.get('playing') is not False:
                raise SystemExit('Maintenance blocked: terminal is unavailable, speaking/listening, or playing media.')
        if ready:break
        if time.monotonic()>=deadline:raise SystemExit('Maintenance blocked: fresh terminal diagnostics timed out.')
        time.sleep(.5)
    request=urllib.request.Request('http://127.0.0.1:8765/nexus-api/sentinel/overview',headers={'Host':'127.0.0.1:8766'})
    with urllib.request.urlopen(request,timeout=5) as response:sentinel=json.load(response)
    if sentinel.get('active_incidents') or any(sentinel['armed_cameras'].values()):
        raise SystemExit('Maintenance blocked: live SENTINEL activity is present.')
    print('Fresh monitoring-safe maintenance gate passed for',len(ids),'terminals.')
PY
