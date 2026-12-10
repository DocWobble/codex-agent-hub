import os
import tempfile
import unittest
import json
from pathlib import Path
from hub import store,collect,query

class HubTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);store.STATE=self.root/'db';query.STATE=store.STATE;collect.STATE=store.STATE
        self.c=store.connect();self.file=self.root/'rollout.jsonl';self.profile=str(self.root/'profile')
    def tearDown(self):self.c.close();self.tmp.cleanup()
    def ingest(self,records,append=False):
        with self.file.open('a' if append else 'w') as f:
            for d in records:f.write(json.dumps(d)+'\n')
        collect.ingest_file(self.c,self.file,self.profile);self.c.commit()
    def e(self,kind,p,second=0):return dict(type=kind,timestamp=f'2026-11-12T14:00:{second:02d}Z',payload=p)
    def setup_records(self):
        return [self.e('session_meta',{'id':'s','cwd':'/repo'}),self.e('turn_context',{'turn_id':'t','model':'A','effort':'high','cwd':'/repo'})]
    def test_accounting_model_switch_resume_and_projection(self):
        a=self.e('token_usage_record',{'thread_id':'s','turn_id':'t','response_id':'r1','usage':{'input_tokens':100,'cached_input_tokens':80,'output_tokens':20,'reasoning_output_tokens':10}},1)
        self.ingest(self.setup_records()+[a,self.e('event_msg',{'type':'token_count','info':{'total_token_usage':{'input_tokens':100,'output_tokens':20}}},2),self.e('event_msg',{'type':'thread_settings_applied','thread_settings':{'model':'B','reasoning_effort':'medium'}},3),self.e('token_usage_record',{'response_id':'r2','usage':{'input_tokens':200,'cached_input_tokens':100,'output_tokens':30,'reasoning_output_tokens':5}},4)])
        self.ingest([a],True);collect.reconcile(self.c);self.c.commit()
        r=query.query({},'models',save=False);self.assertEqual(r['totals']['input'],300);self.assertEqual(r['totals']['requests'],2);self.assertEqual(r['totals']['output'],50);self.assertEqual(r['totals']['noncached'],120);self.assertEqual({(x['model'],x['effort']) for x in r['rows']},{('A','high'),('B','medium')})
        collect.ingest_file(self.c,self.file,self.profile);self.c.commit();self.assertEqual(query.query({},save=False)['totals']['input'],300)
    def test_partial_malformed_and_missing(self):
        self.ingest(self.setup_records());self.file.write_bytes(self.file.read_bytes()+b'{"type":')
        collect.ingest_file(self.c,self.file,self.profile);self.c.commit();self.assertEqual(query.health()['issues'][0]['status'],'partial')
        self.file.write_bytes(self.file.read_bytes()+b'"new_type","payload":{}}\nBROKEN\n');collect.ingest_file(self.c,self.file,self.profile);self.c.commit();self.assertEqual(query.health()['issues'][0]['status'],'warning')
        self.file.unlink();self.assertEqual(self.c.execute('select count(*) from events').fetchone()[0],3)
    def test_digest_rotation_and_same_turn_revision(self):
        p=self.root/'AUDIT_LOG.md'
        for n in range(6):
            p.write_text('## /repo\n### s | mnemonic\n'+''.join(f'- 2026-11-12T14:00:{i:02d}+00:00 | t{i} | did {i}\n' for i in range(max(0,n-2),n+1)));collect.audit(self.c,p);self.c.commit()
        self.assertEqual(self.c.execute('select count(*) from digests').fetchone()[0],6)
        collect.save_digest(self.c,dict(workspace='/repo',session='s',turn='t5',ts='2026-11-12T15:00:00Z',summary='corrected',source='x',tags=['docs','api'],vocabulary=1));self.c.commit()
        r=query.query({'tag':'docs,api'},'digests',save=False);self.assertEqual(r['count'],1);self.assertEqual(r['rows'][0]['summary'],'corrected')
    def test_legacy_snapshot_duplicate_and_nulls(self):
        def snap(n,last,sec):return self.e('event_msg',{'type':'token_count','info':{'total_token_usage':{'input_tokens':n,'output_tokens':10},'last_token_usage':{'input_tokens':last,'output_tokens':10}}},sec)
        self.ingest(self.setup_records()+[snap(100,100,1),snap(100,100,2),snap(250,150,3)]);collect.reconcile(self.c);self.c.commit()
        r=query.query({},save=False);self.assertEqual(r['totals']['input'],250);self.assertEqual(r['totals']['requests'],2)
    def test_path_tool_test_sequence_metric_and_export(self):
        patch=self.e('response_item',{'type':'custom_tool_call','name':'apply_patch','input':'*** Begin Patch\n*** Update File: /other/api.py\n*** End Patch','call_id':'p'},1)
        call=self.e('response_item',{'type':'function_call','name':'exec_command','call_id':'c','arguments':json.dumps({'cmd':'pytest tests/test_api.py'})},2)
        output=self.e('response_item',{'type':'function_call_output','call_id':'c','output':'Process exited with code 1'},3)
        usage=self.e('token_usage_record',{'response_id':'r','usage':{'input_tokens':1000,'cached_input_tokens':0,'output_tokens':100}},4)
        self.ingest(self.setup_records()+[patch,call,output,usage]);r=query.query({'path':'/other'},'events');self.assertEqual(r['count'],1);self.assertEqual(r['totals']['input'],1000)
        r=query.query({'action':'test.run'},'events');self.assertEqual(r['totals']['failed_tests'],1);self.assertEqual(r['totals']['failed_tests_per_million_input'],1000);self.assertEqual(len(json.loads(Path(r['saved']).read_text())['rows']),1)
    def test_quota_and_unknown(self):
        self.ingest(self.setup_records()+[self.e('event_msg',{'type':'token_count','rate_limits':{'limit_id':'codex','primary':{'used_percent':20,'window_minutes':300,'resets_at':1},'secondary':{'used_percent':5,'window_minutes':10080,'resets_at':2}}},1)])
        r=query.query({},'quotas',save=False);self.assertEqual(r['count'],1);self.assertEqual(json.loads(r['rows'][0]['raw'])['primary']['used_percent'],20)

class IntegrationTest(HubTest):
    def test_native_lifecycle_root_only_and_reuse(self):
        from unittest.mock import patch
        (store.STATE/'auto-window.enabled').write_text('yes')
        rows=self.setup_records()+[self.e('event_msg',{'type':'task_started','turn_attribution':{'turn_trigger':'user'},'turn_id':'t'},1)]
        self.ingest(rows)
        with patch('hub.collect.subprocess.Popen') as launch, patch('hub.lifecycle.window_is_open',return_value=False):
            collect.maybe_open(self.c,'2026-11-12T00:00:00Z');collect.maybe_open(self.c,'2026-11-12T00:00:00Z');self.assertEqual(launch.call_count,1)
        self.c.execute("update sessions set parent='p',role='guardian'");self.c.execute("delete from meta where key like 'window/%'");self.c.commit()
        with patch('hub.collect.subprocess.Popen') as launch, patch('hub.lifecycle.window_is_open',return_value=False):
            collect.maybe_open(self.c,'2026-11-12T00:00:00Z');launch.assert_not_called()
    def test_writer_outbox_preserves_rotation_ownership_and_same_turn(self):
        import importlib.util
        from types import SimpleNamespace
        from unittest.mock import patch
        writer_path=Path(os.environ.get('CODEX_HUB_TEST_AUDIT_WRITER',str(Path.home()/'.codex/hooks/audit_log.py')))
        if not writer_path.is_file():self.skipTest('Optional real audit-writer fixture not installed')
        spec=importlib.util.spec_from_file_location('audit_writer',writer_path);writer=importlib.util.module_from_spec(spec);spec.loader.exec_module(writer)
        writer.LOG=self.root/'AUDIT_LOG.md';writer.STATE=self.root/'audit-state'
        home=self.root/'fakehome';hubhome=home/'.local/share/codex-hub';hubhome.mkdir(parents=True);(hubhome/'audit-outbox.enabled').write_text('yes')
        args=SimpleNamespace(cwd=str(self.root),session='s',turn='t',mnemonic='test',summary='Observed fixture operation',per=[],fact=['docs_written'])
        with patch('pathlib.Path.home',return_value=home),patch.dict(os.environ,{'CODEX_SESSION_ID':'s','CODEX_THREAD_ID':'s'}):
            for i in range(6):args.turn='turn'+str(i);writer.record(args)
            self.assertEqual(len(writer.load_log()[str(self.root)]['s']['entries']),3)
            out=list((hubhome/'digest-outbox').glob('*.json'));self.assertEqual(len(out),6)
            for f in out:collect.save_digest(self.c,json.loads(f.read_text()))
            self.c.commit();self.assertEqual(query.query({},'digests',save=False)['count'],6)
            args.summary='Observed corrected fixture';writer.record(args)
            self.assertEqual(len(writer.load_log()[str(self.root)]['s']['entries']),3)
            for f in reversed(list((hubhome/'digest-outbox').glob('*.json'))):collect.save_digest(self.c,json.loads(f.read_text()))
            self.c.commit();self.assertEqual(self.c.execute("SELECT summary FROM digests WHERE turn='turn5'").fetchone()[0],'Observed corrected fixture')
            args.session='another'
            with self.assertRaises(ValueError):writer.record(args)
    def test_cross_profile_response_identity_is_not_collapsed(self):
        records=self.setup_records()+[self.e('token_usage_record',{'response_id':'shared','usage':{'input_tokens':10}},1)]
        self.ingest(records);self.profile='different-profile';other=self.root/'second.jsonl';other.write_bytes(self.file.read_bytes());collect.ingest_file(self.c,other,self.profile);self.c.commit()
        self.assertEqual(query.query({},save=False)['totals']['input'],20)
    def test_projection_duplicate_test_counts_once(self):
        self.ingest(self.setup_records()+[self.e('response_item',{'type':'function_call','name':'exec_command','call_id':'c','arguments':'{"cmd":"pytest"}'},1),self.e('response_item',{'type':'function_call_output','call_id':'c','output':'Process exited with code 1'},2),self.e('event_msg',{'type':'item_completed','item':{'type':'CommandExecution','id':'c','command':['pytest'],'exit_code':1}},3)])
        self.assertEqual(query.query({},save=False)['totals']['failed_tests'],1)
    def test_cancelled_query_releases_connection(self):
        import threading,sqlite3
        cancel=threading.Event();cancel.set();self.ingest(self.setup_records()*100)
        with self.assertRaises(sqlite3.OperationalError):query.query({},cancel=cancel,save=False)
        self.assertEqual(query.query({},save=False)['totals']['events'],2)
    def test_existing_window_consumes_new_root_start_without_launch(self):
        from unittest.mock import patch
        (store.STATE/'auto-window.enabled').write_text('yes')
        self.ingest(self.setup_records()+[self.e('event_msg',{'type':'task_started','turn_attribution':{'turn_trigger':'user'},'turn_id':'t'},1)])
        with patch('hub.lifecycle.window_is_open',return_value=True),patch('hub.collect.subprocess.Popen') as launch:
            collect.maybe_open(self.c,'2026-11-12T00:00:00Z');launch.assert_not_called()
        with patch('hub.lifecycle.window_is_open',return_value=False),patch('hub.collect.subprocess.Popen') as launch:
            collect.maybe_open(self.c,'2026-11-12T00:00:00Z');launch.assert_not_called()
    def test_main_window_lock_is_focus_and_bus_independent(self):
        from hub import lifecycle
        from unittest.mock import patch
        with patch.object(lifecycle,'STATE',store.STATE):
            handle=lifecycle.acquire_window_lock();self.assertIsNotNone(handle)
            self.assertTrue(lifecycle.window_is_open());self.assertIsNone(lifecycle.acquire_window_lock())
            handle.close();self.assertFalse(lifecycle.window_is_open())

    def test_filtered_cohort_preserves_model_and_time(self):
        self.ingest(self.setup_records()+[
          self.e('token_usage_record',{'response_id':'a','usage':{'input_tokens':10}},1),
          self.e('response_item',{'type':'custom_tool_call','name':'apply_patch','input':'*** Update File: /other/api.py'},2),
          self.e('event_msg',{'type':'thread_settings_applied','thread_settings':{'model':'B','reasoning_effort':'low'}},3),
          self.e('token_usage_record',{'response_id':'b','usage':{'input_tokens':20}},4)])
        self.assertEqual(query.query({'path':'/other','until':'2026-11-12T14:00:03Z'},save=False)['totals']['input'],10)
        self.assertEqual(query.query({'path':'/other','model':'A'},save=False)['totals']['input'],10)
    def test_related_worktrees_and_archive_backup(self):
        import sqlite3
        self.ingest(self.setup_records())
        self.c.executemany('INSERT INTO project_roots VALUES(?,?,?)',[('/repo','common',None),('/worktree','common',None)])
        self.c.execute("UPDATE events SET cwd='/worktree'");self.c.commit()
        self.assertEqual(query.query({'project':'/repo'},save=False)['totals']['events'],2)
        dest=sqlite3.connect(self.root/'backup.sqlite');self.c.backup(dest);self.assertEqual(dest.execute('pragma integrity_check').fetchone()[0],'ok');self.assertEqual(dest.execute('select count(*) from events').fetchone()[0],2);dest.close()
    def test_sqlite_versions_are_preserved_without_usage(self):
        import sqlite3
        path=self.root/'aux.sqlite';src=sqlite3.connect(path);src.execute('CREATE TABLE auxiliary(id INTEGER PRIMARY KEY,value TEXT)');src.execute("INSERT INTO auxiliary VALUES(1,'original')");src.commit();collect.database(self.c,path);self.c.commit()
        src.execute("UPDATE auxiliary SET value='revised'");src.commit();collect.database(self.c,path);self.c.commit();src.close()
        r=query.query({},'auxiliary',save=False);self.assertEqual(r['count'],2);self.assertIn('usage_attribution',r['totals']);self.assertIn('raw',query.record(r['rows'][0]['id']))

    def test_compressed_copy_deduplicates_and_original_removed(self):
        import subprocess
        self.ingest(self.setup_records()+[self.e('token_usage_record',{'response_id':'r','usage':{'input_tokens':10}},1)])
        compressed=self.root/'rollout.jsonl.zst';subprocess.run(['zstd','-q','-f',str(self.file),'-o',str(compressed)],check=True);collect.ingest_file(self.c,compressed,self.profile);self.c.commit();self.file.unlink()
        self.assertEqual(query.query({},save=False)['totals']['input'],10)
        eid=self.c.execute("select id from events where kind='token_usage_record'").fetchone()[0];self.assertEqual(len(query.record(eid)['references']),2)

if __name__=='__main__':unittest.main()
