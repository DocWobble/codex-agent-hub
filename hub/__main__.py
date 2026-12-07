import argparse
import json
import sys
from pathlib import Path
from .store import STATE,dumps
from .query import query,record,health,FILTERS,METRICS

def main():
    p=argparse.ArgumentParser(prog='codex-hub',description='Private Codex history · browse → filter → compare → inspect. No model calls.')
    sub=p.add_subparsers(dest='area',required=True)
    for area in ('overview','models','sessions','projects','events','digests','quotas','sources','search','auxiliary','requests','verification','activity'):
        parent=sub.add_parser(area,help={'models':'Compare effective model × reasoning effort','search':'Search preserved source text','sources':'Source coverage and parser health'}.get(area,'Browse '+area))
        commands=parent.add_subparsers(dest='command',required=True);cmd=commands.add_parser('query' if area=='search' else 'list',help='Filter and save full selection; show a bounded page')
        for name in FILTERS:cmd.add_argument('--'+name,help='Comma-separated additive semantic tags' if name=='tag' else None)
        cmd.add_argument('--limit',type=int,default=12);cmd.add_argument('--offset',type=int,default=0);cmd.add_argument('--json',action='store_true')
    inspect=sub.add_parser('record',help='Inspect an exact archived event');inspect.add_argument('id');inspect.add_argument('--raw',action='store_true');inspect.add_argument('--offset',type=int,default=0);inspect.add_argument('--chars',type=int,default=4000)
    results=sub.add_parser('results',help='Page or refine a saved selection');results.add_argument('id');results.add_argument('--offset',type=int,default=0);results.add_argument('--limit',type=int,default=12);results.add_argument('--refine',help='JSON object of filters to add');results.add_argument('--json',action='store_true')
    archive=sub.add_parser('archive',help='Consistent private archive backup');ar=archive.add_subparsers(dest='command',required=True);backup=ar.add_parser('backup');backup.add_argument('--to',required=True)
    sub.add_parser('health',help='Collection freshness, coverage and warnings')
    sub.add_parser('checklist',help='Optional facts for the existing whole-turn audit record')
    sub.add_parser('metrics',help='Shared metric definitions and units')
    report=sub.add_parser('performance-report',help='Render the local performance acceptance study from saved Hub selections')
    report.add_argument('folder')
    sub.add_parser('reclassify',help='Rebuild versioned command classifications from archived originals; pause collection first')
    sub.add_parser('collect',help='Import/reconcile now without starting a service')
    sub.add_parser('daemon',help='Independent background collector')
    gui=sub.add_parser('gui',help='Open/reuse the native desktop window');gui.add_argument('--smoke',help=argparse.SUPPRESS)
    a=p.parse_args()
    try:
        if a.area=='performance-report':
            from .performance_report import main as performance_report
            return performance_report(a.folder)
        if a.area=='daemon':
            from .collect import run
            return run()
        if a.area=='collect':
            from .collect import collect
            collect();r=health();r.pop('inventory')
        elif a.area=='gui':
            from .desktop import launch
            return launch(a.smoke)
        elif a.area=='archive':
            import sqlite3
            from .store import connect
            dest=Path(a.to).expanduser()
            if dest.exists():raise ValueError('Backup destination exists; choose a new path')
            dest.parent.mkdir(parents=True,exist_ok=True);src=connect();dst=sqlite3.connect(dest);src.backup(dst);dst.close();src.close();dest.chmod(0o600);r={'backup':str(dest),'consistent':True}
        elif a.area=='reclassify':
            from .reclassify import reclassify
            r=reclassify(lambda x:print(dumps(x),file=sys.stderr))
        elif a.area=='health':r=health();r.pop('inventory')
        elif a.area=='metrics':r=METRICS
        elif a.area=='checklist':
            from .integration import FACTS
            r={'vocabulary':1,'usage':'Review the factual checklist with the existing required whole-turn audit digest; append --fact ID for every applicable predicate, or none when none applies. No additional reporting turn. Untagged history means unknown, not false.','facts':FACTS}
        elif a.area=='record':
            r=record(a.id);raw=dumps(r.pop('raw'));r.update(raw_characters=len(raw),raw_page=raw[a.offset:a.offset+min(a.chars,16000)],next_offset=a.offset+min(a.chars,16000) if len(raw)>a.offset+min(a.chars,16000) else None)
            if a.raw:r['raw_export']=str(STATE/'records'/(a.id+'.json'));Path(r['raw_export']).parent.mkdir(exist_ok=True,mode=0o700);Path(r['raw_export']).write_text(raw)
        elif a.area=='results':
            if not a.id.isalnum():raise ValueError('Invalid query ID')
            r=json.loads((STATE/'queries'/(a.id+'.json')).read_text())
            current=health()['meta'].get('classifier_version','1')
            if str(r.get('classifier_version','1'))!=current:r['warning']='Saved classification version differs from current history; use results ID --refine \'{}\' to recompute.'
            if a.refine:r=query(r['filters']|json.loads(a.refine),r['area'],min(a.limit,100),a.offset)
            else:
                r['rows']=r['rows'][max(a.offset,0):max(a.offset,0)+max(1,min(a.limit,100))]
                r['hourly_total']=len(r.get('hourly',[]));r['hourly']=r.get('hourly',[])[-168:]
        else:
            if not 1<=a.limit<=100:p.error('--limit must be 1–100; full results are saved privately')
            r=query({k:getattr(a,k) for k in FILTERS if getattr(a,k,None)},a.area,a.limit,max(a.offset,0))
        if getattr(a,'json',False) or a.area in ('record','metrics','health','collect','checklist','archive','reclassify'):print(json.dumps(r,indent=2,ensure_ascii=False))
        else:
            print('CODEX HUB  /  '+r.get('area',a.area).upper());
            if r.get('warning'):print('Warning:',r['warning'])
            print('Scope:',dumps(r.get('filters',{})))
            print('Totals:',dumps(r.get('totals',{})));print('Matches:',r.get('count'));print('Query:',r.get('query_id',a.id if a.area=='results' else ''),'  Full export:',r.get('saved','existing saved result'))
            for row in r['rows']:print(dumps(row)[:1600])
            print('Navigate: results ID --offset N | record EVENT_ID | --help')
    except (ValueError,OSError) as e:p.exit(1,str(e)+'\n')

if __name__=='__main__':main()
