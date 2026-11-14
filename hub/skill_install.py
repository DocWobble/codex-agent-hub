"""Install only owned skill files; preserve local edits on upgrade and removal."""
import hashlib
import os
from pathlib import Path
import tempfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install_skill(source, destination, previous=None):
    source=Path(source);destination=Path(destination);previous=previous or {}
    if not (source/'SKILL.md').is_file():raise ValueError('Hub skill source is missing SKILL.md')
    files={str(p.relative_to(source)):p for p in source.rglob('*') if p.is_file()}
    # Complete preflight before touching any installed file.
    for relative,p in files.items():
        target=destination/relative
        if p.is_symlink() or target.is_symlink():raise ValueError('Refusing skill symlink: '+relative)
        if target.exists() and sha(target) not in (previous.get(relative),sha(p)):
            raise ValueError('Installed Hub skill has local edits; preserved '+str(target))
    for relative,p in files.items():
        target=destination/relative;target.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(prefix='.skill-',dir=target.parent)
        try:
            with os.fdopen(fd,'wb') as stream:stream.write(p.read_bytes())
            os.chmod(name,0o644);os.replace(name,target)
        finally:
            if os.path.exists(name):os.unlink(name)
    return {relative:sha(destination/relative) for relative in files}


def remove_skill(destination, owned):
    destination=Path(destination);preserved=[]
    for relative,expected in owned.items():
        target=destination/relative
        if not target.exists():continue
        if target.is_symlink() or sha(target)!=expected:preserved.append(str(target));continue
        target.unlink()
    if destination.exists():
        for p in sorted([p for p in destination.rglob('*') if p.is_dir()],key=lambda p:len(p.parts),reverse=True):
            try:p.rmdir()
            except OSError:pass
        try:destination.rmdir()
        except OSError:pass
    return preserved
