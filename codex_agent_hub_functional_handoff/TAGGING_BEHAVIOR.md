# Multi-label tagging — behavioral requirements

## Principle

**A turn is described by all concrete actions and outcomes that actually occurred, not by a single chosen task type.** The action record already present in Codex is the primary source of tags and counts. The agent's existing factual whole-turn digest adds only information that cannot be read reliably from those records.

No machine-observable field should be retyped by the agent. In particular, do not manually tag the model, reasoning effort, token amounts, session/turn ID, timestamp, project root, worktree path, file path, tool/plugin name, command invocation, test exit code, compaction event, quota event or subagent creation where already recorded.

## Automatic classification

Derive events and attributes programmatically when records establish them: file read/search/create/modify/move/delete; tool and plugin invocation; internet search/open; command/test/build execution and results; Git actions; guardian/approval events; quota-limit observations; compaction; context/tool-output details; subagent activity; affected paths versus the session's starting directory.

Classification may expose named event tags for convenient filtering, but the underlying event remains available with its count, timestamp, operands and outcome. An activity's appearance in a session does not prove it was the session's purpose or outcome.

## Agent checklist

At the same time it writes the **existing** factual digest, the agent scans a short checklist of **literal, binary predicates** that are difficult to establish solely from the operational record. Select every applicable predicate and none that did not occur. Do not pick a primary category, rank importance, infer intent, or explain the selections. A predicate must have a concrete, reproducible inclusion rule and should take no more than a quick examination of the completed turn to decide. Missing/ambiguous evidence means do not assert it.

**Illustrative checklist candidates, subject to removing any that the runtime can classify unambiguously:**

- Wrote or revised a requirements document.
- Wrote or revised a technical specification or implementation plan.
- Documented research findings beyond merely performing searches.
- Recorded a concrete architectural decision.
- Reproduced a particular reported bug with an observed failing case.
- Documented a specific cause for an observed bug.
- Applied a change intended to correct a previously identified defect (does not claim it succeeded).
- Added a callable API endpoint or changed an existing API contract.
- Changed database schema, or actually executed a data migration.
- Added or modified test cases (distinct from running existing tests).
- Added a usable UI interaction/screen or CLI command.
- Created or revised user/developer documentation.
- Created an automation or connected an external service.
- Executed a deployment or ran a newly created prototype.
- Ended with a specific unresolved user decision required.
- Ended blocked by an unavailable external dependency.

These are examples of **predicates**, not a required list of tag IDs or a fixed schema. Only use labels whose rule can be made unequivocal. The implementer can refine the vocabulary based on verified automatic coverage; do not expand it simply to maximize tag count.

## Preservation and evolution

- Multiple labels may apply to the same turn, including events that began as failures and ended successfully. Keep underlying event sequence; do not collapse it to one outcome.
- A checklist applies to the whole completed turn and accompanies the existing 1–3 sentence audit digest. No second reporting action or model request.
- Preserve worktree/session/turn ownership, same-turn update behavior, atomic audit writes and the existing three-recent-turn view. The hub must retain **older digests** before that view rotates.
- Record which checklist vocabulary was in force when each digest was tagged. An older untagged turn must not be treated as an affirmative negative. Later vocabulary additions must not silently rewrite what an agent explicitly asserted.
- All tags remain searchable alongside automatically classified events, associated affected paths, task/plan references when available, and the original source records.
- Do not introduce a subjective quality score or assume a tag such as 'bug reproduced' proves a later fix worked.

**Acceptance example:** A turn that planned an endpoint, added its files, performed web searches, ran tests that first failed and later passed, and documented the result should be searchable through all those independently observed activities and any checklist predicates that genuinely cannot be derived, without assigning it one overarching 'feature' or 'research' category.
