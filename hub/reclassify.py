"""Recompute derived command classifications from preserved originals, publish atomically."""
import hashlib
import json
import sqlite3
import time
from .collect import classify,now
from .store import connect,dumps
from .verification import analyze,exit_code,VERSION

CANDIDATES="(kind='response_item' AND tool IN ('exec','exec_command','shell','shell_command','functions.exec_command')) OR (kind='event_msg' AND tool='command') OR action IN ('test.run','build.run','test.command','build.command','verification.command','test.invocation','build.invocation')"

def token_fingerprint(c):
    h=hashlib.sha256()
    for row in c.execute('SELECT id,event,input,cached,output,reasoning,basis FROM requests ORDER BY id'):h.update(dumps(list(row)).encode())
    return h.hexdigest()

def counts(c):
    return [dict(r) for r in c.execute("SELECT action,outcome,count(*) n FROM events WHERE action IN ('test.run','build.run','test.command','build.command','verification.command','test.invocation','build.invocation') GROUP BY action,outcome ORDER BY action,outcome")]

def reclassify(progress=None):
    import fcntl
    from . import store
    store.STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    lock=open(store.STATE/'collector.lock','a+')
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Pause the collector before rebuilding; another collector or rebuild owns the archive lock.')
        return _reclassify(progress)
    finally:lock.close()


def _reclassify(progress=None):
    c=connect();start=time.monotonic();before=token_fingerprint(c);old_counts=counts(c)
    raw_before=tuple(c.execute('SELECT count(*),sum(length(raw)) FROM events').fetchone())
    c.execute("INSERT OR REPLACE INTO meta VALUES('classification_rebuild','staging')");c.commit()
    c.execute('INSERT OR IGNORE INTO classification_history SELECT id,1,action,outcome FROM events WHERE ('+CANDIDATES+') AND id NOT IN (SELECT event FROM classification_history)')
    c.commit();last=0;processed=0
    while True:
        rows=c.execute('SELECT rowid,id,profile,session,turn,cwd,raw FROM events WHERE rowid>? AND ('+CANDIDATES+') ORDER BY rowid LIMIT 250',(last,)).fetchall()
        if not rows:break
        for row in rows:
            d=json.loads(row['raw']);v=analyze(d);tool,action,outcome,duration,paths=classify(d,{'cwd':row['cwd']},v)
            c.execute('INSERT OR REPLACE INTO command_classifications VALUES(?,?,?,?,?)',(row['id'],VERSION,v['source'],v['parse_status'],dumps(v)))
            c.execute('INSERT OR REPLACE INTO classification_history VALUES(?,?,?,?)',(row['id'],VERSION,action,outcome))
            if v['source']=='execution':c.execute('INSERT OR IGNORE INTO command_projection_turns VALUES(?,?,?)',(row['profile'],row['session'],row['turn']))
            last=row['rowid'];processed+=1
        c.commit()
        if progress and processed%2500==0:progress({'staged':processed,'seconds':round(time.monotonic()-start,1)})
    # A turn's typed execution projection is authoritative for counts; do not
    # infer that different IDs with similar command text are independent runs.
    c.execute("""UPDATE classification_history SET action=replace(replace(action,'.run','.invocation'),'.command','.invocation'),outcome=NULL
      WHERE version=? AND action IN ('test.run','build.run','test.command','build.command','verification.command') AND event IN
      (SELECT e.id FROM events e JOIN command_classifications v ON v.event=e.id AND v.version=?
       JOIN command_projection_turns t ON t.profile=e.profile AND t.session=e.session AND t.turn IS e.turn
       WHERE v.source='invocation')""",(VERSION,VERSION));c.commit()
    if progress:progress({'phase':'reconciling_receipts','staged':processed})
    receipts=c.execute("""SELECT o.id receipt,o.raw,h.event call,v.details FROM classification_history h
      CROSS JOIN command_classifications v ON v.event=h.event AND v.version=h.version AND v.source='invocation'
      CROSS JOIN events e ON e.id=h.event CROSS JOIN identities ci ON ci.event=e.id
      CROSS JOIN identities oi INDEXED BY identities_operation ON oi.operation=ci.operation
      CROSS JOIN events o ON o.id=oi.event
      WHERE h.version=? AND h.action IN ('test.run','build.run') AND o.profile=e.profile AND o.session=e.session
      AND o.action IN ('function_call_output','custom_tool_call_output') ORDER BY o.ts""",(VERSION,)).fetchall()
    for row in receipts:
        code=exit_code(json.loads(row['raw'])['payload'].get('output'))
        if code is None:continue
        outcome='passed' if code==0 else 'failed';v=json.loads(row['details']);v.update(exit_code=code,outcome=outcome,outcome_source=row['receipt'])
        c.execute('UPDATE classification_history SET outcome=? WHERE event=? AND version=?',(outcome,row['call'],VERSION))
        c.execute('UPDATE command_classifications SET details=? WHERE event=? AND version=?',(dumps(v),row['call'],VERSION))
    c.commit()
    if progress:progress({'phase':'publishing','receipts':len(receipts)})
    # Publish derived columns and version together. Raw events and token ledger never change.
    with c:
        c.execute('''UPDATE events SET action=(SELECT action FROM classification_history h WHERE h.event=events.id AND h.version=?),
        outcome=(SELECT outcome FROM classification_history h WHERE h.event=events.id AND h.version=?)
        WHERE id IN (SELECT event FROM classification_history WHERE version=?)''',(VERSION,VERSION,VERSION))
        c.execute("INSERT OR REPLACE INTO meta VALUES('classifier_version',?)",(str(VERSION),))
        c.execute("INSERT OR REPLACE INTO meta VALUES('classification_updated_at',?)",(now(),))
        c.execute("INSERT OR REPLACE INTO meta VALUES('classification_rebuild','complete')")
    after=token_fingerprint(c);raw_after=tuple(c.execute('SELECT count(*),sum(length(raw)) FROM events').fetchone())
    if before!=after or raw_before!=raw_after:raise RuntimeError('Source/token preservation invariant failed')
    report={'classifier_version':VERSION,'processed_events':processed,'seconds':round(time.monotonic()-start,3),'before':old_counts,'after':counts(c),'token_fingerprint_before':before,'token_fingerprint_after':after,'raw_rows_and_characters_before':raw_before,'raw_rows_and_characters_after':raw_after,'preservation_verified':True}
    c.execute("INSERT OR REPLACE INTO meta VALUES('classification_last_report',?)",(dumps(report),));c.commit();c.close();return report
