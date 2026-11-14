# Representative questions and required interaction behavior

These are **user questions**, not mandatory CLI commands or hardcoded queries. The desktop and agent interface should make them answerable from the same data, with consistent filtering and totals. An agent should be able to discover the needed operation through a clear command hierarchy/help instead of reading a manual or constructing database queries.

1. "Show me all work done on [PROJECT] in the last month, including every digest, session and full transcript reference."
2. "Why did Codex consume so many tokens on [PROJECT] yesterday? Break it down by [MODEL], [EFFORT], sessions and major observed activities."
3. "Compare [MODEL A] at [EFFORT A] against [MODEL B] at [EFFORT B] for similar [PROJECT] work: tokens, requests, elapsed/active time, test results and retries."
4. "Show live token and request rates across all sessions over the last minute, hour and day."
5. "Show observed [PLUS USAGE WINDOW] utilization and reset times alongside the sessions active in that period."
6. "Which agents <created>, <modified>, <moved> or <deleted> files in [DIRECTORY], even if their sessions started elsewhere?"
7. "What were the actual <internet searches> and <opened pages> during [SESSION]?"
8. "Find every session that <invoked> [PLUGIN] and show the affected turns and tool outcomes."
9. "Find all turns that <added an API endpoint> and <added test cases>, and show their digests and source files."
10. "Which sessions <encountered quota limits> or <awaited user confirmation>, and when?"
11. "What was the chronology of <file changes> across all subagents in [REPO] yesterday?"
12. "Find repeated <file reads> or <searches> of unchanged sources in [SESSION], with available context-consumption measurements."
13. "Show the period between the first <failed test> and later <successful test run> for [TASK], with recorded edits and commands."
14. "List every prior investigation of [ERROR], with exact source record references and later work related to it."
15. "What did [SESSION] actually do before <compaction>, and what was retrieved afterward?"
16. "Which sessions <wrote documentation>, <modified configuration> and <ran tests> in the same turn?"
17. "Which projects have the highest tokens per recorded successful verification over the selected period, and how many observations support each result?"
18. "Show all work associated with [ISSUE/PLAN] across multiple sessions, worktrees and subagents."
19. "What changed in token use and verification outcomes after [CONFIGURATION CHANGE] for comparable work?"
20. "Open the original commands, outputs and transcript passages behind this dashboard point or CLI result, without dumping the whole session."

## Shared interface behavior

- **Browse → filter → compare → drill down.** Project, time, model, effort, agent, session, worktree, affected path, action/outcome and multi-label tags can be combined.
- **GUI:** Every chart/summary can reveal its underlying matching work, counts and full-source references; a selected analytical view can be reproduced or exported for agent use.
- **CLI:** Commands are discoverable and strongly organized, with a concise human-readable or machine-readable summary, query ID, record counts, small initial row set, coverage information and location of the complete saved result. Large lists and transcript text are never printed by default. Results can be paged or narrowed, including via returned IDs.
- **Numbers:** Same query scope gives the same calculated result in GUI and CLI. Window definitions, units and attribution rules are visible; incomplete sources are represented rather than zero-filled.
- **Extensibility:** A new metric or grouping over existing data becomes available in both interfaces without redoing collection. No specific metric registry format or visualization library is required.
