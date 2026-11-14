"""Read-only source adapters. Token usage records are authoritative; snapshots never sum."""
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import sqlite3
import subprocess
import time
from pathlib import Path
from .store import connect, dumps, STATE
from .verification import analyze, exit_code, VERSION

DEFAULT_PROFILE = Path.home()/'.codex'

def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def profiles():
    config=STATE/'profiles.json'
    return [Path(p).expanduser() for p in json.loads(config.read_text())] if config.exists() else list(dict.fromkeys([DEFAULT_PROFILE]+([Path(os.environ['CODEX_HOME'])] if os.environ.get('CODEX_HOME') else [])))

def discover_project(c,path,origin=None):
    if not path:return
    if c.execute('SELECT 1 FROM project_roots WHERE root=?',(path,)).fetchone():return
    try:
        r=subprocess.run(['git','-C',path,'rev-parse','--path-format=absolute','--git-common-dir','--show-toplevel'],capture_output=True,text=True,timeout=2)
        values=r.stdout.strip().splitlines()
        if r.returncode==0 and len(values)==2:
            repository,root=values;c.execute('INSERT OR IGNORE INTO project_roots VALUES(?,?,?)',(root,repository,origin))
        else:repository=origin or path
    except (OSError,subprocess.TimeoutExpired):repository=origin or path
    c.execute('INSERT OR IGNORE INTO project_roots VALUES(?,?,?)',(path,repository,origin))

def normalize(path,cwd):
    if not isinstance(path,str) or not path or '\n' in path: return None
    return os.path.normpath(path if path.startswith('/') else os.path.join(cwd or '/',path))

def classify(d,ctx,verification=None):
    verification=analyze(d) if verification is None else verification
    p=d.get('payload') or {}; item=p.get('item') or {}; typ=p.get('type',''); kind=d.get('type','unknown')
    tool=p.get('name') or item.get('tool') or item.get('type') or ''
    action=typ or kind; outcome=None; duration=None; paths=[]
    cwd=item.get('cwd') or ctx.get('cwd','')
    if kind=='response_item' and p.get('type') in ('function_call','custom_tool_call'):
        action='tool.call'; tool=p.get('name','')
        args=p.get('arguments') or p.get('input') or ''
        try: args=json.loads(args)
        except (ValueError,TypeError): pass
        if isinstance(args,dict):
            for k in ('path','file_path'):
                if args.get(k): paths.append((normalize(args[k],args.get('workdir',cwd)),'operand'))
            command=args.get('cmd') or args.get('command') or ''
        else: command=str(args)
        if 'apply_patch' in tool:
            action='file.change'
            for op,path in re.findall(r'^\*\*\* (Add File|Update File|Delete File|Move to): (.+)$',str(command),re.M):
                paths.append((normalize(path,cwd),op))
        elif verification.get('action') and verification['action']!='command.run':action=verification['action']
        elif re.search(r'\b(rg|grep|find)\b',str(command)): action='file.search'
        elif re.search(r'\b(cat|sed|head|tail|read_text)\b',str(command)): action='file.read'
        elif 'search' in tool or 'web' in tool: action='web.activity'
        # Absolute paths in recorded command operands are candidates, not proof of modification.
        for path in re.findall(r'(?<![\w:])(/[\w.~/+ -]+)',str(command)):
            paths.append((normalize(path.strip(),cwd),'command.operand'))
    if typ=='item_completed':
        it=item.get('type','')
        if it=='CommandExecution':
            tool='command'; command=' '.join(item.get('command',[])); action='command.run'
            action=verification.get('action') or 'command.run'
            code=item.get('exit_code');outcome=('passed' if code==0 else 'failed') if code is not None else item.get('status')
            if verification.get('invocations'):outcome=verification.get('outcome')
            dur=item.get('duration') or {};duration=dur.get('secs',0)+dur.get('nanos',0)/1e9 if isinstance(dur,dict) else None
            for op in item.get('parsed_cmd',[]):
                if op.get('path'): paths.append((normalize(op['path'],cwd),op.get('type','operand')))
        elif it=='FileChange':
            action='file.change';outcome=item.get('status')
            for path,v in item.get('changes',{}).items():paths.append((normalize(path,cwd),v.get('type','change')))
        elif it=='McpToolCall': action='plugin.call';tool='/'.join(str(item.get(k) or '') for k in ('server','tool'))
        elif it=='CollabAgentToolCall': action='agent.activity'
        elif it=='ContextCompaction': action='compaction'
        elif it=='Extension': action='web.activity'
    if kind=='compacted':action='compaction'
    if 'guardian' in tool.lower() or 'guardian' in typ.lower():action='guardian'
    return tool,action,outcome,duration,[(p,o) for p,o in paths if p]

def save_classification(c,eid,v,profile,session,turn):
    c.execute('INSERT OR REPLACE INTO command_classifications VALUES(?,?,?,?,?)',(eid,VERSION,v['source'],v['parse_status'],dumps(v)))
    if v['source']=='execution':
        c.execute('INSERT OR IGNORE INTO command_projection_turns VALUES(?,?,?)',(profile,session,turn))
        # Execution projection is the counting authority for this turn. The
        # invocation remains separately searchable; do not guess joins by text/time.
        c.execute("""UPDATE events SET action=replace(replace(action,'.run','.invocation'),'.command','.invocation'),outcome=NULL
          WHERE profile=? AND session=? AND turn IS ? AND action IN ('test.run','build.run','test.command','build.command','verification.command') AND id IN
          (SELECT event FROM command_classifications WHERE version=? AND source='invocation')""",(profile,session,turn,VERSION))
        c.execute("""INSERT OR REPLACE INTO classification_history SELECT e.id,?,e.action,e.outcome FROM events e
          JOIN command_classifications v ON v.event=e.id AND v.version=? AND v.source='invocation'
          WHERE e.profile=? AND e.session=? AND e.turn IS ?""",(VERSION,VERSION,profile,session,turn))
    elif v['source']=='invocation' and v['action'] in ('test.run','build.run','test.command','build.command','verification.command'):
        if c.execute('SELECT 1 FROM command_projection_turns WHERE profile=? AND session=? AND turn IS ?',(profile,session,turn)).fetchone():
            c.execute("UPDATE events SET action=replace(replace(action,'.run','.invocation'),'.command','.invocation'),outcome=NULL WHERE id=?",(eid,))
    c.execute('INSERT OR REPLACE INTO classification_history SELECT id,?,action,outcome FROM events WHERE id=?',(VERSION,eid))


def apply_verification_receipt(c,d,profile,session,receipt):
    p=d.get('payload') or {};code=exit_code(p.get('output'))
    if code is None or not p.get('call_id'):return
    for row in c.execute("""SELECT e.id,v.details FROM events e JOIN identities i ON i.event=e.id
        JOIN command_classifications v ON v.event=e.id AND v.version=?
        WHERE e.profile=? AND e.session=? AND i.operation=? AND v.source='invocation'
        AND e.action IN ('test.run','build.run')""",(VERSION,profile,session,p['call_id'])).fetchall():
        details=json.loads(row['details']);details.update(exit_code=code,outcome=('passed' if code==0 else 'failed'),outcome_source=receipt)
        c.execute('UPDATE events SET outcome=? WHERE id=?',(details['outcome'],row['id']))
        c.execute('UPDATE command_classifications SET details=? WHERE event=? AND version=?',(dumps(details),row['id'],VERSION))
        c.execute('INSERT OR REPLACE INTO classification_history SELECT id,?,action,outcome FROM events WHERE id=?',(VERSION,row['id']))


def event(c,d,ctx,profile,path,offset,line):
    p=d.get('payload') or {};kind=d.get('type','unknown');ts=d.get('timestamp') or ''
    if kind=='session_meta':
        ctx.update(session=p.get('session_id') or p.get('id'),cwd=p.get('cwd',''),account=p.get('creator_account_id'))
        source=p.get('source');parent=None;role=p.get('thread_source') or 'unknown'
        if isinstance(source,dict):
            sub=source.get('subagent',{});spawn=sub.get('thread_spawn',{}) if isinstance(sub,dict) else {};parent=spawn.get('parent_thread_id');role='subagent'
        c.execute('INSERT OR REPLACE INTO sessions VALUES(?,?,?,?,?,?,?)',(ctx.get('session'),profile,ctx.get('cwd'),parent,role,'',dumps(p)))
    if kind=='turn_context':
        ctx.update(turn=p.get('turn_id'),model=p.get('model'),effort=p.get('effort') or p.get('collaboration_mode',{}).get('settings',{}).get('reasoning_effort'),cwd=p.get('cwd',ctx.get('cwd','')))
    if p.get('type')=='thread_settings_applied':
        settings=p.get('thread_settings',{});ctx.update({k:settings[v] for k,v in [('model','model'),('effort','reasoning_effort'),('cwd','cwd')] if v in settings})
    if p.get('type') in ('task_started','turn_started') and p.get('turn_id'):ctx['turn']=p['turn_id']
    session=p.get('thread_id') or ctx.get('session') or 'unknown';turn=p.get('turn_id') or ctx.get('turn');model=ctx.get('model');effort=ctx.get('effort');cwd=ctx.get('cwd')
    # Replayed physical segments retain ordinals; identical copies share identity and usage.
    eid=digest(profile+'|'+session+'|'+dumps(d))
    c.execute('INSERT OR IGNORE INTO refs VALUES(?,?,?,?)',(eid,str(path),offset,line))
    if c.execute('SELECT 1 FROM events WHERE id=?',(eid,)).fetchone():return
    verification=analyze(d)
    tool,action,outcome,duration,paths=classify(d,ctx,verification)
    c.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(eid,profile,session,turn,ts,kind,model,effort,cwd,tool,action,outcome,duration,dumps(d)))
    op=p.get('call_id') or (p.get('item') or {}).get('id')
    if op:c.execute('INSERT OR IGNORE INTO identities VALUES(?,?)',(eid,op))
    if verification['source'] is not None or (kind=='response_item' and p.get('name') in ('exec','exec_command','shell','shell_command','functions.exec_command')):
        save_classification(c,eid,verification,profile,session,turn)
    c.execute('INSERT INTO search VALUES(?,?)',(eid,dumps(p)))
    for affected,operation in paths:c.execute('INSERT OR IGNORE INTO paths VALUES(?,?,?)',(eid,affected,operation))
    if kind=='token_usage_record':
        u=p.get('usage') or {};rid=p.get('response_id')
        key=profile+'|'+(rid or eid)
        c.execute('INSERT OR IGNORE INTO requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,eid,profile,session,turn,ts,model,effort,cwd,u.get('input_tokens'),u.get('cached_input_tokens'),u.get('output_tokens'),u.get('reasoning_output_tokens'),'response_id' if rid else 'event_identity'))
    if p.get('type')=='token_count':
        # Older schemas: preserve snapshots, reconcile after importing the entire segment.
        if p.get('rate_limits'):
            limits=p['rate_limits'];c.execute('INSERT OR IGNORE INTO quotas VALUES(?,?,?,?,?,?)',(eid,profile,ctx.get('account'),ts,limits.get('limit_id'),dumps(limits)))
    if p.get('call_id') and action in ('test.run','build.run','tool.call','file.read','file.search'):
        ctx.setdefault('calls',{})[p['call_id']]={'event':eid,'action':action}
    if kind=='response_item' and p.get('type') in ('function_call_output','custom_tool_call_output'):
        call=ctx.get('calls',{}).get(p.get('call_id'))
        if call:
            code=exit_code(p.get('output'))
            if code is not None:
                current=c.execute('SELECT action FROM events WHERE id=?',(call['event'],)).fetchone()
                if current and current[0] in ('test.run','build.run','tool.call','file.read','file.search'):
                    c.execute('UPDATE events SET outcome=? WHERE id=?',('passed' if code==0 else 'failed',call['event']))
        apply_verification_receipt(c,d,profile,session,eid)
    # Recover actually executed audit-writer calls, including digests already rotated away.
    if kind=='response_item' and p.get('type')=='function_call':
        try:
            args=json.loads(p.get('arguments','{}'));command=args.get('cmd') or args.get('command') or ''
            if 'audit_log.py record' in command:
                words=shlex.split(command); vals={words[i]:words[i+1] for i in range(len(words)-1) if words[i].startswith('--')}
                if all(k in vals for k in ('--session','--turn','--summary','--cwd')):
                    # Invocation only: not promoted to an accepted factual digest without a successful receipt.
                    ctx.setdefault('audit_calls',{})[p.get('call_id')]={'workspace':vals['--cwd'],'session':vals['--session'],'turn':vals['--turn'],'ts':ts,'summary':vals['--summary'],'source':eid}
        except (ValueError,TypeError):pass
    if kind=='response_item' and p.get('type')=='function_call_output':
        entry=ctx.get('audit_calls',{}).pop(p.get('call_id'),None)
        if entry and re.search(r'Recorded .+; [123] of 3 entries',str(p.get('output',''))):save_digest(c,entry)

def save_digest(c,r):
    r=dict(r)
    r['ts']=dt.datetime.fromisoformat(r['ts'].replace('Z','+00:00')).astimezone(dt.timezone.utc).isoformat(timespec='microseconds')
    raw=dumps(r);h=digest(raw)
    c.execute('INSERT OR IGNORE INTO digest_versions VALUES(?,?,?,?,?,?)',(h,r['workspace'],r['session'],r['turn'],r['ts'],raw))
    c.execute('''INSERT INTO digests(workspace,session,turn,ts,summary,tags,vocabulary,source) VALUES(?,?,?,?,?,?,?,?)
      ON CONFLICT(workspace,session,turn) DO UPDATE SET ts=excluded.ts,summary=excluded.summary,tags=excluded.tags,vocabulary=excluded.vocabulary,source=excluded.source WHERE excluded.ts>=digests.ts''',(r['workspace'],r['session'],r['turn'],r['ts'],r['summary'],dumps(r.get('tags')) ,r.get('vocabulary'),r['source']))

def audit(c,path):
    workspace=session=None
    for n,line in enumerate(path.read_text().splitlines(),1):
        if line.startswith('## '): workspace=line[3:].strip()
        elif line.startswith('### '):session=line[4:].split(' | ')[0]
        elif line.startswith('- ') and workspace and session:
            parts=line[2:].split(' | ',2)
            if len(parts)==3:save_digest(c,dict(workspace=workspace,session=session,turn=parts[1],ts=parts[0],summary=parts[2],source=f'{path}:{n}'))

def ingest_file(c,path,profile):
    stat=path.stat(); old=c.execute('SELECT * FROM sources WHERE path=?',(str(path),)).fetchone()
    if old and old['size']==stat.st_size and old['mtime']==stat.st_mtime_ns and old['status']=='ok':return
    ctx=json.loads(old['context']) if old else {};offset=old['offset'] if old else 0
    if old and stat.st_size<old['size']:offset=0;ctx={}
    compressed=str(path).endswith('.zst');process=None
    try:
        if compressed:
            process=subprocess.Popen(['zstd','-q','-d','-c','--',str(path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE);stream=process.stdout
            # Immutable compressed segments are rescanned on changes; event keys deduplicate.
            offset=0;ctx={}
        else:stream=open(path,'rb');stream.seek(offset)
        line_no=ctx.get('_line',0) if offset else 0;status='warning' if old and old['status']=='warning' else 'ok';error=old['error'] if status=='warning' else None
        while True:
            pos=offset;raw=stream.readline()
            if not raw:break
            if not raw.endswith(b'\n'):
                status='partial';error='Trailing incomplete record; deferred until newline';break
            offset+=len(raw);line_no+=1
            try:
                d=json.loads(raw);event(c,d,ctx,profile,path,pos,line_no)
            except (ValueError,TypeError,KeyError,AttributeError) as e:
                status='warning';error=f'Malformed record at decompressed byte {pos}: {e}'
                c.execute('INSERT OR IGNORE INTO projections VALUES(?,?,?,?)',(digest(str(path)+str(pos)),str(path),'malformed',dumps({'offset':pos,'raw':raw.decode(errors='replace'),'error':str(e)})))
        stream.close()
        if process:
            if process.wait()!=0:status='error';error=process.stderr.read().decode(errors='replace')[:1000]
            process.stderr.close()
        ctx['_line']=line_no
        c.execute('INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?)',(str(path),'rollout.zst' if compressed else 'rollout',stat.st_size,stat.st_mtime_ns,offset,dumps(ctx),status,error,now()))
    except (OSError,sqlite3.Error) as e:
        if process:process.kill();process.wait()
        c.execute('INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?)',(str(path),'rollout',stat.st_size,stat.st_mtime_ns,offset,dumps(ctx),'error',str(e),now()))

def database(c,path):
    stat=path.stat();old=c.execute('SELECT * FROM sources WHERE path=?',(str(path),)).fetchone();wal=Path(str(path)+'-wal');stamp=max(stat.st_mtime_ns,wal.stat().st_mtime_ns if wal.exists() else 0)
    if old and old['mtime']==stamp and old['status']=='ok':return
    try:
        src=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True,timeout=1);src.row_factory=sqlite3.Row
        highwater=old['offset'] if old else 0
        dbctx=json.loads(old['context']) if old else {}
        changed_threads=None
        if path.name.startswith('thread_history'):
            states={r['thread_id']:r['next_rollout_ordinal'] for r in src.execute('SELECT * FROM thread_history_projection_state')}
            changed_threads=[k for k,v in states.items() if dbctx.get('thread_offsets',{}).get(k)!=v]
            dbctx['thread_offsets']=states
        for table, in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            quoted='"'+table.replace('"','""')+'"'
            suffix=''
            if table=='logs':
                maximum=src.execute('SELECT max(id) FROM logs').fetchone()[0] or 0
                if maximum<highwater:highwater=0
                suffix=' WHERE id>'+str(int(highwater))
                highwater=maximum
            if changed_threads is not None and table in ('thread_turns','thread_items','thread_realtime_items'):
                if not changed_threads:continue
                suffix=' WHERE thread_id IN ('+','.join('?' for _ in changed_threads)+')'
                result=src.execute('SELECT * FROM '+quoted+suffix,changed_threads)
            else:result=src.execute('SELECT * FROM '+quoted+suffix)
            for row in result:
                data=dict(row);raw=dumps(data)
                c.execute('INSERT OR IGNORE INTO projections VALUES(?,?,?,?)',(digest(str(path)+table+raw),str(path),table,raw))
                if table=='threads':
                    original=Path(data.get('rollout_path','/nonexistent'))
                    if not original.exists() and not Path(str(original)+'.zst').exists():
                        c.execute('INSERT OR IGNORE INTO sources VALUES(?,?,?,?,?,?,?,?,?)',(str(original),'expected_rollout',0,0,0,'{}','missing','Referenced by thread metadata; original not found',now()))
                    c.execute('''INSERT INTO sessions VALUES(?,?,?,?,?,?,?) ON CONFLICT(profile,id) DO UPDATE SET title=excluded.title,role=excluded.role,parent=coalesce(excluded.parent,sessions.parent)''',(data['id'],str(path.parent),data.get('cwd'),data.get('attached_thread_parent_id'),data.get('agent_role') or data.get('thread_source') or data.get('source'),data.get('title'),raw))
                if table=='thread_spawn_edges':c.execute('UPDATE sessions SET parent=? WHERE profile=? AND id=?',(data['parent_thread_id'],str(path.parent),data['child_thread_id']))
        src.close();status='ok';error=None
    except (sqlite3.Error,OSError) as e:status='error';error=str(e)
    c.execute('INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?)',(str(path),'sqlite',stat.st_size,stamp,highwater if 'highwater' in locals() else 0,dumps(dbctx) if 'dbctx' in locals() else '{}',status,error,now()))

def reconcile(c,changed=None):
    # Only legacy sessions without any authoritative request records use snapshot deltas.
    for row in c.execute("SELECT DISTINCT profile,session FROM events WHERE action='token_count'").fetchall():
        profile,session=row
        if changed is not None and (profile,session) not in changed:continue
        if c.execute("SELECT 1 FROM requests WHERE profile=? AND session=? AND basis!='legacy_cumulative_delta'",(profile,session)).fetchone():
            c.execute("DELETE FROM requests WHERE profile=? AND session=? AND basis='legacy_cumulative_delta'",(profile,session));continue
        previous=None
        for e in c.execute("SELECT * FROM events WHERE profile=? AND session=? AND action='token_count' ORDER BY ts,id",(profile,session)).fetchall():
            info=json.loads(e['raw'])['payload'].get('info') or {};total=info.get('total_token_usage')
            if not total:continue
            if previous==total:continue
            fields=['input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens']
            # The first total may include unobserved prior history; only last usage is attributable.
            usage=info.get('last_token_usage') if previous is None else {k:total.get(k,0)-previous.get(k,0) for k in fields}
            if usage and all(usage.get(k,0)>=0 for k in fields):
                c.execute('INSERT OR IGNORE INTO requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',('legacy|'+e['id'],e['id'],profile,session,e['turn'],e['ts'],e['model'],e['effort'],e['cwd'],*[usage.get(k) for k in fields],'legacy_cumulative_delta'))
            previous=total

def collect():
    start=time.monotonic();c=connect();changed=set()
    for profile in profiles():
        files=set(profile.glob('sessions/**/*.jsonl'))|set(profile.glob('sessions/**/*.jsonl.zst'))|set(profile.glob('archived_sessions/**/*.jsonl'))|set(profile.glob('archived_sessions/**/*.jsonl.zst'))
        for path in sorted(files):
            old=c.execute('SELECT mtime,status FROM sources WHERE path=?',(str(path),)).fetchone()
            if not old or old[0]!=path.stat().st_mtime_ns or old[1]!='ok':
                ingest_file(c,path,str(profile))
                state=c.execute('SELECT context FROM sources WHERE path=?',(str(path),)).fetchone()
                if state:changed.add((str(profile),json.loads(state[0]).get('session')))
                c.commit()
        for path in profile.glob('*.sqlite'):database(c,path);c.commit()
    for r in c.execute('SELECT DISTINCT cwd FROM sessions WHERE cwd IS NOT NULL').fetchall():discover_project(c,r[0])
    path=Path.home()/'AUDIT_LOG.md'
    if path.exists():audit(c,path)
    for path in (STATE/'digest-outbox').glob('*.json'):
        try:save_digest(c,json.loads(path.read_text()))
        except (ValueError,KeyError):continue
    for src in c.execute("SELECT path FROM sources WHERE kind IN ('rollout','rollout.zst')").fetchall():
        if not Path(src[0]).exists():c.execute("UPDATE sources SET status='original_removed',error='Original removed; archived event equivalents and references retained' WHERE path=?",(src[0],))
    reconcile(c,changed)
    c.execute("INSERT OR REPLACE INTO meta VALUES('last_collection',?)",(now(),))
    c.execute("INSERT OR REPLACE INTO meta VALUES('collection_seconds',?)",(str(round(time.monotonic()-start,3)),))
    c.commit();c.close()


def maybe_open(c,started):
    if not (STATE/'auto-window.enabled').exists():return
    rows=c.execute("SELECT id,session,raw,ts FROM events WHERE action='task_started' AND ts>=? ORDER BY ts",(started,)).fetchall()
    launch_needed=False
    for r in rows:
        d=json.loads(r['raw']);p=d['payload'];a=p.get('turn_attribution') or {}
        if a.get('turn_trigger')!='user' or a.get('parent_turn_id') or a.get('initiating_agent_path'):continue
        s=c.execute('SELECT role,parent FROM sessions WHERE id=?',(r['session'],)).fetchone()
        if not s or s['parent'] or any(t in (s['role'] or '').lower() for t in ('guardian','subagent','review','exec')):continue
        segment=c.execute("SELECT max(ts) FROM events WHERE session=? AND kind='session_meta' AND ts<=?",(r['session'],r['ts'])).fetchone()[0]
        key='window/'+r['session']+'/'+str(segment)
        if c.execute('SELECT 1 FROM meta WHERE key=?',(key,)).fetchone():continue
        # Consume root starts even when the monitor is already open, so closing it
        # does not immediately reopen it for an old session.
        c.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(key,now()));c.commit()
        launch_needed=True
    if launch_needed:
        from .lifecycle import window_is_open
        if window_is_open():return
        # Give the GUI its own user-service cgroup; collector restarts cannot kill it.
        subprocess.Popen(['systemd-run','--user','--collect','--unit=codex-hub-desktop',
                          '--property=Type=exec',str(Path.home()/'.local/bin/codex-hub'),'gui'],
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)


def run():
    import fcntl
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    lock=open(STATE/'collector.lock','w')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    started=now()
    while True:
        try:
            collect()
            c=connect();maybe_open(c,started);c.close()
        except Exception as e:
            (STATE/'collector-error.log').write_text(now()+' '+repr(e))
        time.sleep(3)
