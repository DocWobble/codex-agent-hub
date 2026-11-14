# Observed verification — 2026-11-12

This records executed checks, not a declaration that every functional handoff requirement is complete.

- Full initial import completed in 194.099 seconds. Later collection uses byte offsets and SQLite projection watermarks. A delivery sample covered 542 inputs (536 rollouts, including 472 compressed rollouts, plus six SQLite databases), approximately 368,000 unique preserved events, 47,300 usage observations and 75 factual digests. The collection health check reported no source issues or malformed records at that time. Counts continue increasing during normal work.
- Accounting coverage: 30,126 observations are legacy cumulative deltas, not authoritative response-ID request counts; 2,721 observations have incomplete effective model/effort fields. These are displayed explicitly. Historical records cannot establish exact legacy request counts or all missing earlier intervals. Approximately 17,000 observations do have authoritative request records. SQLite projections and cumulative snapshots are not added on top of those records.
- Restart: the final captured run compared **47,304 existing usage IDs** and their input/cache/output values before and after a service restart; **47,304 remained identical**. See `VERIFICATION.json` for the full results and scopes.
- Query timing in that run: model/effort comparison 2.305 seconds; project/session lookup 0.397 seconds; affected-path plus file-change lookup 0.255 seconds; last-hour overview 0.413 seconds; full-history quota query 2.663 seconds. These use the populated local archive. Peak RSS for the measurement/query process is recorded in `VERIFICATION.json`.
- The real GTK application rendered overview, models, projects, sessions, digests, events, quota and coverage views. An hourly bar selection produced the expected explicit one-hour filter. The source-evidence and settings windows opened. See `evidence/desktop-pages.json`; the reproducible driver is `tools/verify_desktop.py`.
- A paused-collection native-window/CLI comparison found no differences across 18 shared numerical fields. See `evidence/gui-cli-parity.json`. This tests the actual populated native client and shared CLI, not static mock data.
- Native GUI close/continuity is recorded separately in `evidence/window-continuity.json`: the actual window-close timestamp, events/usage after close and independently active service state. GUI shutdown does not invoke collector shutdown.
- Measured service overhead over one eight-second sample: 0.350748 CPU seconds, **4.38% of one core**, and 15,499,264 bytes of service memory. A recent incremental collection took about 0.09 seconds. These are short local samples, not multi-day benchmarks. The initial import is intentionally more expensive. See `evidence/service-overhead.json`.
- Archive disk use was approximately **7.0 GB** including preserved raw records, full-text index and auxiliary database revisions. Original input files are not deleted or compacted by the hub. No automatic archive retention deletion is implemented.

## Automated checks

20 unittest executions passed (including inherited base cases), covering:

- Effective model/effort changes, authoritative versus cumulative accounting, repeated imports and cross-profile identity.
- Partial/malformed input, retained equivalents after original removal, compressed duplicate histories.
- Audit rotation beyond three recent turns, same-turn corrections, additive tags and unknown legacy tagging.
- The actual installed audit-writer integration in an isolated fixture: session ownership rejection, unchanged three-entry view, durable outbox while collection is absent and ordering rapid corrections.
- Related worktree scope, recorded affected paths, action/period/model cohort filtering, shared metric calculations and full saved selections.
- Duplicate tool-result projections, SQLite revision preservation, quota window semantics and consistent SQLite backup integrity.
- Interactive-root opening/reuse and guardian exclusion through a mocked process launch; actual GTK single-application reuse is separately exercised during delivery.

The final test command was:

```sh
/home/director/.local/bin/codex-output run -- /usr/bin/python3 -m unittest discover -s tests -v
```

Retained test diagnostics: `/home/director/.local/state/codex-output/run-5l3lf5ct`.
Compilation also passed with `python3 -m compileall -q hub tools install.py` (retained diagnostics `run-3bz_68fs`). Later desktop-only fixes were exercised through the real GTK page and close smoke runs.

## Limits of these results

No multi-day soak or exhaustive independent ledger reconciliation has been performed. Tests use fixtures for absent model combinations, rapid rotation, malformed data and source deletion. They establish the tested mechanisms, not completeness of history already deleted before installation. Runtime window classification uses observed user triggers, role/parent metadata and physical session segments; unusual resume layouts may require manual reopen. Shell commands can construct paths dynamically, so explicit path records do not form a complete filesystem ledger.

The first release lacks dedicated task/issue linkage, broad duration/distribution analytics, arbitrary side-by-side cohorts and richer quota trend visualizations. The shared archive and query foundation retain the information needed for those additions. Optional detailed trace attribution remains deferred; no trace mode was enabled, no model calls were added by the software, and guardian/approval/sandbox settings were not changed.

## Desktop interaction and live-refresh correction — 2026-11-12

The original page smoke driver changed the internal page variable, so it did not establish that the real sidebar interactions were usable. The shared overview also occupied most of every page, making navigation changes hard to see. Full-history refreshes queued work behind navigation. These have been corrected: each tab has a distinct layout, new navigation cancels obsolete SQLite queries, and stale results cannot repaint the selected view. A temporary idle-callback loop introduced while implementing the heartbeat was found during the interaction regression and removed before delivery.

The overview now defaults to the last hour. Its read-only heartbeat runs once per second, checks collection freshness independently of expensive queries, and refreshes views when archived records change. Tokens remain observations at request completion, subject to the collector's three-second polling interval; no token rate is fabricated while a request is in flight. The native regression observed the displayed request count change from 12 to 14 and the selected event count from 133 to 145 without a manual refresh.

`tools/verify_desktop_interactions.py` emitted actual sidebar button clicks across all eight tabs, checked headings/selection/chart visibility, superseded a full-history query with rapid session/digest navigation, and exercised repeated application activation. Two ordinary launches and a launch on a separate D-Bus session all exited successfully while the original main window remained the only main window. The complete successful run took 33.772 seconds and recorded 33 heartbeats, avoiding an unbounded idle poll. Evidence: `evidence/desktop-interaction-regression.json`; actual model-page image: `evidence/desktop-models-fixed.png`. Run this driver while Codex is active, because its live-update phase waits for genuine completed usage rather than inserting fabricated production events.

Window reuse now identifies the main monitor explicitly, without depending on window focus. A per-user advisory lock prevents duplicate windows even across D-Bus sessions. The collector consumes qualifying starts without spawning a GUI process while the monitor is already open. New automatic launches use a separate `codex-hub-desktop.service` user unit, so collector restarts cannot kill the monitor. The final independent-cgroup check is in `evidence/window-collector-isolation.json`.

23 unittest executions passed, including new tests for cancelling queries and releasing their connections, a focus/bus-independent singleton lock, and consuming session starts without relaunching an existing monitor. Retained diagnostics: `/home/director/.local/state/codex-output/run-r3r8gv6n`. The native interaction regression additionally tests the actual launch forwarding and GTK widgets.

## Verification classification correction — deployed November 13, 2026

Replaced whole-command keyword matching with version-2 literal executable/subcommand classification. Tests explicitly cover test names in documentation, paths and quoted text; Python source and heredoc bodies; shell conditionals/pipelines and compound commands; help/collection/syntax-only modes; wrapper tools; structured receipt metadata versus stdout; projection precedence; completion revisions; unknown-outcome rate semantics; and mutually exclusive collector/rebuild locking.

**43 unittest executions passed**, including inherited integration cases. Final retained diagnostics: `/home/director/.local/state/codex-output/run-q8p6oflu`. No records from a compound or ambiguous command are given a guessed individual test exit. When there are no known direct test outcomes, the failure-rate metric is null/Unknown rather than zero. Exit-zero/nonzero refers to command processes, never an inferred test-case count or a quality score.

The final rebuild processed **65,599 preserved command-related events**. It staged derived data and atomically published classifier version 2. The complete request-ledger SHA-256 before and after was identical; original event counts and summed original-content lengths also matched. Version-1 derived labels remain available alongside the current derivation. The rebuild receipt is `reports/classifier-v2-rebuild.json`. An initially inefficient reconciliation join was interrupted and replaced with an indexed, command-first join; the completed rebuild took about 15 seconds on the already warm archive.

The two actual false-positive examples cited in the efficiency assessment now have ordinary command labels, not test labels. `evidence/classifier-v2-validation.json` records the old/new derivations and compares **all shared GUI/CLI numerical fields** for an identical frozen scope: no differences. The native screenshot was taken during paused collection for this parity check, so its stale-collector banner is expected; collection and the single native window were subsequently restarted and observed active.

Current CLI/GUI expose unknown exits, unscoped verification commands and parser coverage. Invocation projections excluded from counting remain searchable separately. Previously saved selections retain their original classifier version and warn when it differs from current history. Unknown/custom runners and unsupported shell forms remain unclassified rather than acquiring inferred test results. The earlier efficiency assessment's token measurements remain valid; corrected command accounting does not establish matched-task productivity improvement.

## Audit-rule tagging and packaged skill — November 13, 2026

At the owner's explicit instruction, the canonical `/home/director/AGENTS.md` audit-continuity rule now requires checklist review on the same whole-turn record and loading the installed Hub skill when using the program. The eight-predicate guide is in the existing `/home/director/.codex/AUDIT_WORKFLOW.md`; the existing writer's reminder routes to it. Two existing canonical policy mirrors were refreshed verbatim while preserving their project-reference sections, and the global policy symlink was retained. Previous policy/workflow versions were backed up in the private runtime state directory. No new repository AGENTS.md, override file or hook activation was created.

The source now packages `skills/codex-agent-hub/`, with a SKILL.md, implicitly invocable UI metadata and the factual-tagging reference. The installer registers that skill, tracks installed file hashes and preserves user edits on upgrade/uninstall. Its reminder upgrade is idempotent. Installer operations still do not edit a new host's canonical policy automatically.

50 unittest executions passed, including skill installation/update, preflight rejection of modified/unmanaged skills, preserving modified/unowned files on uninstall, removal of unchanged owned files, vocabulary agreement and idempotent compilable reminder insertion. Retained diagnostics: `/home/director/.local/state/codex-output/run-3wfk7kd_`. Both source and installed skill passed the skill-creator validator. A fresh local skill-discovery query using the owner's exact unseeded request returned `codex-agent-hub` first after refining its discovery description; the initial description had ranked second behind an unrelated raster-logo skill. This is observed discovery, not a claim that metadata alone enforces every future model choice; the canonical rule explicitly routes Hub use to the skill.

Installed skill hashes, writer checksum/reminder, canonical mirror equality and all eight guide IDs were checked against the actual installed files. No new model request or second reporting turn is part of the workflow. Tag selection is mandatory review, not a forced nonempty list or retroactive assertion about old records. Existing sessions must reread updated instructions; fresh sessions advertise the installed skill normally.
