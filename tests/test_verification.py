import json
import unittest
from hub.verification import analyze,exit_code,shell_invocations
import test_hub as fixtures
from hub import collect,query

class CommandParserTests(unittest.TestCase):
    def analysis(self,cmd,code=0):return analyze({'type':'event_msg','payload':{'type':'item_completed','item':{'type':'CommandExecution','command':['/bin/bash','-lc',cmd],'exit_code':code}}})
    def test_mentions_are_not_execution(self):
        for cmd in ['cat api/test/dbdumps','ls tests && cat tests/test_api.py',"echo 'pytest -q'",'test -f test.py',"python -c \"print('unittest build test')\"",'git diff tests/test_api.py','rg pytest README.md',"cat > README.md <<'EOF'\npytest -q\nrun tests to build\nEOF",'printf "%s" "npm test"']:
            with self.subTest(cmd=cmd):
                r=self.analysis(cmd);self.assertEqual(r['invocations'],[]);self.assertEqual(r['action'],'command.run');self.assertIsNone(r['outcome'])
    def test_literal_runners_and_wrappers(self):
        for cmd in ['pytest -q','/usr/bin/python3 -m unittest discover -s tests -v','python3 -m pytest tests','node --test tests/foo.cjs','cargo test','npm test','npm run test:unit','pnpm test','ctest','env FOO=1 pytest','timeout 30s pytest','uv run pytest','/home/director/.local/bin/codex-output run -- /usr/bin/python3 -m unittest discover -s tests -v']:
            with self.subTest(cmd=cmd):
                r=self.analysis(cmd);self.assertEqual(r['action'],'test.run');self.assertEqual(r['outcome'],'passed')
    def test_build_is_actual_executable_or_subcommand(self):
        for cmd in ['cargo build','cmake --build out','npm run build','npm run typecheck','python3 -m compileall hub','ruff check hub']:
            with self.subTest(cmd=cmd):self.assertEqual(self.analysis(cmd)['action'],'build.run')
        for cmd in ['cat build.log','echo build','python3 build_report.py','rg lint README.md']:
            with self.subTest(cmd=cmd):self.assertEqual(self.analysis(cmd)['action'],'command.run')
    def test_help_and_discovery_are_not_runs(self):
        for cmd in ['pytest --version','pytest --collect-only','ctest -N','python -m unittest --help','go test -list Foo','cargo --version','bash -n -c pytest','pytest --fixtures']:
            with self.subTest(cmd=cmd):self.assertNotEqual(self.analysis(cmd)['action'],'test.run')
    def test_compounds_do_not_inherit_parent_exit(self):
        for cmd in ['pytest; echo done','pytest | tee log','false && pytest','if false; then pytest; fi','pytest || true','python -m unittest\nnpm run build',"cat > x.py <<'PY'\nprint('pytest')\nPY\npython -m unittest"]:
            with self.subTest(cmd=cmd):
                r=self.analysis(cmd);self.assertTrue(r['invocations']);self.assertIsNone(r['outcome']);self.assertNotEqual(r['action'],'test.run')
    def test_definitions_dynamic_and_orchestrator_code(self):
        self.assertEqual(self.analysis('function check() { pytest; }')['invocations'],[])
        self.assertNotEqual(self.analysis('$RUNNER pytest')['action'],'test.run')
        r=analyze({'type':'response_item','payload':{'type':'custom_tool_call','name':'exec','input':'text(await tools.exec_command({cmd:"pytest"}))'}})
        self.assertIsNone(r['action']);self.assertEqual(r['parse_status'],'not_shell')
    def test_receipt_must_be_terminal_metadata_not_stdout(self):
        self.assertEqual(exit_code('{"output":"exit_code: 99", "metadata":{"exit_code":0}}'),0)
        self.assertEqual(exit_code('Chunk ID: x\nProcess exited with code 1\nFinal output:\nProcess exited with code 0'),1)
        self.assertEqual(exit_code('Chunk ID: a\nWall time: 0.1 seconds\nProcess exited with code 0\nOutput:\nProcess exited with code 99'),0)
        self.assertIsNone(exit_code('stdout: a sentence about exit_code: 1'))
        self.assertIsNone(exit_code('{"output":"Process exited with code 1"}'))
        self.assertIsNone(exit_code('{"exit_code":true}'))

class ClassificationIntegration(fixtures.HubTest):
    def test_prefer_execution_without_guessing_operation_join(self):
        self.ingest(self.setup_records()+[
          self.e('response_item',{'type':'function_call','name':'exec_command','call_id':'outer','arguments':'{"cmd":"pytest"}'},1),
          self.e('response_item',{'type':'function_call_output','call_id':'outer','output':'{"metadata":{"exit_code":0}}'},2),
          self.e('event_msg',{'type':'item_completed','item':{'id':'different-inner','type':'CommandExecution','command':['pytest'],'exit_code':0}},3)])
        r=query.query({},save=False);self.assertEqual(r['totals']['passed_tests'],1)
        self.assertEqual(self.c.execute("select count(*) from events where action='test.invocation'").fetchone()[0],1)
    def test_completion_revision_is_one_run_with_latest_known_exit(self):
        self.ingest(self.setup_records()+[
          self.e('event_msg',{'type':'item_completed','item':{'id':'same-run','type':'CommandExecution','command':['pytest']}},1),
          self.e('event_msg',{'type':'item_completed','item':{'id':'same-run','type':'CommandExecution','command':['pytest'],'exit_code':0}},2)])
        r=query.query({},save=False);self.assertEqual(r['totals']['passed_tests'],1);self.assertEqual(r['totals']['unknown_test_outcomes'],0)

    def test_pipeline_success_does_not_become_test_success(self):
        self.ingest(self.setup_records()+[self.e('event_msg',{'type':'item_completed','item':{'type':'CommandExecution','id':'p','command':['bash','-lc','pytest | tee log'],'exit_code':0}},1)])
        r=query.query({},save=False);self.assertEqual(r['totals']['passed_tests'],0);self.assertEqual(r['totals']['unscoped_verification_commands'],1)
    def test_no_verified_outcome_is_not_a_perfect_failure_rate(self):
        self.ingest(self.setup_records()+[self.e('event_msg',{'type':'item_completed','item':{'id':'p','type':'CommandExecution','command':['bash','-lc','pytest | tee log'],'exit_code':0}},1),self.e('token_usage_record',{'response_id':'r','usage':{'input_tokens':100,'cached_input_tokens':0,'output_tokens':10}},2)])
        r=query.query({},save=False);self.assertIsNone(r['totals']['failed_tests_per_million_input']);self.assertIsNone(r['model_effort'][0]['failed_tests_per_million_input'])
    def test_compound_invocation_and_execution_not_counted_twice(self):
        self.ingest(self.setup_records()+[self.e('response_item',{'type':'function_call','name':'exec_command','call_id':'outer','arguments':'{"cmd":"pytest | tee log"}'},1),self.e('event_msg',{'type':'item_completed','item':{'id':'inner','type':'CommandExecution','command':['bash','-lc','pytest | tee log'],'exit_code':0}},2)])
        self.assertEqual(query.query({},save=False)['totals']['unscoped_verification_commands'],1)

    def test_rebuild_refuses_concurrent_collector_or_rebuild(self):
        import fcntl
        from hub import store
        from hub.reclassify import reclassify
        with open(store.STATE/'collector.lock','a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError,'Pause the collector'):reclassify()

    def test_backfill_retains_raw_and_tokens_and_old_derivation(self):
        from hub.reclassify import reclassify
        self.ingest(self.setup_records()+[self.e('event_msg',{'type':'item_completed','item':{'type':'CommandExecution','id':'p','command':['bash','-lc','cat api/test/dbdumps'],'exit_code':0}},1),self.e('token_usage_record',{'response_id':'r','usage':{'input_tokens':100,'cached_input_tokens':50,'output_tokens':10}},2)])
        row=self.c.execute("select id,raw from events where tool='command'").fetchone();self.c.execute("UPDATE events SET action='test.run',outcome='passed' WHERE id=?",(row['id'],));self.c.execute('DELETE FROM classification_history');self.c.commit()
        r=reclassify();self.assertTrue(r['preservation_verified']);self.assertEqual(query.query({},save=False)['totals']['passed_tests'],0)
        self.assertEqual(self.c.execute('select raw from events where id=?',(row['id'],)).fetchone()[0],row['raw'])
        self.assertEqual(self.c.execute('select action from classification_history where event=? and version=1',(row['id'],)).fetchone()[0],'test.run')
        again=reclassify();self.assertEqual(r['after'],again['after']);self.assertEqual(r['token_fingerprint_after'],again['token_fingerprint_after'])
