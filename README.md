# Codex Agent Hub

A native GTK 4 / Adwaita desktop application, independent user-service collector and bounded agent CLI for Codex activity and historical evidence. Explore sessions, projects, model/effort usage, source references and searchable digests through a shared local query engine. Everything runs locally, without model calls, a web server or outbound telemetry.

**Release status:** public developer preview. The core application was exercised on the development workstation. Default fresh installation does not require or modify a local audit writer; the optional integration requires a compatible existing writer. See [installation requirements](#installation-and-operation), [verification](VERIFICATION.md) and the [functional specification](codex_agent_hub_functional_handoff/FUNCTIONAL_SPEC.md).

## Open and use

After installation, open **Codex Agent Hub** from the application launcher, or:

```sh
codex-hub gui
codex-hub --help
codex-hub models list --limit 8
codex-hub sessions list --project /path/to/project
codex-hub events list --path /path/to/project --action file.change --since 1w
codex-hub digests list --project /path/to/project
codex-hub search query --q 'Driver/library version mismatch'
codex-hub overview list --since 5m --json
codex-hub quotas list --limit 4
codex-hub health
```

`--since` accepts `1m`, `5m`, `1h`, `1d`, `1w`, or ISO timestamps/dates. `--until` is exclusive. Filters combine. `--lineage SESSION` includes observed descendants; `--role guardian` restricts to identified guardian sessions. Project scope includes existing worktrees sharing a discovered Git common directory. Starting directory and recorded affected paths remain separate: use `--path` for file-change/command operands even when an agent started elsewhere. Recorded command operands establish a reference, not successful file access or modification.

Every CLI selection saves its complete result privately and prints a query ID and file path. Default output is 12 rows; the maximum page is 100. JSON previews cap hourly buckets at 168; the saved selection has the complete series. Full exports can be large.

```sh
codex-hub results QUERY_ID --offset 12 --limit 12
codex-hub results QUERY_ID --refine '{"effort":"high"}'
codex-hub record EVENT_ID --offset 0 --chars 4000
codex-hub record EVENT_ID --raw
codex-hub auxiliary list --q 'guardian' --limit 5
codex-hub metrics
codex-hub checklist
```

`record` reads the preserved original even after its source disappears. Source offsets for Zstandard files refer to **decompressed** JSONL bytes. `auxiliary` exposes preserved SQLite rows and revisions; these are deliberately not counted as additional requests or automatically joined to unrelated turns. Search snippets and raw content require explicit inspection. The archive contains sensitive transcripts; its directory is mode 0700.

## Desktop

Overview, model/effort comparison, projects, sessions/agents, digests, source explorer, Plus windows and source health share the same query engine as the CLI. Select a model pair, project, session or chart bar to drill down. Select an event to inspect its original record and precise references. **Save selection** prints a saved result path and equivalent CLI query ID in the status line. Advanced filters expose path, model, effort, session/turn, lineage, actions/tools, tags, profile and custom dates. Settings controls automatic window opening and displays archive/profile configuration.

The overview opens on the last hour. A lightweight heartbeat checks freshness every second; matching views refresh when collected records change. Accounting appears at request completion (plus the collector’s three-second polling interval). Historical queries run in cancellable workers, so changing tabs supersedes old work. Each tab has its own layout; charts stay on the overview.

A single Adwaita application ID and per-user file lock reuse the main monitor regardless of focus or D-Bus session. The collector consumes new root-session starts without launching anything while that window is open. Automatic launches run in a separate user-service cgroup, so restarting collection cannot terminate the monitor. Fresh user-triggered root activity opens one window per observed physical session segment; children, guardian/review/exec agents and non-user triggers are excluded. It never attempts to force Wayland focus. Closing the window leaves the service running. A resume without a distinct session-meta segment cannot be reliably recognized; reopen manually in that case. Automatic opening is best-effort and has no Codex startup dependency.

The actual populated-window screenshot is kept locally at `evidence/desktop.png`; private activity screenshots are excluded from the source repository.

## Installation and operation

Requires the installed system Python 3, PyGObject, GTK 4, libadwaita, Cairo bindings, `zstd` and a user systemd session. The vendored parser is included. Install the required system packages for your distribution. A fresh default install leaves the audit writer untouched. To enable durable audit-writer integration, inspect `~/.codex/hooks/audit_log.py` and run `install.py --with-audit-integration` only if it is compatible. Upgrades preserve an existing integrated installation. To inspect the source without installing, run `/usr/bin/python3 -m hub --help` from the repository root.

```sh
/usr/bin/python3 install.py
systemctl --user status codex-hub.service
systemctl --user restart codex-hub.service
journalctl --user -u codex-hub.service -n 30
codex-hub collect
```

The service starts with the user's environment. Keep this source directory in place; the launcher and service use it. The service has reduced CPU/I/O scheduling priority and a single-collector lock. It polls every three seconds, preserves partial lines until complete, retains malformed records and reports errors. Changed files resume from byte offsets; changed compressed segments replay idempotently. SQLite inputs are opened read-only. Immutable log rows and per-thread projection watermarks prevent expensive full rescans. Database projections are archived as versions without adding usage.

The private archive is `~/.local/share/codex-hub/`. `profiles.json`, if present, is a JSON array of explicit Codex profile directories; the default is `~/.codex` plus a distinct `CODEX_HOME` if supplied. Adding profiles requires restarting the service. Source discovery covers current/archived JSONL and Zstandard rollouts, the local audit log and profile SQLite databases.

### Audit preservation and checklist

Opt-in audit integration backs up the existing audit writer in the archive and adds a small optional outbox after its successful canonical save, under its existing lock. Its validation, authorship, mnemonic rules, atomic audit replacement and three-entry retention remain in place. Outbox failures emit a warning and cannot block Codex. Future accepted digests remain recoverable while the collector is stopped. Historical rotated digests are recoverable only if successful writer receipts still exist; the hub does not invent them.

The owner-approved audit rules require reviewing the factual checklist with every existing whole-turn record. Append repeatable `--fact ID` flags for every applicable predicate to that **same** audit `record` command; omit all flags when none applies. `codex-hub checklist` lists eight concrete predicates and definitions. No extra reporting action or inference turn is needed. Tags have vocabulary version 1; untagged history is unknown, never confirmed false. Corrected same-turn digests update the current record while preserving prior accepted versions. Outbox timestamps have subsecond resolution to order rapid corrections.

Remove `audit-outbox.enabled` to disable preservation; remove `auto-window.enabled` to disable automatic opening. Never manually assert machine-derived token/model/tool fields in the checklist.

### Backup, update, uninstall

```sh
codex-hub archive backup --to /private/path/codex-hub-2026-11-12.sqlite
/usr/bin/python3 install.py --uninstall
```

Backup uses SQLite's consistent online backup API and refuses to overwrite an existing destination. It contains preserved events, digests, references, auxiliary source versions and analytics. For an exact installation backup, also copy the profile configuration, installation manifest and digest outbox after stopping collection/audit writes. Queries are disposable exports.

Uninstall stops/disables the service and removes the launcher and desktop entry, retaining all private history. It restores the original audit writer only if the installed file still matches this installation's checksum; otherwise it disables the outbox marker and leaves later edits intact. No guardian, sandbox, approval policy or trace setting is changed. The installer does not edit canonical AGENTS.md; any owner-approved audit-policy changes are managed separately. Codex remains usable without the service or application.

Updates: stop the service, take a backup, update these source files, run the tests and rerun the installer, then restart. Schema 1 uses additive/idempotent setup; incompatible future migrations must explicitly version and back up the archive. Current release has no retention deletion job; monitor disk use and back up before removing history.

## Accounting and extensibility

`token_usage_record.usage` with response IDs is authoritative. Snapshots and SQLite projections never add a second copy. Response IDs are scoped by profile. Effective model/effort are captured in event order from turn contexts and settings changes, not from a session's final settings. Unknown values stay unknown. Cached input is a subset of input; reasoning is displayed separately and never added again to output.

For legacy sessions **without any authoritative request records**, advancing cumulative snapshots supply usage deltas. Identical repeated totals contribute nothing; first snapshots use only their last attributable usage. These are labeled observation counts: missing intermediate snapshots, resets, or model changes between observations can prevent exact request counts/settings attribution. A session with any authoritative records does not mix in snapshot deltas; incomplete older intervals may therefore remain unaccounted. Raw snapshots remain available for future reconciliation.

Path/action/tool/text/tag selections define a cohort of matching turns for request totals. Those requests count once, even if many events match. Outcome counts describe matching recorded execution activities, not proven code quality; command exits are not parsed test-case counts. Duplicate command projections with shared call/item IDs count once. Tool durations are observed execution durations and can overlap; they are not model generation time or wall-clock active time. Quota windows retain profile, account, limit ID, reset and independent primary/secondary percentages. There is no token-to-Plus conversion.

`hub/collect.py` contains version-1 deterministic source adapters/classification; `hub/query.py` defines shared filters and metric units/calculations; `hub/desktop.py` visualizes those results. Preserved original events and SQLite versions permit new metrics without new collection or rewritten digests. The included extension metric, failed observed test executions per million input tokens, is exposed in both interfaces and model groups. Add future metrics to the shared registry/calculation, with explicit null behavior and tests. FTS5 supplies literal textual retrieval; no embeddings or inference.

## Verification and remaining scope

See [VERIFICATION.md](VERIFICATION.md) and [VERIFICATION.json](VERIFICATION.json) for actual import, restart, query, native-window and overhead evidence. This is a usable first release, not a claim that every handoff acceptance case has been proven over days.

Remaining scope: multi-day soak, exhaustive independent validation of legacy usage and shell-path extraction, robust resume recognition without a new session segment, richer percentile/distribution and quota trend charts, arbitrary cohort side-by-side controls, dedicated task/issue linking and complete unknown-schema reconciliation. Settings has basic controls rather than a full profile/retention editor. Detailed context attribution is deferred and tracing remains disabled. Historical source absence is not repairable by this application.

### Verification classifier v2

Test/build labels now come from literal executable/subcommand positions in recorded shell syntax, not keyword matches in filenames, quoted text, documentation, Python source or heredoc bodies. Bash syntax is parsed locally using vendored `bashlex` 0.18 ([source](https://github.com/idank/bashlex)); no recorded command is executed by the classifier.

Only a single directly scoped known verification command can receive a process exit outcome. Compound/conditional/piped/dynamic verification commands retain unknown individual outcomes (`test.command`, `build.command`, `verification.command`), even if their enclosing shell exits zero. Help, collection-only and shell syntax-only operations are excluded. Custom test scripts without a known runner contract remain ordinary commands; unsupported syntax remains visible in classification coverage. A zero exit describes the observed command process, not a count of passed test cases or proof of code quality.

Typed command-execution projections are the counting authority within a turn when available. Their invocation projections remain searchable as `test.invocation` / `build.invocation` rather than additional runs. Revisions with the same recorded operation ID contribute one latest known outcome. Relationships are not guessed from similar command text or timestamps. Missing execution projections can therefore leave incomplete intervals rather than inflated counts.

The installed archive has been rebuilt from preserved originals under classifier version 2. Prior derived labels are retained in `classification_history`; exact source events and request accounting remain unchanged. `codex-hub record ID` includes derivation history and parser details. Queries/exports record their classifier version; previously saved results remain immutable and warn when loaded against a different current version.

To rebuild after future classifier updates:

```sh
systemctl --user stop codex-hub.service
codex-hub reclassify
systemctl --user start codex-hub.service
```

Rebuild takes the collector lock, stages derived results and publishes them atomically. It verifies the complete token-ledger fingerprint and original event counts/content lengths before returning. Collection must be resumed after an interrupted rebuild; staged work can be rerun safely. No Codex-managed source is edited.

## Source distribution and private history

See [BACKUP.md](BACKUP.md) for repository contents, restoration and the separate private history-backup boundary.

## Agent skill and audit-rule adoption

Installation includes the normally discoverable `codex-agent-hub` skill under `${CODEX_HOME:-~/.codex}/skills/codex-agent-hub`. The source package is `skills/codex-agent-hub/`. It teaches bounded historical queries, accounting/coverage limits and the existing whole-turn digest plus factual-tag procedure. Explicit invocation is `$codex-agent-hub`; automatic skill discovery is enabled.

The development installation adopts the checklist in its owner-controlled local audit policy and points its existing writer reminder to the local workflow guide. Other installations must review and adopt their own policy explicitly. This changes instructions, not the disabled Stop hook or approval/security behavior. Existing sessions should reread the canonical policy/skill; fresh Codex instances discover the installed skill normally. No extra summary turn, invented tags or forced nonempty selection is required.

Skill updates/removal use installed file hashes. Locally edited skill files are preserved: an update refuses to overwrite them, and uninstall retains them. Installing this app on another host does not silently modify that owner's canonical policy; the packaged skill carries its own tagging guide for adoption there.
