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
from hub.integration import patch_writer

ROOT=Path(__file__).resolve().parent
HOME=Path.home()
WRITER=HOME/'.codex/hooks/audit_log.py'

def write(path,text,mode=0o600):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text);path.chmod(mode)

def main():
    p=argparse.ArgumentParser();p.add_argument('--uninstall',action='store_true');a=p.parse_args()
    unit=HOME/'.config/systemd/user/codex-hub.service';desktop=HOME/'.local/share/applications/group.alnitak.CodexHub.desktop';launcher=HOME/'.local/bin/codex-hub'
    icon=HOME/'.local/share/icons/hicolor/scalable/apps/group.alnitak.CodexHub.svg'
    legacy_desktop=HOME/'.local/share/applications/codex-hub.desktop'
    marker=STATE/'audit-outbox.enabled';manifest=STATE/'installation.json'
    if a.uninstall:
        subprocess.run(['systemctl','--user','disable','--now','codex-hub.service'],check=False)
        if marker.exists():marker.unlink()
        if manifest.exists():
            m=json.loads(manifest.read_text())
            if hashlib.sha256(WRITER.read_bytes()).hexdigest()==m['writer_installed_sha256']:WRITER.write_bytes((STATE/'audit-writer.original.py').read_bytes())
            else:print('Audit writer changed after installation: retained it; preservation is disabled by marker removal.')
        for path in (unit,desktop,legacy_desktop,launcher,icon):path.unlink(missing_ok=True)
        subprocess.run(['systemctl','--user','daemon-reload'],check=False)
        print('Uninstalled service/launcher. Private archive retained at',STATE);return
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700);STATE.chmod(0o700)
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
    if not (STATE/'audit-writer.original.py').exists():write(STATE/'audit-writer.original.py',WRITER.read_text())
    text=WRITER.read_text()
    if '# BEGIN CODEX HUB OUTBOX V1' not in text:
        patched=patch_writer(WRITER);compile(patched,str(WRITER),'exec')
        # Atomic install, retaining the original permission bits.
        temp=WRITER.with_suffix('.hub-tmp');temp.write_text(patched);temp.chmod(WRITER.stat().st_mode & 0o777);os.replace(temp,WRITER)
    write(STATE/'auto-window.enabled','Open one window for newly observed interactive root sessions. Remove to disable.\n')
    write(marker,'Optional durable audit preservation; remove to disable.\n')
    write(manifest,json.dumps({'root':str(ROOT),'writer_installed_sha256':hashlib.sha256(WRITER.read_bytes()).hexdigest()},indent=2))
    subprocess.run(['systemctl','--user','daemon-reload'],check=True);subprocess.run(['systemctl','--user','enable','--now','codex-hub.service'],check=True)
    print('Installed. Open: codex-hub gui\nCollector: systemctl --user status codex-hub.service\nArchive:',STATE)

if __name__=='__main__':main()
