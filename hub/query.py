"""One set of query definitions for the desktop and CLI. No inferred quota billing."""
import datetime as dt
import json
import re
import uuid
from .store import connect,STATE,dumps

METRICS={
 'input':{'unit':'tokens','definition':'Sum of request input tokens; includes cached input'},
 'cached':{'unit':'tokens','definition':'Cached input is a subset of input'},
 'output':{'unit':'tokens','definition':'Reported output; reasoning is not added again'},
 'failed_tests_per_million_input':{'unit':'observed runs / million input tokens','definition':'Nonzero exits of directly scoped test commands / request input * 1,000,000; null if no input or no known direct test exits'},
}
FILTERS=('project','path','session','turn','model','effort','action','tool','q','since','until','profile','tag','lineage','role')

def time_bound(value, now):
    relative = re.fullmatch(r'(\d+)([mhdw])', value)
    if relative:
        amount, unit = relative.groups()
        seconds = int(amount) * {'m': 60, 'h': 3600, 'd': 86400, 'w': 604800}[unit]
        return (now - dt.timedelta(seconds=seconds)).isoformat()
    try:
        dt.datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f'Invalid time filter {value!r}; use an ISO date/time or a duration like 30d.') from None
    return value

def where(filters,alias='e'):
    terms=[];args=[]
    def add(sql,*values):terms.append(sql);args.extend(values)
    for field in ('session','turn','model','effort','profile'):
        if filters.get(field):add(f'{alias}.{field}=?',filters[field])
    if filters.get('project'):add(f'({alias}.cwd=? OR {alias}.cwd LIKE ? OR EXISTS(SELECT 1 FROM project_roots a JOIN project_roots b ON a.repository=b.repository WHERE a.root=? AND b.root={alias}.cwd))',filters['project'].rstrip('/'),filters['project'].rstrip('/')+'/%',filters['project'].rstrip('/'))
    if filters.get('path'):add(f'EXISTS(SELECT 1 FROM paths p WHERE p.event={alias}.id AND (p.path=? OR p.path LIKE ?))',filters['path'].rstrip('/'),filters['path'].rstrip('/')+'/%')
    for field in ('action','tool'):
        if filters.get(field):add(f'{alias}.{field}=?',filters[field])
    if filters.get('q'):
        # Literal phrase, not user-controlled SQL or FTS syntax.
        phrase='"'+filters['q'].replace('"','""')+'"'
        add(f'({alias}.id IN(SELECT event FROM search WHERE search MATCH ?) OR EXISTS(SELECT 1 FROM digests d WHERE d.session={alias}.session AND d.turn={alias}.turn AND d.summary LIKE ?))',phrase,'%'+filters['q']+'%')
    if filters.get('tag'):
        tags=filters['tag'].split(',')
        for tag in tags:add(f"EXISTS(SELECT 1 FROM digests d,json_each(d.tags) t WHERE d.session={alias}.session AND d.turn={alias}.turn AND t.value=?)",tag)
    for key,op in [('since','>='),('until','<')]:
        if filters.get(key):
            add(f'julianday({alias}.ts){op}julianday(?)',filters[key])
    if filters.get('role'):
        add(f'EXISTS(SELECT 1 FROM sessions s WHERE s.profile={alias}.profile AND s.id={alias}.session AND s.role LIKE ?)','%'+filters['role']+'%')
    if filters.get('lineage'):
        add(f'''{alias}.session IN(WITH RECURSIVE tree(id) AS (SELECT ? UNION SELECT s.id FROM sessions s JOIN tree ON s.parent=tree.id) SELECT id FROM tree)''',filters['lineage'])
    return (' AND '.join(terms) or '1'),args

def health(c=None):
    c=c or connect()
    sources=[dict(r) for r in c.execute('SELECT path,kind,size,offset,status,error,last_seen FROM sources ORDER BY path')]
    meta=dict(c.execute("SELECT key,value FROM meta WHERE key NOT LIKE 'window/%'"))
    return {'meta':meta,'sources':len(sources),'source_bytes':sum(r['size'] or 0 for r in sources),'issues':[s for s in sources if s['status']!='ok'],
      'events':c.execute('SELECT count(*) FROM events').fetchone()[0],'requests':c.execute('SELECT count(*) FROM requests').fetchone()[0],
      'digests':c.execute('SELECT count(*) FROM digests').fetchone()[0],'unknown_model_requests':c.execute('SELECT count(*) FROM requests WHERE model IS NULL OR effort IS NULL').fetchone()[0],
      'legacy_estimated_requests':c.execute("SELECT count(*) FROM requests WHERE basis='legacy_cumulative_delta'").fetchone()[0],
      'verification_counting_policy':'Typed execution projections take precedence within each turn; invocation projections are separately searchable and never added as independent runs. Partial typed coverage can leave missing outcomes.',
      'command_classification_coverage':[dict(r) for r in c.execute('SELECT parse_status,count(*) n FROM command_classifications WHERE version=2 GROUP BY parse_status')],
      'malformed_records':c.execute("SELECT count(*) FROM projections WHERE table_name='malformed'").fetchone()[0],
      'coverage_notes':['Only available local history can be recovered. Missing pre-install rotated digests are not reconstructed unless successful writer receipts survive.',
       'Affected paths are explicit file records or labeled command operands; dynamic shell/Python paths may be absent.',
       'Legacy snapshot deltas can span multiple requests or changed settings; their request count is an observation count.',
       'No exact active/model generation duration or Plus debit per request is inferred.'], 'inventory':sources}

def query(filters=None,area='overview',limit=20,offset=0,save=True,cancel=None):
    c=connect()
    if cancel is not None:c.set_progress_handler(lambda:1 if cancel.is_set() else 0,1000)
    try:return _query(c,filters,area,limit,offset,save)
    finally:c.close()

def _query(c,filters,area,limit,offset,save):
    filters=dict(filters or {})
    now=dt.datetime.now(dt.timezone.utc)
    for key in ('since','until'):
        if filters.get(key):
            filters[key]=time_bound(filters[key],now)
    w,args=where(filters)
    # A selected action/path describes a cohort of turns; aggregate the requests of those turns once.
    c.execute("CREATE TEMP TABLE selection AS SELECT e.id,e.profile,e.session,e.turn,e.ts,e.kind,e.model,e.effort,e.cwd,e.tool,e.action,e.outcome,e.duration,coalesce(a.operation,e.id) operation_id FROM events e LEFT JOIN identities a ON a.event=e.id WHERE "+w,args)
    c.execute('CREATE INDEX selection_id ON selection(id)')
    c.execute('CREATE INDEX selection_scope ON selection(profile,session,turn)')
    request_where='EXISTS(SELECT 1 FROM selection e WHERE e.id=r.event)'
    if any(filters.get(k) for k in ('path','action','tool','q','tag')):
        request_where='EXISTS(SELECT 1 FROM selection e WHERE e.profile=r.profile AND e.session=r.session AND e.turn=r.turn)'
    request_filters={k:v for k,v in filters.items() if k not in ('path','action','tool','q','tag')}
    rw,ra=where(request_filters,'z')
    # Request source events supply the effective settings and starting-directory scope.
    c.execute('CREATE TEMP TABLE usage AS SELECT r.* FROM requests r JOIN events z ON z.id=r.event WHERE '+request_where+' AND '+rw,ra)
    c.execute('CREATE INDEX usage_scope ON usage(profile,session)')
    c.execute('''CREATE TEMP TABLE verification_runs AS SELECT * FROM (
      SELECT e.*,row_number() OVER(PARTITION BY profile,session,operation_id,action
        ORDER BY CASE WHEN outcome IS NULL THEN 1 ELSE 0 END,ts DESC,id DESC) canonical
      FROM selection e WHERE action IN ('test.run','build.run')) WHERE canonical=1''')
    totals=dict(c.execute('''SELECT count(*) requests,count(DISTINCT profile||'/'||session) sessions,count(DISTINCT profile||'/'||session||'/'||turn) turns,
      sum(input) input,sum(cached) cached,sum(input-cached) noncached,sum(output) output,sum(reasoning) reasoning,
      sum(CASE WHEN input IS NULL THEN 1 ELSE 0 END) missing_input,sum(CASE WHEN basis='response_id' THEN 1 ELSE 0 END) authoritative_requests,sum(CASE WHEN basis='legacy_cumulative_delta' THEN 1 ELSE 0 END) legacy_observations FROM usage''').fetchone())
    totals['guardian_input']=c.execute("SELECT sum(input) FROM usage u WHERE EXISTS(SELECT 1 FROM sessions s WHERE s.profile=u.profile AND s.id=u.session AND s.role LIKE '%guardian%')").fetchone()[0]
    totals['observed_tool_seconds']=c.execute('SELECT sum(duration) FROM (SELECT operation_id,max(duration) duration FROM selection GROUP BY profile,session,operation_id)').fetchone()[0]
    totals['observed_sessions']=c.execute('SELECT count(DISTINCT profile||session) FROM selection').fetchone()[0]
    totals['events']=c.execute('SELECT count(*) FROM selection').fetchone()[0]
    totals['completed_turns']=c.execute("SELECT count(DISTINCT profile||'/'||session||'/'||turn) FROM selection WHERE action IN ('task_complete','turn_complete','task_completed','turn_completed')").fetchone()[0]
    totals['failed_tests']=c.execute("SELECT count(*) FROM verification_runs WHERE action='test.run' AND outcome='failed'").fetchone()[0]
    totals['passed_tests']=c.execute("SELECT count(*) FROM verification_runs WHERE action='test.run' AND outcome='passed'").fetchone()[0]
    totals['unknown_test_outcomes']=c.execute("SELECT count(*) FROM verification_runs WHERE action='test.run' AND outcome IS NULL").fetchone()[0]
    totals['excluded_verification_invocations']=c.execute("SELECT count(DISTINCT profile||session||operation_id) FROM selection WHERE action IN ('test.invocation','build.invocation','verification.invocation')").fetchone()[0]
    totals['unscoped_verification_commands']=c.execute("SELECT count(DISTINCT profile||session||operation_id) FROM selection WHERE action IN ('test.command','build.command','verification.command')").fetchone()[0]
    totals['known_test_outcomes']=totals['failed_tests']+totals['passed_tests']
    totals['failed_tests_per_million_input']=totals['failed_tests']*1e6/totals['input'] if totals['input'] and totals['known_test_outcomes'] else None
    groups=[dict(r) for r in c.execute('''SELECT model,effort,count(*) requests,sum(input) input,sum(cached) cached,sum(output) output,sum(reasoning) reasoning,count(DISTINCT profile||'/'||session) sessions,sum(CASE WHEN basis='response_id' THEN 1 ELSE 0 END) authoritative_requests,sum(CASE WHEN basis='legacy_cumulative_delta' THEN 1 ELSE 0 END) legacy_observations FROM usage GROUP BY model,effort ORDER BY input DESC''')]
    outcomes={(r['model'],r['effort'],r['outcome']):r['n'] for r in c.execute("SELECT model,effort,outcome,count(*) n FROM verification_runs WHERE action='test.run' GROUP BY model,effort,outcome")}
    for group in groups:
        for outcome in ('failed','passed'):group[outcome+'_tests']=outcomes.get((group['model'],group['effort'],outcome),0)
        group['failed_tests_per_million_input']=group['failed_tests']*1e6/group['input'] if group['input'] and (group['failed_tests']+group['passed_tests']) else None
    series=[dict(r) for r in c.execute("SELECT substr(ts,1,13)||':00:00Z' hour,count(*) requests,sum(input) input,sum(output) output FROM usage GROUP BY substr(ts,1,13) ORDER BY hour")]
    area_args=[]
    if area=='sessions':
        sql='''SELECT e.session,e.profile,e.cwd,s.parent,s.role,s.title,min(e.ts) first_event,max(e.ts) last_event,count(*) events,
        (SELECT sum(input) FROM usage u WHERE u.profile=e.profile AND u.session=e.session) input
        FROM selection e LEFT JOIN sessions s ON s.profile=e.profile AND s.id=e.session GROUP BY e.profile,e.session ORDER BY last_event DESC'''
    elif area=='projects':sql='SELECT cwd,count(DISTINCT session) sessions,count(*) events,min(ts) first_event,max(ts) last_event FROM selection GROUP BY cwd ORDER BY events DESC'
    elif area=='digests':
        # Audit-only sessions have no events; project/session/time filters still work.
        dw=[];da=[]
        for key,col in [('project','workspace'),('session','session'),('turn','turn')]:
            if filters.get(key):
                if key=='project':dw.append('(d.workspace=? OR EXISTS(SELECT 1 FROM project_roots a JOIN project_roots b ON a.repository=b.repository WHERE a.root=? AND b.root=d.workspace))');da.extend([filters[key],filters[key]])
                else:dw.append(f'd.{col}=?');da.append(filters[key])
        for key,op in [('since','>='),('until','<')]:
            if filters.get(key):
                dw.append(f'julianday(d.ts){op}julianday(?)');da.append(filters[key])
        if filters.get('q'):dw.append('d.summary LIKE ?');da.append('%'+filters['q']+'%')
        if any(filters.get(k) for k in ('path','action','tool','model','effort','lineage','profile')):dw.append('EXISTS(SELECT 1 FROM selection e WHERE e.session=d.session AND e.turn=d.turn)')
        if filters.get('tag'):
            for tag in filters['tag'].split(','):dw.append('EXISTS(SELECT 1 FROM json_each(d.tags) WHERE value=?)');da.append(tag)
        sql='SELECT d.* FROM digests d WHERE '+(' AND '.join(dw) or '1')+' ORDER BY ts DESC'
        count=c.execute('SELECT count(*) FROM ('+sql+')',da).fetchone()[0]
        rows=[dict(r) for r in c.execute(sql if save else sql+' LIMIT ? OFFSET ?',da if save else da+[limit,offset])]
    elif area=='quotas':
        sql='SELECT q.* FROM quotas q JOIN selection e ON e.id=q.event ORDER BY q.ts DESC'
    elif area=='requests':
        sql='SELECT *, input-cached noncached FROM usage ORDER BY ts,id'
    elif area=='verification':
        sql="""SELECT v.*, coalesce(json_extract(e.raw,'$.payload.item.cwd'), v.cwd) workdir,
            json_extract(c.details,'$.invocations[0].argv') argv
            FROM verification_runs v JOIN events e ON e.id=v.id
            LEFT JOIN command_classifications c ON c.event=v.id
                AND c.version=(SELECT max(version) FROM command_classifications WHERE event=v.id)
            ORDER BY v.ts,v.id"""
    elif area=='activity':
        sql="""SELECT s.*, json_extract(e.raw,'$.payload.started_at_ms') started_at_ms,
            json_extract(e.raw,'$.payload.completed_at_ms') completed_at_ms,
            CASE WHEN s.tool='SubAgentActivity'
                THEN json_extract(e.raw,'$.payload.item.kind') END agent_activity,
            CASE WHEN s.tool='SubAgentActivity'
                THEN json_extract(e.raw,'$.payload.item.agent_thread_id') END agent_session,
            CASE WHEN s.tool='SubAgentActivity'
                THEN json_extract(e.raw,'$.payload.item.agent_path') END agent_path,
            CASE WHEN s.action='task_started'
                THEN json_extract(e.raw,'$.payload.turn_attribution.turn_trigger') END turn_trigger
            FROM selection s JOIN events e ON e.id=s.id
            ORDER BY s.ts,s.id"""
    elif area=='auxiliary':
        sql="SELECT id,source,table_name,length(raw) archived_characters FROM projections"
        if filters.get('q'):
            sql+=' WHERE instr(raw,?)>0';area_args=[filters['q']]
        sql+=' ORDER BY source,table_name,id'
    elif area=='models':rows=groups;sql=None
    elif area=='sources':rows=health(c)['inventory'];sql=None
    else:sql='SELECT id,ts,session,turn,cwd,model,effort,kind,tool,action,outcome,duration FROM selection ORDER BY ts DESC'
    if area not in ('digests','models','sources'):
        count=c.execute('SELECT count(*) FROM ('+sql+')',area_args).fetchone()[0]
        rows=[dict(r) for r in c.execute(sql if save else sql+' LIMIT ? OFFSET ?',area_args if save else area_args+[limit,offset])]
    if area in ('models','sources'):count=len(rows)
    # Attach exact references to every event preview; full raw content is opt-in.
    if area in ('overview','events','search'):
        references={}
        for ref in c.execute('SELECT r.event,r.path,r.offset,r.line FROM refs r JOIN selection s ON s.id=r.event'):
            references.setdefault(ref['event'],[]).append({
                'path':ref['path'],'offset':ref['offset'],'line':ref['line']})
        for row in rows:
            row['references']=references.get(row['id'],[])
    if area=='auxiliary':totals={'usage_attribution':'Unassociated source projections; no additive token accounting'};groups=[];series=[]
    coverage=health(c);coverage.pop('inventory')
    result={'definition_version':2,'classifier_version':coverage['meta'].get('classifier_version','1'),'area':area,'filters':filters,'totals':totals,'model_effort':groups,'hourly':series,'count':count,'coverage':coverage,'rows':rows}
    if save:
        qid=uuid.uuid4().hex[:12];folder=STATE/'queries';folder.mkdir(mode=0o700,exist_ok=True);path=folder/(qid+'.json');path.write_text(dumps(result));os_chmod(path)
        result.update(query_id=qid,saved=str(path))
    result['hourly_total']=len(series)
    result['hourly']=series[-168:]
    result['rows']=rows[offset:offset+limit] if save or area in ('models','sources') else rows;result['offset']=offset
    return result

def os_chmod(path):
    import os
    os.chmod(path,0o600)

def record(eid):
    c=connect();row=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
    if not row:
        row=c.execute('SELECT * FROM projections WHERE id=?',(eid,)).fetchone()
        if row:
            r=dict(row);r['raw']=json.loads(r['raw']);r['references']=[{'source':r['source'],'table':r['table_name'],'identity':eid}];c.close();return r
        raise ValueError('Event not found; use events list, auxiliary list or search query')
    r=dict(row);r['raw']=json.loads(r['raw']);r['classification_history']=[dict(x) for x in c.execute('SELECT version,action,outcome FROM classification_history WHERE event=? ORDER BY version',(eid,))];r['command_classifications']=[dict(x) for x in c.execute('SELECT version,source,parse_status,details FROM command_classifications WHERE event=? ORDER BY version',(eid,))];r['references']=[dict(x) for x in c.execute('SELECT * FROM refs WHERE event=?',(eid,))];r['paths']=[dict(x) for x in c.execute('SELECT * FROM paths WHERE event=?',(eid,))];c.close();return r
