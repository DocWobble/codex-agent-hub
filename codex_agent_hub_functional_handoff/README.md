# Codex Agent Hub — functional implementation handoff (revised November 12, 2026)

**Purpose:** Build a standalone desktop activity monitor and a structured, searchable history/reference service for locally running Codex. It should help the user evaluate **model × reasoning-effort consumption and actual observed work**, and help agents retrieve prior work without re-reading large transcripts.

**This is a product contract, not a prescribed implementation.** Codex chooses languages, desktop framework, storage engines, parsers, indexing, background-process arrangement, metric-extension mechanism, packaging, and exact CLI spelling based on the actual host and installed Codex version. Choices must meet the required behavior and acceptance tests.

## Package

1. `BUILD_PROMPT.md` — task to give Codex with this package and the two evidence files.
2. `FUNCTIONAL_SPEC.md` — authoritative product behavior, priorities, and acceptance tests.
3. `TAGGING_BEHAVIOR.md` — minimal factual multi-label checklist behavior, not an immutable taxonomy.
4. `REFERENCE_QUERIES.md` — realistic questions that the client and agent CLI must make easy to answer. Illustrative interaction examples, not prescribed command syntax.
5. `OBSERVED_SOURCES.md` — factual observations from the supplied local inventory/trace. Source examples, not a mandated adapter design.

## Source evidence to provide alongside this package

- `evidence/CODEX_LOCAL_DATA_INVENTORY.md` — real local formats and fields observed November 11, 2026.
- `evidence/codex-rollout-trace-test.tar.gz` — controlled capture of optional detailed tracing. Contains raw runtime content; keep private.

These evidence files establish **what was seen**, not guarantees of future formats or a requirement to use a particular internal data source. The application must handle the installed environment as found. **The full archive is private:** never post the trace or inventory publicly.

## Scope

**Build v1:** durable passive ingestion; truthful request-level token/accounting and Plus-window display; project/worktree/session/turn organization; complete searchable digest history and source references; model/effort comparisons with observed test results; rolling usage monitoring; a bounded hierarchical agent CLI; a professional standalone native-capable desktop client; shared expandable analytics.

**Later without redesign:** deeper per-source context attribution, additional metric families and classifiers, richer comparisons and visualizations. Optional trace instrumentation must not be a condition for core functionality.

**Not part of the product:** autonomous agent control, LLM-powered interpretation, automatic configuration modifications, approvals/security changes, mandatory additional model turns, enterprise observability/billing, or guessed productivity/quality scores.

The previous package's `SCHEMA.sql` and `TAG_REGISTRY.json` were intentionally removed: database design and the tag representation are engineering choices, while tagging *behavior* is specified.

Success is **working software** matching the behavior in `FUNCTIONAL_SPEC.md`, not a particular technology stack or a set of design diagrams.
