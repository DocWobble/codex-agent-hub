#!/usr/bin/python3
"""User installation; no privileged actions, network listener, or Codex startup dependency."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
from hub.store import STATE
from hub.integration import patch_writer,ensure_tagging_reminder
from hub.skill_install import install_skill,remove_skill

ROOT=Path(__file__).resolve().parent
HOME=Path.home()
WRITER=HOME/'.codex/hooks/audit_log.py'

def write(path,text,mode=0o600):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text);path.chmod(mode)

def main():
    p=argparse.ArgumentParser();p.add_argument('--uninstall',action='store_true');p.add_argument('--with-audit-integration',action='store_true',help='Opt in to patching an existing compatible local audit writer');a=p.parse_args()
    unit=HOME/'.config/systemd/user/codex-hub.service';desktop=HOME/'.local/share/applications/group.alnitak.CodexHub.desktop';launcher=HOME/'.local/bin/codex-hub'
    icon=HOME/'.local/share/icons/hicolor/scalable/apps/group.alnitak.CodexHub.svg'
    legacy_desktop=HOME/'.local/share/applications/codex-hub.desktop'
    marker=STATE/'audit-outbox.enabled';manifest=STATE/'installation.json'
    saved=json.loads(manifest.read_text()) if manifest.exists() else {}
    skill_destination=Path(os.environ.get('CODEX_HOME',str(HOME/'.codex')))/'skills/codex-agent-hub'
    if a.uninstall:
        subprocess.run(['systemctl','--user','disable','--now','codex-hub.service'],check=False)
        if marker.exists():marker.unlink()
        if saved.get('writer_installed_sha256'):
            m=saved
            if WRITER.is_file() and (STATE/'audit-writer.original.py').is_file() and hashlib.sha256(WRITER.read_bytes()).hexdigest()==m['writer_installed_sha256']:WRITER.write_bytes((STATE/'audit-writer.original.py').read_bytes())
            else:print('Audit writer changed after installation: retained it; preservation is disabled by marker removal.')
        if saved.get('skill_files'):
            retained=remove_skill(Path(saved.get('skill_destination',str(skill_destination))),saved['skill_files'])
            if retained:print('Retained locally edited skill files:',', '.join(retained))
        for path in (unit,desktop,legacy_desktop,launcher,icon):path.unlink(missing_ok=True)
        subprocess.run(['systemctl','--user','daemon-reload'],check=False)
        print('Uninstalled service/launcher. Private archive retained at',STATE);return
    integrate=a.with_audit_integration or bool(saved.get('writer_installed_sha256'))
    if integrate:
        if not WRITER.is_file():p.error(f'Compatible local audit writer required: {WRITER}; no installation files have been changed.')
        text=WRITER.read_text()
        try:
            patched=patch_writer(WRITER) if '# BEGIN CODEX HUB OUTBOX V1' not in text else ensure_tagging_reminder(text)
            compile(patched,str(WRITER),'exec')
        except (ValueError,SyntaxError) as e:p.error(f'Audit integration preflight failed: {e}')
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700);STATE.chmod(0o700)
    skill_files=install_skill(ROOT/'skills/codex-agent-hub',skill_destination,saved.get('skill_files'))
    wrapper='#!/bin/sh\numask 077\ncd '+shlex.quote(str(ROOT))+' || exit 1\nexec /usr/bin/python3 -m hub "$@"\n'
    write(launcher,wrapper,0o700)
    write(unit,f'''[Unit]
Description=Codex Agent Hub private history collector
After=graphical-session.target

[Service]
Type=simple
WorkingDirectory={ROOT}
ExecStart={launcher} daemon
Restart=on-failure
RestartSec=5
UMask=0077
Nice=10
IOSchedulingClass=idle
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
''')
    write(icon,(ROOT/'assets/group.alnitak.CodexHub.svg').read_text(),0o644)
    legacy_desktop.unlink(missing_ok=True)
    write(desktop,f'''[Desktop Entry]
Type=Application
Name=Codex Agent Hub
Comment=Private Codex activity, models and historical evidence
Exec={launcher} gui
Icon=group.alnitak.CodexHub
Terminal=false
Categories=Development;System;Monitor;
StartupNotify=true
''',0o644)
    subprocess.run(['update-desktop-database',str(desktop.parent)],check=False)
    if integrate:
        if not (STATE/'audit-writer.original.py').exists():write(STATE/'audit-writer.original.py',text)
        if patched!=text:
            # Atomic install, retaining the original permission bits.
            temp=WRITER.with_suffix('.hub-tmp');temp.write_text(patched);temp.chmod(WRITER.stat().st_mode & 0o777);os.replace(temp,WRITER)
        write(marker,'Optional durable audit preservation; remove to disable.\n')
    write(STATE/'auto-window.enabled','Open one window for newly observed interactive root sessions. Remove to disable.\n')
    write(manifest,json.dumps({'root':str(ROOT),'writer_installed_sha256':hashlib.sha256(WRITER.read_bytes()).hexdigest() if integrate else None,'skill_destination':str(skill_destination),'skill_files':skill_files},indent=2))
    subprocess.run(['systemctl','--user','daemon-reload'],check=True);subprocess.run(['systemctl','--user','enable','--now','codex-hub.service'],check=True)
    print('Agent skill:',skill_destination)
    print('Installed. Open: codex-hub gui\nCollector: systemctl --user status codex-hub.service\nArchive:',STATE)

if __name__=='__main__':main()
