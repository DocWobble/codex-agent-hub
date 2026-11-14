# Factual digest tagging — vocabulary 1

This checklist accompanies the existing one-to-three-sentence whole-turn audit digest. Review it at the same time you write that record. Add `--fact ID` once for **every** applicable predicate; overlapping tags are allowed. Select none if no predicate is established. Missing or ambiguous evidence means no assertion, never a negative grade.

| Tag ID | Select when your own completed turn established this fact |
|---|---|
| `requirements_written` | Wrote or revised a requirements document, rather than merely reading or restating the user's request. |
| `plan_written` | Wrote or revised a technical specification or implementation plan; do not claim its proposed implementation was performed. |
| `research_documented` | Documented research findings beyond simply executing searches or opening sources. |
| `cause_documented` | Documented a specific cause supported by an observed bug; an unconfirmed hypothesis does not qualify. |
| `api_changed` | Added a callable API endpoint or changed an API contract, rather than merely calling an existing API. |
| `tests_changed` | Added or modified test cases, rather than only running tests or reading a test file. |
| `docs_written` | Created or revised user/developer documentation. The routine audit digest, tags and ordinary status replies alone do not qualify. |
| `external_blocker` | Ended blocked by a required unavailable external dependency with the unavailability observed; optional unfinished work does not qualify. |

For a turn that both modified tests and revised the user guide, append `--fact tests_changed --fact docs_written` to the **same** `record` command. A test run without test edits does not receive `tests_changed`. Merely reading `tests/test_api.py` receives neither test-edit nor documentation tags. If none applies, omit all `--fact` options and still write the ordinary required digest.

Do not manually tag model, reasoning effort, token totals, project paths, tool invocations or recorded exit codes. The collector derives operational activity from machine records; semantic checklist assertions supplement that evidence. There is no single task type, quality score, extra summary, additional model call or reporting turn.

Use actual session/turn/worktree identities and the existing mnemonic. Record only your actions and observations; an architectural plan is not implementation, another agent's work is not yours, and a tag does not independently verify a summary. Rewriting a same-turn digest updates that factual record; it must not create a second completed turn. Keep the writer's ownership checks, atomic save and three-entry rolling view.

On this installation the writer is `/home/director/.codex/hooks/audit_log.py`. `codex-hub checklist` lists installed IDs; `/home/director/.codex/AUDIT_WORKFLOW.md` governs the local writer and retention rules. The Hub archives accepted post-save records and vocabulary-versioned tags. Older untagged records stay unknown and must not be retroactively assigned agent assertions.
