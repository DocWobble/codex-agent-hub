# Codex Agent Monitoring Hub — functional product specification

**Revision:** November 12, 2026  
**Scope:** The required behavior of a local monitoring, analytics and historical-reference application. **No programming language, GUI framework, database, index format, collector mechanism, internal API protocol, source parser arrangement, or fixed CLI command vocabulary is prescribed.** Codex selects the implementation after inspecting the actual installation.

## 1. What the finished application is

A standalone, professional desktop **activity monitor** for Codex, backed by an independent always-on local collection and analytical service, accessible also through a compact, navigable agent CLI.

Its two core uses are:

1. **For the user:** Understand what Codex and its agents are doing, how much work/usage they consume, and how **model × reasoning-effort** choices correlate with measurable outcomes. The primary subscription is ChatGPT Plus with per-session/weekly usage limits, **not per-token billing**.
2. **For Codex:** Retrieve historical project/task/session findings, accomplishment digests, relevant actions, metrics and precise transcript references with a small query, rather than hunting through raw logs or rereading whole audit histories.

It is **an analytical/reference instrument**, not an agent supervisor. It does not evaluate quality via another model, alter Codex behavior, intervene in security reviews, or impose an active harness. It must not create extra monitoring-specific inference requests or separate agent-reporting turns.

## 2. Collection and historical completeness

- Begin collecting automatically with the user's working environment and continue regardless of whether the desktop client is open. Record activity from concurrent relevant Codex instances, their subagents and guardian/security reviews where observable.
- Import available prior history at setup. Continue updating as new activity appears, including between whole-turn audit digests; reconcile the finished turn when its digest is written.
- **Store and organize the richest practical existing structured record, not only a predetermined set of chart totals.** Preserve chronology, original source values, event types, meaningful text for retrieval, identities, event relationships, original record references and version/coverage information. Future analyses should be possible without asking Codex to reperform past work.
- Preserve needed history before Codex rotates, compresses or deletes its own records, and before the audit log's recent-entry view removes older digests. Retention/storage controls may bound large sensitive or binary payloads, but data loss or missing originals must be visible.
- Work across resumed logical sessions, multiple physical transcript segments, multiple Codex profiles where present, concurrent worktrees, model changes mid-session and nested agents.
- Never count the same response or event twice merely because it appears in multiple sources, projections or resumed histories. Distinguish per-request usage from cumulative snapshots.
- Do not silently interpret missing information as zero or fabricate relationships. Surface freshness, incomplete intervals, unknown/missing fields, and unassociated events when they affect results.
- Treat session starting directory, affected paths, worktree and project identity as distinct. A session can touch multiple projects and directories; worktree-level totals must not automatically absorb unrelated paths.
- Do not mutate Codex-managed transcript/databases or overwrite other sessions' audit records. Any small integration with the existing audit writer must preserve its established authorship, factuality and atomicity guarantees.

**Observable completion:** After importing and collecting for days, the user can query past work even after the original recent-audit entry has rotated. Restarting the hub does not duplicate token totals or erase earlier collected information.

## 3. Digests and multi-label classification

- Continue using the existing **one-to-three-sentence factual accomplishment digest per completed whole turn**. This is the only routine agent-authored monitoring information.
- Derive all concrete operational labels possible from already recorded events: what tools or plugins were called, what searches or file operations were recorded, which tests/builds ran, exit results, agent spawns, approvals, quota events, compaction, etc. Record occurrence, count, sequence and operands where the source supports them.
- Add at most a **short factual, additive Boolean checklist** to an existing digest for concrete semantic actions that are not reliably observable in machine records. There is **no single task type** and no requirement to fit a turn into a category. A turn may have many labels.
- The agent must be able to apply the checklist by referring to what it just did and observed; no interpretation about significance, purpose, complexity, quality or success unless that result was explicitly observed.
- Do not manually tag transcript-derived quantitative or identity fields. An agent should never re-enter model, effort, token count, project path, session IDs, tool invocations or file access already recorded.
- Retain the checklist vocabulary/version applicable to each tagged digest. Do not treat older untagged records as confirmed negatives. Allow future tags and deterministic classifiers to be added and historical records to be reclassified without rewriting or inventing old agent assertions.
- Keep digests and tag matches immediately searchable and linked to turns, projects, relevant events, related work, and exact transcript records. More details in `TAGGING_BEHAVIOR.md`.

**Observable completion:** A turn involving a plan, an endpoint change, web searches, failing then passing tests, and documentation can be retrieved by all applicable concrete actions; there is no forced choice of 'feature', 'research' or 'testing'.

## 4. Core analytics: model × reasoning effort first

Comparisons must use the **effective model and reasoning effort used for each recorded model request**, not merely the final setting of the session.

At minimum, the user can see and compare for any selected model/effort pairing and scope:

- Input tokens, cached input, noncached input when derivable, output tokens, reasoning usage when recorded and not double-counted, request counts, and distributions/trends.
- Usage over a session, turn, project, affected worktree/path, agent lineage, time period, and multi-label activity cohorts. One root session with multiple subagents should have meaningful attributable and combined totals without double-charging shared records.
- Elapsed turn/session durations; observed model/tool/active intervals where supported; failed/aborted executions and repeated attempts when recorded. Distinguish observed active work from merely leaving a session open.
- Recorded verification activities and results: tests, builds, errors and later successful runs when available; associate relevant results with turns/tasks and source revisions where recorded.
- Counts of completed/aborted turns, factual digests and relevant work artifacts, with evidence to inspect what was produced. Multiple turns may contribute to one logical task, and one turn may touch multiple related tasks. Do not insist on a specific task-table model; enable this use case where IDs/links are available.
- Guardian/security-review overhead separately from explicit code-quality review and ordinary implementation agents, when identifiable.
- Sample size and scope of every comparison. Make it possible to restrict comparisons to the same project, similar observed activity or the same test/suite/issue where known, rather than automatically ranking models doing unrelated work.

**Performance means observable work and verification**, not a hidden quality or productivity score. The client may display comparative relationships (tokens per completed turn, requests per verified test run, failure/retry rates, time to an observed outcome) when records support them. Any inferred comparison must retain the underlying counts and be inspectable.

**Observable completion:** Select model A/high and model B/medium, a project and a period; view and export usage, request counts, recorded work/digests, tests/results and the exact sessions behind each aggregate, with identical numbers via CLI.

## 5. ChatGPT Plus limits and rolling activity

- Show available Plus usage window snapshots, percentage used, resets and changes over time. Preserve their own recorded limit identity and profile/account scope when known, and never combine distinct limit windows or profiles by accident.
- **Do not convert raw tokens into invented Plus quota units.** A token chart and a Plus utilization chart may be placed together for correlation, but exact debits per model request should appear only when directly established.
- Provide live/rolling last-minute, five-minute, hour, day, week and custom range views for aggregate and scoped activity: tokens, requests, tool activity, concurrent agents/sessions and current status where observable.
- Values can update at request completion if that is the earliest available accounting; show last update time and missing-data intervals. Never present extrapolated rate or status as observed without labeling it.
- The live monitor and historical views operate across all sessions or drill down to a selected project, worktree, session or agent.

**Observable completion:** Close the UI during active Codex work, reopen it later, and see the intervening activity correctly reflected in rolling windows and history.

## 6. Agent reference bank and search

A user or agent should be able to retrieve **all relevant work on a project** as one structured result: aggregate metrics, chronological digest history, sessions/turns and agents, file/command/test activity, and precise links to original transcript records.

Search and filtering must support useful combinations of project, repository/worktree, **actual affected path**, session/turn/agent, model/effort, dates, commands/tools/plugins, recorded actions, semantic tags, digests, errors, issues/plans and other identifiers where present.

- A match yields a concise factual summary, result counts and IDs, narrow snippets when appropriate, and a way to inspect the full original source event or transcript portion.
- Search results can be narrowed, sorted, traversed and combined without re-reading entire source files in the agent context.
- Show exact original reference identity and, where available, the record location/offset. If the original was removed, the preserved equivalent should remain accessible or the limitation must be clear.
- Display the sequence of activities, not only the final digest or an artificially condensed classification.
- Distinguish recorded facts from computed statistics through clear labels/units and links; no subjective evidence-ranking workflow is required.

**Observable completion:** The agent can ask for all sessions modifying a directory last week and receive counts, digest excerpts, model/token breakdown and navigable source references without a giant wall of raw transcript text.

## 7. Two interfaces with one analytical meaning

### Desktop application

- A **proper standalone, professionally designed Linux desktop application** compatible with the user's COSMIC Wayland environment, with the usability and visual density of a modern GPU/system activity monitor—not a terminal applet or a temporary Python plotting window.
- Opens or reuses one monitor window for a qualifying interactive **root Codex session** start/resume. Do not spawn windows for subagents, guardian reviews, background jobs or compaction. It can be manually opened anytime; closing it only dismisses the window. Do not require force-focus behavior that Wayland may forbid.
- Show overview/live activity, model/effort comparisons, project and session history, digest feed, searchable source references, quota snapshots, collection health and settings.
- Dynamic interactive charts/tables: select periods, choose grouping/metrics, apply multiple filters, compare cohorts, select a spike/bar to inspect contributing records, and export the current analytical selection to the agent interface. Graph labels explain units, time scope and coverage.

### Agent CLI

- A clear **hierarchical, discoverable interaction tree** akin to a well-designed Rust CLI UX; **Rust itself is not required**. Each area offers meaningful help and predictable arguments; unfamiliar commands return useful corrections and available choices.
- Expose the same query and analytical capabilities as the GUI (except intrinsically graphical presentation), not a separate limited statistics system.
- Return bounded high-level numbers and top matching records by default, with an identifier and private path for a complete saved result. Permit paging, exact-record lookup, export, and narrowing from a prior query.
- Plain text and machine-readable output are both usable. Never flood an agent's context with a full transcript or thousands of rows merely because it asked for a count or brief lookup.
- The same metric with the same scope/filter/time definition must yield the same result through both interfaces.

**Observable completion:** Select a token-usage spike in the GUI, inspect relevant sessions/digests, and retrieve/export the equivalent data through a short CLI query. GUI closed does not affect CLI operation.

## 8. Analytical extensibility

The first release should not be a giant fixed dashboard. It should be **easy to add a new useful analysis over already collected history**.

- Preserve raw structured events, categorical attributes, relationships and relevant textual references richly enough that a new calculation need not trigger full source rediscovery or new agent reports.
- Allow additional deterministic classifiers and metric definitions to be introduced, tested, recalculated against historical data, and exposed to both desktop and CLI without restructuring the whole product.
- A new metric can define its units, valid groupings, calculation/aggregation and behavior for missing fields; a new chart can visualize an existing query result. **The implementation mechanism is Codex's choice.**
- Histories must remain reproducible enough to compare measurements before/after analytic definition changes; classification revisions must not silently alter an agent-authored digest.
- Avoid introducing a large plugin runtime, arbitrary code execution, autonomous analytics agents, or third-party account integrations just to meet the extensibility requirement.

**Observable completion:** Add a new metric such as *failed observed test runs per million input tokens* and make it filterable by model/effort/project in both CLI and GUI using previously collected data, without changing collection behavior or regenerating agent digests.

## 9. Optional detailed context profiling

The controlled trace capture showed possible raw-output vs model-visible content attribution and repeated item membership across requests. **This is an extension path, not a blocker for v1.**

- The initial product must function from normal records without detailed tracing being globally enabled.
- If detailed tracing is later enabled, treat startup reliability, privacy, performance overhead and retention as product requirements. Failure to capture detail must never prevent Codex from working.
- If available, expose raw returned content size, model-visible content token estimates, request membership and cumulative appearances separately from authoritative request token counts. Avoid falsely assigning exact billed/cache tokens to files from request-wide totals.
- Detailed tracing is useful only insofar as it improves the user analytics or the agent reference bank, not as a standalone instrumentation project.

## 10. Safety, overhead, reliability

- No model calls, LLM summarizers, embeddings-based inference or monitoring-specific additional agent turns. The minimal digest checklist accompanies an already-required turn summary. The hub performs its own computational classification and arithmetic.
- Codex must work normally with the GUI closed, collection stopped, or the entire hub uninstalled. Never alter guardian permissions, security reviews, sandbox boundaries or approval behavior.
- Keep local data private, make explicit export/sharing choices, avoid exposing sensitive transcript content in ordinary previews, and avoid public network listeners or unnecessary telemetry.
- Collection should be lightweight enough not to interfere materially with normal coding; measure its CPU, memory, disk and ingestion lag on realistic activity.
- Surface source coverage and parser compatibility issues visibly. Handle restarts, partially written records, absent originals, new record types, and transient errors without corrupting history or quietly losing important events.
- Provide reliable install, startup, manual reopen, backup/export, update/migration and uninstall guidance appropriate to the chosen implementation. Existing Codex sources should remain unchanged.

## 11. V1 acceptance tests (behavior, not implementation)

1. **Historical import:** Import representative existing histories; a project lookup lists the expected sessions, digests and transcript references, including related worktrees and subagents.
2. **Live continuity:** Observe new request/tool events while a Codex session is active. Close the GUI; events continue to accumulate; reopen and see the intervening period.
3. **Audit history:** Save multiple turns that exceed the source audit's three-entry recent view. All earlier digests remain searchable in the hub. Editing a same-turn digest updates its factual record without inventing a second independent completed turn.
4. **Accounting:** Reimport, restart and exercise resumed/collaborative sessions. Request-level totals remain non-duplicated. Cached and reasoning fields are handled according to source semantics; missing responses are visibly reported.
5. **Model comparison:** Compare different effective models and reasoning efforts, including a session that switches settings. Show counts, usage, time/outcomes where available and matched source records. Synthetic fixtures may fill absent local combinations.
6. **Quota:** Show recorded Plus primary/secondary utilization and reset time, with distinct windows/profiles and no false token-to-quota conversion.
7. **Multi-label tags:** Demonstrate automatically derived activity, agent-confirmed facts on the existing digest, untagged legacy turns and no single-category requirement; never force the agent to duplicate already recorded fields.
8. **Reference search:** Search by project plus affected directory and action tag; retrieve digests, matching events and precise source segments through GUI and bounded CLI.
9. **Metric extension:** Add and expose one new calculated metric using archived data without adding a new collector or asking Codex to rewrite its history.
10. **Window lifecycle:** Launch one reusable desktop window for interactive root activity, not for child/guardian/compaction; manually reopen; closing it never terminates collection. If a platform cannot reliably raise focus, simply opening/reusing the window is enough.
11. **Failure isolation:** Stop the hub or feed it a malformed/partial record. Codex still functions. Restart recovery does not corrupt collected history; the client reports gaps.
12. **Delivery:** Provide working local installation/launch and actual populated GUI and CLI examples, meaningful verification results, overhead measurements and known limitations. A mockup or design document alone does not pass.

## 12. Priorities and deferrals

**Required first release:** reliable comprehensive data preservation; usable project/session/digest search; accurate model/effort token comparison; current and historical Plus-window/rolling activity display; shared CLI and polished desktop client; independent background operation; minimal deterministic tagging and factual digests; extensibility foundation.

**Can follow the first working release:** deep per-source context attribution with optional trace; broad specialized metric catalog; elaborate relationship visualizations; sophisticated cohort matching; unrelated analytics modules.

Do not build an enterprise analytics suite. Deliver a complete, usable instrument first, preserving enough original information that later features are incremental rather than rewrites.
