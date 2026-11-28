# Token waste audit: combined summary

Measured 26–27 Nov 2026 on three open-source agents: smolagents, Cline and OpenHands.

**I measured 3 agents. On Sonnet 5.5, fixing prompt caching removed 63% of the API cost for
smolagents and 41% for Cline on the same 9 runs; OpenHands had nothing to fix. The median
across the three is 41%. The only cause found was prompt caching that is missing or stops
advancing. Both problems were already reported upstream.**

## Findings table

| Agent | Issue | Uncached prompt tokens per run, before → after | Cost saved (9 runs, Sonnet 5.5) | Cost saved (9 runs, Haiku 5.5) | Fix size |
|---|---|---|---|---|---|
| smolagents | Sends no cache markers, so every prompt token is billed at full price on every call | 63,942 → 25 | 63.3% ($1.5248 → $0.5591) | 46.0% ($0.0965 → $0.0521) | 0 lines in smolagents; 4 lines in the caller (one LiteLLM option) |
| Cline | Cache marker stays on the first user message during a tool loop, so later turns are re-sent uncached | 30,731 → 13 | 41.2% ($0.9198 → $0.5409) | 63.3% ($0.0992 → $0.0364) | Upstream PR #15340: 15 lines added, 8 removed, 4 files (not my code) |
| OpenHands | None found | 16 (baseline, Haiku only) | – | – | – |

"Uncached prompt tokens per run" is the Sonnet 5.5 figure: total uncached input over 9 runs divided by 9.
Caching does not reduce how many tokens are sent. It changes what they cost, so cost is the headline.

## Price actually paid per million prompt tokens

This is input-side cost divided by prompt tokens, summed over the 9 runs. It does not depend on
how many steps a run took, so it isolates the caching effect better than total cost does.

| Agent | Model | Before | After | Change | List price, uncached |
|---|---|---|---|---|---|
| smolagents | Sonnet 5.5 | $2.000 | $0.579 | −71% | $2.00 |
| Cline | Sonnet 5.5 | $1.257 | $0.707 | −44% | $2.00 |
| smolagents | Haiku 5.5 | $0.1000 | $0.0274 | −73% | $0.10 |
| Cline | Haiku 5.5 | $0.0796 | $0.0412 | −48% | $0.10 |
| OpenHands | Haiku 5.5 | $0.0321 | – | – | $0.10 |

## Method

- Three tasks on humanize pinned at commit `a950045`: fix an injected bug, add a small feature, write an explanation. Defined in `scripts/tasks.py`.
- Every run goes through a local LiteLLM proxy that logs each call's token usage and request body. 3 repeats per task, per agent, per version.
- Main study: 84 runs (3 pilot, 27 Haiku baseline, 18 Haiku with fixes, 36 Sonnet). All 84 passed their task check, no call failed and no run timed out. Logged spend: $3.94.
- Long-task scout: 9 more runs, described below. Total logged spend including the scout: $4.14.

## What was not found

No duplicate tool calls, no retries and no oversized tool outputs appeared in the 27 baseline
runs. These tasks are short (4 to 13 calls), so this says little about long sessions, where
those patterns are more likely.

## Long-task scout (27 Nov)

To look for waste beyond caching, I ran each agent once on three longer tasks on click (pinned at
`08b803c`): fix four injected bugs, write 20 new tests, and write an architecture trace. Haiku 5.5,
caching fixes on. Nine runs, $0.20. Logs: `logs/*/cache-kwarg-long/`, numbers in `reports/cache-kwarg-long_runs.csv`.

| Agent | Calls per run | Largest prompt in a run (tokens) | Cache hit rate | Passed |
|---|---|---|---|---|
| Cline | 9–15 | 43,687–55,664 | 83.5%–90.2% | 3 of 3 |
| OpenHands | 14–26 | 67,413–84,983 | 88.1%–94.4% | 3 of 3 |
| smolagents | 10–21 | 36,481–47,256 | 81.1%–86.8% | 2 of 3 |

**Nothing new was found.** One exact duplicate tool call in nine runs, no retry loops, and the largest
tool outputs (up to about 27,700 characters) were file reads and test output the tasks needed.
Repeated reads of the same file were different line ranges of a large file, not re-reads.

Two things that look like findings but are not:

- OpenHands' bug-hunt run hit the 20-minute cap. It had solved the task in 3 minutes; the rest was a network stall on this machine. Eight calls across four runs failed with a connection timeout to Anthropic between 14:25 and 14:54. They never connected, so they carried no tokens.
- smolagents failed the bug hunt. This was one run on Haiku, which says more about the model than the agent.

These sessions were still short (at most 26 calls and 85,000 prompt tokens). Sessions of hundreds of
calls, where context compaction and very large outputs come into play, remain untested.

## Release history (27 Nov)

To see whether these are recent regressions or long-standing, I ran the same three humanize tasks
against published releases of Cline (from npm) and OpenHands (from PyPI), with the model held fixed
within each series. Numbers: `reports/history.csv`, chart: `reports/history.png`, logs:
`logs/cline/hist-*`, `logs/openhands/hist-*` and `logs/openhands/h55-*`.

![Cache hit rate and cost per run by release](history.png)

| Series | Releases | Runs | Cache hit rate, lowest to highest | Cost per run, first → last release |
|---|---|---|---|---|
| Cline on Haiku 5.5 | 11 (3.0.18, 4 Jun → 3.0.76, 26 Nov) | 66, 62 passed | 20.0%–40.1% | $0.0252 → $0.0052 |
| OpenHands on Haiku 4.5 | 10 (1.29.3, 26 Jun → 1.64.1, 25 Nov) | 30, all passed | 91.5%–94.0% | $0.1486 → $0.1013 |
| OpenHands on Haiku 5.5, bug-fix task only | 10 (1.29.3 → 1.55.0) | 10, all passed | 0.0%–81.2% | $0.0088 → $0.0046 |

- **Cline's low hit rate is long-standing.** It was 20.0% in the earliest release tested and between 31.1% and 40.1% in the ten since.
- **OpenHands caches well in every release** on a model it recognises.
- **OpenHands sent no cache markers for Haiku 5.5 until late July.** The hit rate was 0.0% in 1.29.3 and 1.36.1 and 75.7% in 1.39.1 (30 Jul). This is one run per release. It does not reproduce on current code: at commit `cf8158b`, an `LLM` built with an unrecognised Claude model name reports prompt caching as active.
- **Cline's cost per run halved at 3.0.75** ($0.0137 in 3.0.74, $0.0052 in 3.0.75) with the hit rate unchanged. In the logged requests, 3.0.74 sends 27 tool definitions and a first prompt of 10,845 tokens; 3.0.75 sends 5 tools and 5,021 tokens (`logs/cline/hist-3.0.74/t1_bugfix-r1`, `logs/cline/hist-3.0.75/t1_bugfix-r1`).

Caveats for this section:

- The two agents ran on different models, so their costs are not comparable with each other. OpenHands ran on Haiku 4.5 because its older releases do not cache Haiku 5.5.
- Four Cline runs failed the task check, all on the explanation task in releases 3.0.18, 3.0.31 and 3.0.42: the agent said it would write the notes file and stopped without writing it. Those releases' costs include runs that ended early.
- Each OpenHands release was installed with dependencies limited to versions published up to three days after it (`scripts/history.py`). Cline releases were installed from npm without that limit.
- Haiku 4.5 cache prices use the general rule (write 1.25×, read 0.1× of input); see the note in `proxy/prices.json`.
- Logged spend for the release history: $5.51. That includes $1.10 for two trial runs of Cline on Haiku 4.5 (`logs/cline/h45-*`), which took 20 and 24 calls and are why the Cline series stayed on Haiku 5.5. Total logged spend for the whole project: $9.66 (`logs/spend.json`).

## A fourth agent: agno (27 Nov)

After the main study I screened 20 agent frameworks for how they handle Anthropic cache markers and
measured the one that stood out, agno 3.2.1, on the same three tasks. Full report: `reports/agno.md`.

| Model | Setup | Passed | Cache hit rate | Cost of 9 runs | Price per million prompt tokens |
|---|---|---|---|---|---|
| Sonnet 5.5 | Defaults | 9 of 9 | 0.0% | $1.7617 | $2.0000 |
| Sonnet 5.5 | agno's caching options + automatic caching | 9 of 9 | 89.4% | $0.7402 (−58.0%) | $0.3545 |
| Haiku 5.5 | Defaults | 9 of 9 | 0.0% | $0.1567 | $0.1000 |
| Haiku 5.5 | agno's caching options + automatic caching | 9 of 9 | 87.8% | $0.0707 (−54.9%) | $0.0240 |

agno's own options cache the system prompt and tool definitions only (13.3% hit rate on Haiku);
the conversation history is never marked. I found no existing upstream issue about this.
The headline figures at the top of this summary cover the original three agents only.

## Four agent frameworks (28 Nov)

The same minimal agent, with one shell tool, built in four frameworks and run on the same three
tasks. Sonnet 5.5, 9 runs per cell. Full report including Haiku 5.5 and failed runs: `reports/screen.md`.

| Framework | Cache hit rate, defaults | Cache hit rate, caching option on | Cost of 9 runs, defaults → option on |
|---|---|---|---|
| Pydantic AI 2.77.0 | 0.0% | 85.2% | $1.9710 → $0.7825 (−60.3%) |
| LangChain 1.5.2 | 0.0% | 81.7% | $1.9449 → $0.7859 (−59.6%) |
| OpenAI Agents SDK 0.26.0 (via LiteLLM) | 0.0% | 84.2% | $2.9433 → $0.9907 (−66.3%) |
| Strands 1.68.0 | 0.0% | 80.9% | $2.0987 → $0.7801 (−62.8%) |

All four had a 0.0% hit rate with defaults on both models. Each has a documented caching option,
so this is a default rather than a fault. Logged spend: $13.46. Total logged spend for the whole
project: $26.05 (`logs/spend.json`).

## Limits of these numbers

- Three small tasks on one small Python repo, 3 repeats each. Ranges are in the per-agent reports.
- Costs are logged token counts multiplied by Anthropic list prices (`proxy/prices.json`), not billed amounts.
- Runs of the same agent were back to back, so the first call of a run can read a cache entry written by the previous run. This slightly favours every version that caches, including both baselines that cache at all.
- Cline was run from source at commit `cbc7d14` with its direct Anthropic provider on Windows. Other providers were not tested.
- For Cline on Haiku, part of the 63% is run-to-run variation in step count (see `reports/cline.md`). The Sonnet figure and the per-million price are the safer numbers.
- OpenHands was not run on Sonnet.

## Where everything is

| What | Where |
|---|---|
| Per-run numbers | `reports/*_runs.csv` (each row names its log file) |
| Raw logs | `logs/<agent>/<label>/<task>-r<n>/calls.jsonl` and `requests/` |
| Per-agent reports | `reports/smolagents.md`, `reports/cline.md`, `reports/openhands.md`, `reports/agno.md`, `reports/screen.md` |
| Release history | `reports/history.csv`, `reports/history.png` |
| Hands-on tests of other tools | `reports/competitors/` |
| Comments posted upstream | `drafts/` |
| Scripts | `scripts/` (`run.py`, `batch.py`, `history.py`, `summarize.py`, `compare.py`, `history_table.py`, `history_chart.py`) |

AI tools (Claude) helped run the measurements and write this report.
