# Source distribution and private history backup

This public repository contains the Codex Agent Hub application source, installation code, tests, icon, functional handoff documents, the agent skill/tagging guide and pinned vendored parser. The repository's `.gitignore` uses an explicit allowlist so unrelated audit artifacts cannot be added accidentally.

It intentionally excludes local Codex sessions, prompt dumps, account/configuration inventories, raw trace captures, audit-writer backups, generated activity reports, screenshots of private activity, retained command outputs and the runtime SQLite archive. Some verification documents reference these local-only receipts; they are not part of the public source distribution.

## Restore the application

```sh
git clone https://github.com/DocWobble/codex-agent-hub.git
cd codex-agent-hub
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 install.py
```

GTK4, libadwaita, PyGObject, Cairo, Zstandard and a user systemd session are required. The default fresh installation does not require an audit writer. The optional audit integration requires review of a compatible existing writer. The real-writer integration test is skipped when its fixture is absent; set `CODEX_HUB_TEST_AUDIT_WRITER` to an already integrated test fixture to exercise it. Cloning source does not recreate collected history or make host-specific absolute paths portable.

Keep the installed source checkout in place. Moving it requires updating or reinstalling the launcher and user service.

## Back up collected history separately

```sh
codex-hub archive backup --to /private/backup/location/history.sqlite
```

The runtime archive is normally `~/.local/share/codex-hub/history.sqlite`. A complete installation backup should also preserve the private profiles configuration, digest outbox, audit-writer original and installation manifest. Keep this sensitive data out of Git. The repository alone is an application-source backup, not a backup of your Codex account or collected transcripts.

## Future source snapshots

Review `git status --short` and `git diff` before committing. Push ordinary commits to `origin/main`, without force. Verify the uploaded revision using `git ls-remote origin refs/heads/main` and compare it with `git rev-parse HEAD`. New file categories require a deliberate allowlist change.

The source includes the Hub skill and its tag guide. This host's canonical audit policy and existing project-policy mirrors remain owner-controlled local files, not repository AGENTS.md copies. Installation registers the skill but does not rewrite a new host's policy.
