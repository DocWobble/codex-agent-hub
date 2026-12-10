"""Exercise fresh installation without altering real user files or services."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import install

class PublicInstallerTests(unittest.TestCase):
    def test_fresh_install_and_uninstall_without_audit_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp); state=home/'.local/share/codex-hub'
            writer=home/'.codex/hooks/audit_log.py'
            with patch.multiple(install, HOME=home, STATE=state, WRITER=writer), patch.dict(install.os.environ, {'CODEX_HOME':str(home/'.codex')}), patch('install.subprocess.run'), patch('install.install_skill',return_value={}), patch('sys.argv',['install.py']):
                install.main()
                manifest=json.loads((state/'installation.json').read_text())
                self.assertIsNone(manifest['writer_installed_sha256'])
                self.assertFalse(writer.exists())
                self.assertFalse((state/'audit-outbox.enabled').exists())
                self.assertTrue((home/'.local/bin/codex-hub').exists())
                with patch('sys.argv',['install.py','--uninstall']):
                    install.main()
                self.assertFalse((home/'.local/bin/codex-hub').exists())
                self.assertTrue(state.is_dir())

    def test_explicit_integration_missing_writer_fails_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp); state=home/'state'; writer=home/'missing.py'
            with patch.multiple(install, HOME=home, STATE=state, WRITER=writer), patch('install.subprocess.run') as launch, patch('sys.argv',['install.py','--with-audit-integration']):
                with self.assertRaises(SystemExit):
                    install.main()
                self.assertFalse(state.exists())
                launch.assert_not_called()
