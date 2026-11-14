import tempfile
import unittest
from pathlib import Path
import re
from hub.skill_install import install_skill,remove_skill,sha
from hub.integration import FACTS,ensure_tagging_reminder

class SkillInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name);self.source=root/'source';self.dest=root/'skills/codex-agent-hub'
        (self.source/'references').mkdir(parents=True);(self.source/'SKILL.md').write_text('skill one');(self.source/'references/tagging.md').write_text('guide one')
    def tearDown(self):self.temp.cleanup()
    def test_installs_and_upgrades_owned_files(self):
        owned=install_skill(self.source,self.dest);self.assertEqual(sha(self.dest/'SKILL.md'),owned['SKILL.md'])
        (self.source/'SKILL.md').write_text('skill two');new=install_skill(self.source,self.dest,owned);self.assertEqual((self.dest/'SKILL.md').read_text(),'skill two');self.assertNotEqual(owned['SKILL.md'],new['SKILL.md'])
    def test_local_edits_block_upgrade_before_any_files_are_changed(self):
        owned=install_skill(self.source,self.dest);(self.source/'SKILL.md').write_text('upgrade');(self.dest/'references/tagging.md').write_text('user edit')
        with self.assertRaisesRegex(ValueError,'local edits'):install_skill(self.source,self.dest,owned)
        self.assertEqual((self.dest/'SKILL.md').read_text(),'skill one');self.assertEqual((self.dest/'references/tagging.md').read_text(),'user edit')
    def test_uninstall_preserves_modified_and_unowned_files(self):
        owned=install_skill(self.source,self.dest);(self.dest/'SKILL.md').write_text('local');(self.dest/'personal.md').write_text('personal')
        retained=remove_skill(self.dest,owned);self.assertIn(str(self.dest/'SKILL.md'),retained);self.assertTrue((self.dest/'personal.md').exists());self.assertFalse((self.dest/'references/tagging.md').exists())
    def test_uninstall_removes_unchanged_owned_skill(self):
        owned=install_skill(self.source,self.dest);self.assertEqual(remove_skill(self.dest,owned),[]);self.assertFalse(self.dest.exists())
    def test_existing_unmanaged_skill_is_not_overwritten(self):
        self.dest.mkdir(parents=True);(self.dest/'SKILL.md').write_text('user skill')
        with self.assertRaises(ValueError):install_skill(self.source,self.dest)
        self.assertEqual((self.dest/'SKILL.md').read_text(),'user skill')
    def test_guide_vocabulary_matches_installed_command_contract(self):
        text=(Path(__file__).resolve().parents[1]/'skills/codex-agent-hub/references/tagging.md').read_text()
        self.assertEqual(set(re.findall(r'^\| `([a-z_]+)`',text,re.M)),set(FACTS))
    def test_reminder_upgrade_is_idempotent_and_compilable(self):
        source="def reminder():\n    return ('Record your turn. '\n            'If orientation is needed, use history --budget 600, then targeted expansion.\\n')\n"
        upgraded=ensure_tagging_reminder(source);self.assertEqual(ensure_tagging_reminder(upgraded),upgraded)
        ns={};exec(compile(upgraded,'fixture','exec'),ns);result=ns['reminder']();self.assertIn('--fact ID',result);self.assertIn('AUDIT_WORKFLOW.md',result)

if __name__=='__main__':unittest.main()
