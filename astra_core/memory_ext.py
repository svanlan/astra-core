import hashlib
import json
import time
from contextlib import closing
from uuid import uuid4

from .memory import Memory, OwnershipError, timestamp
from .providers import ProviderError


def fingerprint(text, cloud=False):
    return hashlib.sha256(json.dumps([text,cloud],ensure_ascii=False).encode()).hexdigest()


class Store(Memory):
    def receipt(self, terminal, request_id, digest):
        with closing(self.connect()) as db:
            row=db.execute('SELECT * FROM action_receipt WHERE terminal_id=? AND request_id=?',(terminal,request_id)).fetchone()
            if row is None:return None
            if row['fingerprint']!=digest:
                raise ProviderError('reused_turn','This request ID belongs to a different command.',409,False)
            if row['state']!='done':
                raise ProviderError('action_uncertain','This action was interrupted. Verify the actual device state before issuing a new command; it will not be repeated automatically.',409,False)
            return json.loads(row['result'])

    def begin_action(self, terminal, request_id, digest):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM action_receipt WHERE terminal_id=? AND request_id=?',(terminal,request_id)).fetchone():
                raise ProviderError('action_uncertain','An action receipt already exists; no repeated execution.',409,False)
            if db.execute('SELECT COUNT(*) FROM action_receipt WHERE terminal_id=?',(terminal,)).fetchone()[0]>=50000:
                raise ProviderError('receipt_limit','Action receipt capacity reached. Ask the Core administrator to archive receipts; no action was executed.',409,False)
            db.execute('INSERT INTO action_receipt VALUES (?,?,?,\'started\',NULL,?)',(terminal,request_id,digest,timestamp()))

    def finish_action(self, terminal, request_id, turn):
        with closing(self.connect()) as db,db:
            db.execute("UPDATE action_receipt SET state='done',result=? WHERE terminal_id=? AND request_id=?",(json.dumps(turn),terminal,request_id))

    def pending(self, terminal, command, seconds=120):
        key=str(uuid4())
        with closing(self.connect()) as db,db:
            db.execute('DELETE FROM pending_action WHERE expires<?',(time.time()-86400,))
            db.execute('INSERT INTO pending_action VALUES (?,?,?,?,\'pending\')',(key,terminal,json.dumps(command),time.time()+seconds))
        return key

    def consume_pending(self, terminal, key):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT command FROM pending_action WHERE id=? AND terminal_id=? AND state='pending' AND expires>?",(key,terminal,time.time())).fetchone()
            if row is None:raise ProviderError('confirmation_expired','Confirmation is expired, already used, or belongs to another terminal.',409,False)
            db.execute("UPDATE pending_action SET state='used' WHERE id=?",(key,))
            return json.loads(row['command'])

    def facts(self, terminal, name=None, value=None, forget=False, *, profile="family"):
        # Keep legacy, unlabelled facts intact. Do not guess who was authorized to read them.
        scope = (terminal,profile)
        with closing(self.connect()) as db,db:
            if forget:
                db.execute('DELETE FROM profile_fact WHERE terminal_id=? AND profile=? AND name=?',(*scope,name))
            elif name is not None and value is not None:
                if db.execute('SELECT COUNT(*) FROM profile_fact WHERE terminal_id=? AND profile=?',scope).fetchone()[0]>=64 and not db.execute('SELECT 1 FROM profile_fact WHERE terminal_id=? AND profile=? AND name=?',(*scope,name)).fetchone():
                    raise ProviderError('memory_limit','At most 64 explicit preferences may be saved.',409,False)
                db.execute('INSERT OR REPLACE INTO profile_fact VALUES (?,?,?,?)',(*scope,name,value))
            return [dict(row) for row in db.execute('SELECT name,value FROM profile_fact WHERE terminal_id=? AND profile=? ORDER BY name',scope)]

    def clear_profile_history(self,terminal,profile):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''UPDATE action_receipt SET state='forgotten',result=NULL WHERE terminal_id=?
                AND json_extract(result,'$.context_profile')=?''',(terminal,profile))
            db.execute('''DELETE FROM turn WHERE conversation_id IN (SELECT id FROM conversation WHERE terminal_id=?)
                AND (conversation_id,id) IN (SELECT conversation_id,turn_id FROM turn_meta
                WHERE json_extract(data,'$.context_profile')=?)''',(terminal,profile))

    def conversations(self, terminal, profile=None):
        if profile is not None:
            with closing(self.connect()) as db:
                return [dict(row) for row in db.execute('''SELECT c.id,c.started,count(*) AS turns,
                    (SELECT content FROM message WHERE conversation_id=c.id AND role='user' ORDER BY timestamp LIMIT 1) AS title
                    FROM conversation c JOIN turn t ON t.conversation_id=c.id
                    LEFT JOIN turn_meta x ON (x.conversation_id,x.turn_id)=(t.conversation_id,t.id)
                    WHERE c.terminal_id=? GROUP BY c.id
                    HAVING min(coalesce(json_extract(x.data,'$.context_profile'),'')=?)=1
                    ORDER BY c.started DESC LIMIT 50''',(terminal,profile))]
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute('''SELECT c.id,c.started,COUNT(DISTINCT t.id) AS turns,
                (SELECT content FROM message WHERE conversation_id=c.id AND role='user' ORDER BY timestamp LIMIT 1) AS title
                FROM conversation c LEFT JOIN turn t ON t.conversation_id=c.id
                WHERE c.terminal_id=? GROUP BY c.id ORDER BY c.started DESC LIMIT 50''',(terminal,))]

    def select_conversation(self, terminal, key, delete=False, profile=None):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM conversation WHERE id=? AND terminal_id=?',(key,terminal)).fetchone():raise OwnershipError
            if profile is not None and db.execute('''SELECT 1 FROM turn t LEFT JOIN turn_meta x
                    ON (x.conversation_id,x.turn_id)=(t.conversation_id,t.id)
                    WHERE t.conversation_id=? AND coalesce(json_extract(x.data,'$.context_profile'),'')!=? LIMIT 1''',
                    (key,profile)).fetchone():
                raise OwnershipError
            if delete:
                db.execute("UPDATE action_receipt SET state='forgotten',result=NULL WHERE terminal_id=? AND request_id IN (SELECT id FROM turn WHERE conversation_id=?)",(terminal,key))
                db.execute('DELETE FROM active_session WHERE terminal_id=? AND conversation_id=?',(terminal,key))
                db.execute('DELETE FROM conversation WHERE id=?',(key,))
            else:
                db.execute('INSERT INTO active_session VALUES (?,?) ON CONFLICT(terminal_id) DO UPDATE SET conversation_id=excluded.conversation_id',(terminal,key))

    def search(self, terminal, query, profile=None):
        pattern='%'+query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute('''SELECT m.conversation_id,m.turn_id,m.role,m.content,m.timestamp
                FROM message m JOIN conversation c ON c.id=m.conversation_id
                LEFT JOIN turn_meta x ON (x.conversation_id,x.turn_id)=(m.conversation_id,m.turn_id)
                WHERE c.terminal_id=? AND (? IS NULL OR json_extract(x.data,'$.context_profile')=?) AND m.content LIKE ? ESCAPE '\\' ORDER BY m.timestamp DESC LIMIT 30''',(terminal,profile,profile,pattern))]

    def timers(self, terminal, *, label=None, seconds=None, request_id=None, cancel=None, acknowledge=None,
               pause=None, resume=None, add=None, extra_seconds=0):
        now=time.time()
        with closing(self.connect()) as db,db:
            db.execute("UPDATE assistant_timer SET state='due' WHERE terminal_id=? AND state='active' AND due<=?",(terminal,now))
            if seconds is not None:
                if db.execute("SELECT COUNT(*) FROM assistant_timer WHERE terminal_id=? AND state IN ('active','paused','due')",(terminal,)).fetchone()[0]>=32:
                    raise ProviderError('timer_limit','At most 32 outstanding timers per terminal.',409,False)
                db.execute("INSERT OR IGNORE INTO assistant_timer(id,terminal_id,label,due,state,request_id) VALUES (?,?,?,?,'active',?)",(str(uuid4()),terminal,label,now+seconds,request_id))
            if pause:db.execute("UPDATE assistant_timer SET remaining=MAX(0,due-?),state='paused' WHERE terminal_id=? AND id=? AND state='active'",(now,terminal,pause))
            if resume:db.execute("UPDATE assistant_timer SET due=?+remaining,remaining=0,state='active' WHERE terminal_id=? AND id=? AND state='paused'",(now,terminal,resume))
            if add:
                if type(extra_seconds) is not int or not 1<=extra_seconds<=86400:raise ValueError('Add between 1 second and 24 hours.')
                db.execute("UPDATE assistant_timer SET due=MAX(due,?)+?,remaining=CASE WHEN state='paused' THEN remaining+? ELSE remaining END,state=CASE WHEN state='due' THEN 'active' ELSE state END WHERE terminal_id=? AND id=? AND state IN ('active','paused','due')",(now,extra_seconds,extra_seconds,terminal,add))
            if cancel:
                db.execute("UPDATE assistant_timer SET state='cancelled' WHERE terminal_id=? AND id=? AND state IN ('active','paused','due')",(terminal,cancel))
            if acknowledge:
                db.execute("UPDATE assistant_timer SET state='acknowledged' WHERE terminal_id=? AND id=? AND state='due'",(terminal,acknowledge))
            return [dict(row) for row in db.execute("SELECT id,label,due,state,remaining FROM assistant_timer WHERE terminal_id=? AND state IN ('active','paused','due') ORDER BY due LIMIT 32",(terminal,))]

    def acknowledge_terminal_action(self, terminal, request_id, action_id, success, message, outcome=None):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT result FROM action_receipt WHERE terminal_id=? AND request_id=? AND state='done'",(terminal,request_id)).fetchone()
            if row is None:raise OwnershipError
            turn=json.loads(row['result']);tool=turn.get('tool') or {};action=tool.get('terminal_action') or {}
            if action.get('id')!=action_id:raise OwnershipError
            expected={'media_play':'playing','media_resume':'playing','media_next':'playing','media_pause':'paused','media_stop':'stopped','open_observatory':'opened','cinema_details':'opened','cinema_play':'playing'}.get(action.get('action'))
            if success and outcome is not None and outcome!=expected:
                raise ProviderError('invalid_action_outcome','The acknowledgement does not match the requested action.',422,False)
            if action.get('state')!='pending':return turn
            if success and time.time()>action.get('expires',0):
                success=False;message='The terminal action expired; completion was not confirmed.'
            action['state']='succeeded' if success else 'failed'
            # Client supplies an enum outcome, not arbitrary assistant narration.
            response=message[:300]
            turn['response']=response;tool['status']=action['state']
            db.execute('UPDATE action_receipt SET result=? WHERE terminal_id=? AND request_id=?',(json.dumps(turn),terminal,request_id))
            matches=db.execute('SELECT conversation_id,data FROM turn_meta WHERE turn_id=?',(request_id,)).fetchall()
            for item in matches:
                owner=db.execute('SELECT terminal_id FROM conversation WHERE id=?',(item['conversation_id'],)).fetchone()
                if owner and owner[0]==terminal:
                    meta=json.loads(item['data']);meta['tool']=tool
                    db.execute('UPDATE turn_meta SET data=? WHERE conversation_id=? AND turn_id=?',(json.dumps(meta),item['conversation_id'],request_id))
                    db.execute("UPDATE message SET content=? WHERE conversation_id=? AND turn_id=? AND role='assistant'",(response,item['conversation_id'],request_id))
            return turn
