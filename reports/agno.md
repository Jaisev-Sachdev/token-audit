# Token waste report: agno

Tested agno 3.2.1 from PyPI (27 Nov 2026) with anthropic 2.14.0: an `Agent` with the `Claude` model
class and agno's own `ShellTools` and `FileTools`. Runner: `agents/run_agno.py`.

## Finding

**By default agno sends no Anthropic cache markers, and its own caching options do not cover the
conversation, so in a tool loop the growing history is billed at full price on every call.**
Across 18 baseline runs (9 on Haiku 5.5, 9 on Sonnet 5.5) there were 0 cache writes and 0 cache reads.

- **Mechanism:** `cache_system_prompt` and `cache_tools` both default to `False`. When switched on they mark the system prompt and the last tool definition only. Nothing marks the messages, which is the part that grows with every step.
- **Where:** `libs/agno/agno/models/anthropic/claude.py`, lines 142–144 (the defaults) and 610–613 (`_apply_cache_tools`); system-prompt marking is in `libs/agno/agno/utils/models/claude.py`. Line numbers are the same in the installed 3.2.1 package and on the main branch on 27 Nov 2026.
- **Example:** with both options on, every call in one run read the same 1,760 cached tokens while uncached input grew from 582 to 1,032 to 1,369 tokens on calls 2 to 4 (`logs/agno/cache-flags/t1_bugfix-r1/calls.jsonl`).

## Fix measured

No change to agno. The `Claude` class forwards `request_params` to the Anthropic request, and a
top-level `cache_control` turns on Anthropic's automatic caching, which moves the cached prefix
forward on every call:

```python
model = Claude(
    id="claude-sonnet-5-5",
    cache_system_prompt=True,
    cache_tools=True,
    request_params={"cache_control": {"type": "ephemeral"}},
)
```

With it, uncached input was 2 to 4 tokens per call (`logs/agno/cache-auto/t1_bugfix-r1/calls.jsonl`).

## Before and after (9 runs per row: 3 tasks × 3 repeats)

| Model | Setup | Passed | Cache hit rate | Cost of 9 runs | Price per million prompt tokens |
|---|---|---|---|---|---|
| Sonnet 5.5 | Defaults | 9 of 9 | 0.0% | $1.7617 | $2.0000 |
| Sonnet 5.5 | Options + automatic caching | 9 of 9 | 89.4% | $0.7402 (−58.0%) | $0.3545 |
| Haiku 5.5 | Defaults | 9 of 9 | 0.0% | $0.1567 | $0.1000 |
| Haiku 5.5 | agno's two options only | 8 of 9 | 13.3% | $0.1783 (+13.7%) | $0.0880 |
| Haiku 5.5 | Options + automatic caching | 9 of 9 | 87.8% | $0.0707 (−54.9%) | $0.0240 |

Median cost per run on Sonnet 5.5 (min–max in brackets, 3 runs each):

| Task | Defaults | With the fix | Change |
|---|---|---|---|
| bug fix | $0.1087 (0.0766–0.1565) | $0.0891 (0.0458–0.1044) | −18.0% |
| feature | $0.2360 (0.1869–0.3516) | $0.1012 (0.0736–0.1052) | −57.1% |
| explain | $0.2153 (0.1737–0.2563) | $0.0698 (0.0647–0.0865) | −67.6% |

## Caveats

- **Step counts vary a lot between runs** (6 to 24 calls), and total cost follows them. The fixed Sonnet runs made 118 calls against 96 for the baseline and were still 58% cheaper. The price per million prompt tokens does not depend on step count and is the safer number.
- **Sonnet bug-fix task:** the before and after ranges overlap, so that −18.0% is not a reliable saving on its own.
- **agno's two options alone cost 13.7% more on Haiku.** That is step-count variation (one run took 24 calls), not an effect of the options; their effect is the small drop in price per million tokens.
- **One run failed its task check** (`logs/agno/cache-flags/t3_explain-r3`): the agent said it would write the notes file and stopped without writing it.
- The automatic-caching setup was not tested without agno's two options, so their separate contribution in that setup is unknown.
- Same three short tasks as the other agents. Only the `Claude` model class was tested.

## Upstream status (27 Nov 2026)

- I searched agno's issues for prompt caching, `cache_control` on messages, conversation history caching and `cache_system_prompt`. I found issues about the system prompt and tools (#9094, #8405, closed #6280 and #5405) and none about caching the conversation.
- `CONTRIBUTING.md`: a PR must link an issue that a maintainer has labelled `ready`; PRs made entirely by an AI tool must say so.
- So the first step is an issue. Draft: `drafts/agno-issue.md`.

## Logs

`logs/agno/{baseline,cache-flags,cache-auto,baseline-sonnet,cache-auto-sonnet}/`, summarised in the
matching `reports/*_runs.csv`. One earlier trial run is in `logs/agno/pilot/`.
