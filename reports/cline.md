# Token waste report: Cline

Tested at commit `cbc7d14` (26 Nov 2026), CLI run from source in headless mode, direct Anthropic provider.

## Finding

**During a tool loop, Cline's cache marker stays on the first user message, so everything after it is re-sent at full price on every call.**
Across the 9 Sonnet 5.5 baseline runs, 276,581 of 548,101 prompt tokens (50%) were uncached. On Haiku 5.5 it was 672,617 of 943,781 (71%).

- **Mechanism:** the code marks the last message whose role is `user`. In the AI SDK message format, tool results have role `tool`, so in a tool loop the "last user message" is always the original prompt. In all 54 calls of the Sonnet baseline the marker is on message 0 and nowhere else.
- **Where:** `sdk/packages/llms/src/providers/ai-sdk.ts` lines 422–431.
- **Example:** in the pilot run, calls 2, 3 and 4 sent 8,596, then 10,892, then 12,087 uncached input tokens while reading the same 4,998 cached tokens each time (`logs/cline/pilot/t1_bugfix-r1/calls.jsonl`).

## Fix measured

Upstream PR #15340, applied unchanged on local branch `audit/pr-15340` (15 lines added, 8 removed, 4 files).
It switches the Anthropic request to automatic caching, so the cached prefix advances each turn.
The diff is saved at `drafts/upstream/cline-pr-15340.diff`. This is not my code.

## Before and after (median cost per run, min–max in brackets, 3 runs each)

| Model | Task | Before | After | Change | Cache hit rate before → after |
|---|---|---|---|---|---|
| Sonnet 5.5 | bug fix | $0.0965 (0.0964–0.1280) | $0.0426 (0.0393–0.0438) | −55.9% | 32.9% → 72.7% |
| Sonnet 5.5 | feature | $0.0680 (0.0560–0.1100) | $0.0569 (0.0516–0.0612) | −16.4% | 50.7% → 74.4% |
| Sonnet 5.5 | explain | $0.1195 (0.1038–0.1417) | $0.0797 (0.0789–0.0870) | −33.3% | 44.7% → 74.5% |
| Haiku 5.5 | bug fix | $0.0048 (0.0048–0.0048) | $0.0033 (0.0024–0.0033) | −32.4% | 29.3% → 66.7% |
| Haiku 5.5 | feature | $0.0032 (0.0030–0.0033) | $0.0036 (0.0035–0.0040) | +11.4% | 47.9% → 77.2% |
| Haiku 5.5 | explain | $0.0329 (0.0091–0.0332) | $0.0055 (0.0053–0.0056) | −83.2% | 19.8% → 71.7% |

| Model | 9 runs before | 9 runs after | Change | Price per million prompt tokens |
|---|---|---|---|---|
| Sonnet 5.5 | $0.9198 | $0.5409 | −41.2% | $1.257 → $0.707 |
| Haiku 5.5 | $0.0992 | $0.0364 | −63.3% | $0.0796 → $0.0412 |

All 36 runs passed their task check.

## Caveats

- **Sonnet feature task:** the before and after ranges overlap, so that −16.4% is not a reliable saving.
- **Haiku feature task got 11.4% more expensive.** The fixed runs took 6 calls against 4, and cache writes cost 1.25× plain input, so on a very short task the fix can cost slightly more.
- **Haiku explain task is overstated.** Two of three baseline runs took 12 and 13 calls and the fixed runs took 4 to 6. The fix does not change step count, so much of the −83.2% is run-to-run variation. Use the Sonnet numbers and the per-million price.
- Only PR #15340 was tested. PR #15174, which fixes the same problem a different way, was not.
- The local branch is uncommitted: the repo's pre-commit hook needs gitleaks, which is not installed.

## Upstream status

- Open issues: #15167 (same mechanism) and #15307. Open fix PRs: #15174 and #15340.
- `CONTRIBUTING.md` says PRs without an approved issue may be closed, and asks reporters to search for duplicates first.
- A new issue or PR would be a duplicate. Draft comment with these measurements: `drafts/cline-issue-15167-comment.md`.

## Logs

`logs/cline/{baseline,pr15340,baseline-sonnet,pr15340-sonnet}/`, summarised in the matching `reports/*_runs.csv`.
