"""Narrow, reversible audit-writer extension. Never changes record validation or retention."""
import hashlib
import json
from pathlib import Path

START='# BEGIN CODEX HUB OUTBOX V1'
END='# END CODEX HUB OUTBOX V1'
FACTS={
 'requirements_written':'Wrote or revised a requirements document.',
 'plan_written':'Wrote or revised a technical specification or implementation plan.',
 'research_documented':'Documented research findings beyond performing searches.',
 'cause_documented':'Documented a specific cause for an observed bug.',
 'api_changed':'Added a callable API endpoint or changed an API contract.',
 'tests_changed':'Added or modified test cases.',
 'docs_written':'Created or revised user/developer documentation.',
 'external_blocker':'Ended blocked by an unavailable external dependency.',
}

def ensure_tagging_reminder(text):
    marker='Review factual tags in '
    if marker in text:return text
    anchors=[line for line in text.splitlines(keepends=True) if 'If orientation is needed, use history --budget 600' in line]
    if len(anchors)!=1:raise ValueError('Audit reminder changed; preserve it and review the tagging insertion')
    guide=Path.home()/'.codex/AUDIT_WORKFLOW.md'
    insertion="            'Review factual tags in "+str(guide)+"; add --fact ID for each applicable predicate to this same record, or none when no fact applies. '\n"
    return text.replace(anchors[0],insertion+anchors[0],1)


def patch_writer(path,install=True):
    text=path.read_text()
    if START in text:
        begin=text.index(START);end=text.index(END,begin)+len(END)
        text=text[:begin]+text[end:]
        # Markers wrap exactly one inserted block; no broad ownership changes.
        text=text.replace('\n\n\n','\n\n')
        # Each block is removed below using its own markers (the main marker is singular).
    if not install:return text
    needle='        save_log(data)\n'
    if text.count(needle)!=1:raise ValueError('Audit writer changed: integration requires exactly one save_log(data); refused')
    block='''        # BEGIN CODEX HUB OUTBOX V1
        # Optional local preservation AFTER successful canonical save, under the same writer lock.
        # Monitoring errors never block Codex or change audit ownership/three-entry retention.
        try:
            hub_home = Path.home() / '.local/share/codex-hub'
            if (hub_home / 'audit-outbox.enabled').exists():
                import hashlib as hub_hashlib
                hub_entry = dict(workspace=workspace, session=session, turn=turn,
                                 ts=datetime.now(timezone.utc).isoformat(), recorded_timestamp=entry['timestamp'], summary=summary,
                                 source=str(LOG), tags=None, vocabulary=None)
                if references:
                    hub_entry['per'] = entry['per']
                hub_outbox = hub_home / 'digest-outbox'
                hub_outbox.mkdir(mode=0o700, parents=True, exist_ok=True)
                hub_key = hub_hashlib.sha256(json.dumps(hub_entry, sort_keys=True).encode()).hexdigest()
                atomically_write(hub_outbox / (hub_key + '.json'), json.dumps(hub_entry) + '\\n')
        except Exception as hub_error:
            print('Codex Hub preservation warning: ' + str(hub_error), file=sys.stderr)
        # END CODEX HUB OUTBOX V1
'''
    text=text.replace(needle,needle+block)
    text=text.replace("tags=None, vocabulary=None)", "tags=getattr(args, 'fact', None), vocabulary=1 if getattr(args, 'fact', None) else None)")
    anchor="    writer.add_argument('--summary',"
    position=text.index(anchor)
    text=text[:position]+"    writer.add_argument('--fact', action='append', choices="+repr(list(FACTS))+", help='Optional additive factual checklist; no grades. See codex-hub checklist.')\n"+text[position:]
    return ensure_tagging_reminder(text)
