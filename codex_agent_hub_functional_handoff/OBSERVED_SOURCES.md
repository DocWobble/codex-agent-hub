# Existing local data — supporting observations (not design mandates)

The supplied `CODEX_LOCAL_DATA_INVENTORY.md` is the authoritative observed-field inventory; `codex-rollout-trace-test.tar.gz` is the detailed-trace example. Consult the original evidence rather than relying solely on these notes.

- Codex rollout histories were observed as dated `.jsonl` files with some compressed `.jsonl.zst` records. They include structured session/turn events, model settings, response-associated token usage, commands, tool outputs, agent relationships, compaction and quota snapshots.
- Some Codex SQLite files contain thread/project relationships, event projections, guardian information and source offsets. Records in those databases can describe the **same underlying activity** already present in rollouts; the hub must not sum them as separate usage.
- The supplied inventory documents explicit response IDs, turn IDs, root/parent thread relationships, effective model/effort settings, event timestamps and usage fields. Models/settings can change during a session.
- `AUDIT_LOG.md` records factual completed-turn digests grouped by worktree and session. The current writer retains three recent completed turns per session/worktree, with atomic replacement, session ownership and idempotent turn updates. Capture old digest entries before that view rotates.
- Stage 2 command-output receipts contain raw/filtered outputs, duration and exit status; they do not universally contain a proven join key to the Codex turn or session.
- A controlled optional rollout-trace capture demonstrated model-visible conversation items and inference-request membership. It enables potential attribution of content appearances to tool results, but its raw data is sensitive and optional recording may affect session startup.
- The inventory did **not** establish a complete universal test-result schema, full file-read/version ledger, dedicated per-request generation duration, exact Plus quota debit per request, or general-purpose task tags. It also did not establish exact token billing per file.

All observed paths and schemas are from one local installation and date. **Codex selects** how to discover, read, correlate, preserve and index them. The required product behavior is accuracy, completeness for known available data, incremental freshness, useful retrieval, and independence from its own storage/tool choices.
