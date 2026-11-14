# Implementation task — Codex Agent Hub

Implement the Codex Agent Hub described in `FUNCTIONAL_SPEC.md`, using `TAGGING_BEHAVIOR.md` and `REFERENCE_QUERIES.md` as functional references and the bundled `evidence/` inventory and trace capture as source evidence.

**Build running software, not another specification.** You own the engineering decisions: choose an appropriate desktop client, background runtime, storage, parser, search, classification, API/CLI, deployment, and testing approach for this Linux/COSMIC Wayland system. The specification describes observable behavior and correctness constraints; do not treat examples as mandates for a programming language, database layout, framework, command spelling, or internal service topology.

Prioritize in this order:

1. **Comprehensive, trustworthy historical ingestion.** Import available past activity and continue collecting independent of the GUI. Preserve enough original event information and source references for new analyses to be defined later. Prevent double-counting, missed audit digests, and silent data loss.
2. **Model × reasoning-effort evaluation.** Provide request-level token accounting, cache statistics, time-window charts, model/effort comparisons, test/build outcomes where observed, and ChatGPT Plus utilization snapshots without inventing quota-to-token billing conversions.
3. **Structured historical reference for Codex.** Support fast searches by project, actual affected path, time, turn, session, agent, recorded action, and factual digest tags. Let agents retrieve concise numbers, digest summaries, and exact source references without loading whole transcripts.
4. **Two usable interfaces.** Deliver an independently closable, polished desktop monitoring app and an agent-friendly, navigable CLI. Both must use consistent definitions and expose the same queryable underlying history. Default CLI output must be bounded; larger results must be saved and selectively retrievable.
5. **Minimal agent tagging.** Keep the existing single factual whole-turn digest. Add only an easy multi-select checklist for concrete facts not reliably extractable from normal recorded activity. No mutually exclusive task types, no additional summarization turns, no judgment-based grades.
6. **Expandable analytics.** Make it straightforward to create new metrics, grouping/filter rules and visualizations over historical data without changing data collection or losing source detail.

Core operation must continue without optional detailed tracing. The hub may use that capture as a fixture and later support it for extra context attribution if independently verified safe and useful. Never globally enable a trace mode that might jeopardize Codex startup without evaluating that effect.

Preserve Codex-managed files, permissions, guardian/security review and current audit-log ownership/factuality guarantees. The monitoring service must not be required for Codex to start or work. Closing the GUI must not stop collection; the GUI should open/reuse a single window for a qualifying interactive root session, not for subagents, compaction, guardian reviews, or background jobs. Never assume window-focus control on Wayland.

**Validate observable outcomes rather than merely asserting them:** historical import/restart/recovery; non-duplicated accounting; complete digest capture through audit rotation; correct model/effort assignment when settings change; project/path queries across worktrees; rolling windows and Plus snapshot semantics; concise CLI with full export; desktop drill-down; window-close independence; source-coverage reporting; and no added monitoring-related model requests.

Build the first complete usable version before pursuing advanced context profiling or niche chart types. If time is limited, finish and verify a running vertical slice, clearly identify remaining gaps, and retain enough structured history to extend it later. Deliver installation/reopen/uninstall guidance and demonstrate real outputs, not mockups.
