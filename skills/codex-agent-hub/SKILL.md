---
name: codex-agent-hub
description: Use Codex Agent Hub to query history and usage, collect per-turn Audit Log digests, and apply the factual tagging guide. This program skill includes the audit rules for agents using its CLI, collector or desktop.
---

# Codex Agent Hub

Use the installed `codex-hub` CLI and its shared local archive. On this host, first follow the current canonical `/home/director/AGENTS.md` and its audit workflow; loading this skill does not replace the required whole-turn record.

## Browse and inspect

- Start with `codex-hub --help` and `codex-hub health` when freshness or coverage matters.
- Use `projects list`, `sessions list`, `digests list`, `events list`, `models list`, or `search query`. Combine project, affected path, session/turn, model/effort, time and factual-tag filters. `--project` and recorded `--path` are distinct scopes.
- Keep initial results bounded. Use the returned query ID with `results ID --offset N` or `results ID --refine '{"effort":"low"}'`. Use `record EVENT_ID` to inspect preserved original data and source references instead of reading whole transcripts. A `.zst` byte offset refers to decompressed JSONL.
- Compare equivalent scopes and effective model/effort, retaining sample sizes and accounting coverage. Legacy observations, unknown settings and missing results are not zero. Direct verification-command exits are not test-case counts or quality scores; compound outcomes stay unknown. Token/cache use does not establish ChatGPT Plus quota debits.

## Complete the existing audit record with factual tags

Before writing the required whole-turn digest, read [the tagging guide](references/tagging.md). Review every predicate and append a repeated `--fact ID` for each that actually applies to your own observed work. Select none when none applies; uncertainty does not justify a tag. Multiple tags may apply. Do not invent a primary task category or manually re-enter machine-derived model, effort, tokens, tools or paths.

Use the **same** existing audit writer `record` command, actual worktree/session/turn IDs and established mnemonic. Write the factual digest once; add its applicable tags to that command. Never create a separate reporting turn, model request, second digest or alternate writer. Do not claim another agent's actions. Keep same-turn correction, authorship and three-entry retention rules intact.

`codex-hub checklist` exposes the installed vocabulary and `digests list --tag docs_written,tests_changed` finds records asserting both predicates. A missing tag on legacy or uncertain work is unknown, not a confirmed negative. Tagging remains available through the installed audit writer while the collector or GUI is stopped. If the CLI is unavailable, use the bundled guide and existing writer; do not make Codex depend on a running monitor. If that writer lacks `--fact`, preserve the required untagged record and report the integration gap instead of claiming tags were stored.

## Operate within the requested scope

`codex-hub gui` opens/reuses one main window. Closing it does not stop collection. Use the user's systemd service for explicitly requested collector operations; pause collection before `reclassify` and resume it afterward. Keep raw history, private exports and databases local unless sharing is explicitly requested. This skill does not authorize changes to canonical policy, guardian/security behavior, approvals, tracing, or unrelated services.
