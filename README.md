# Token audit: what eight LLM agents and frameworks actually pay per token

![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)
![Runs logged: 409](https://img.shields.io/badge/runs%20logged-409-informational)
![Model: Claude Sonnet 5.5 and Haiku 5.5](https://img.shields.io/badge/models-Claude%20Sonnet%205.5%20%C2%B7%20Haiku%205.5-informational)

I ran eight open-source agents and agent frameworks on the same coding tasks through a logging
proxy, measured where the API cost went, applied fixes and reran. Every figure below comes from a
logged run in this repository.

**Seven of the eight read 0% to 41% of their prompt tokens from cache with default settings. Fixing
or switching on prompt caching cut the API cost of the same runs by 41% to 66%. Only OpenHands
cached well without being told to.**

[Article](ARTICLE.md) · [Full summary](reports/SUMMARY.md) · [Per-run data](reports/) · [Raw logs](logs/)

![Cache hit rate with default settings and with caching fixed, for eight agents and frameworks](reports/hit_rate.png)

## Results

All rows are Claude Sonnet 5.5, three tasks × 3 repeats, the same 9 runs before and after.

| Agent or framework | Cache hit rate, defaults → fixed | Cost of 9 runs, defaults → fixed | What was wrong | Fix |
|---|---|---|---|---|
| smolagents (`474bb33`) | 0.0% → 80.0% | $1.5248 → $0.5591 (**−63.3%**) | Sends no cache markers | One LiteLLM option in the caller |
| Cline (`cbc7d14`) | 41.3% → 74.7% | $0.9198 → $0.5409 (**−41.2%**) | Cache marker stays on the first user message during a tool loop | Upstream PR [#15340](https://github.com/cline/cline/pull/15340) (not my code) |
| agno 3.2.1 | 0.0% → 89.4% | $1.7617 → $0.7402 (**−58.0%**) | Off by default, and its own options do not cover the conversation | One extra request option |
| Pydantic AI 2.77.0 | 0.0% → 85.2% | $1.9710 → $0.7825 (**−60.3%**) | Off by default | Its documented caching setting |
| LangChain 1.5.2 | 0.0% → 81.7% | $1.9449 → $0.7859 (**−59.6%**) | Off by default | Its documented caching middleware |
| OpenAI Agents SDK 0.26.0 | 0.0% → 84.2% | $2.9433 → $0.9907 (**−66.3%**) | Off by default (via LiteLLM) | One LiteLLM option |
| Strands 1.68.0 | 0.0% → 80.9% | $2.0987 → $0.7801 (**−62.8%**) | Off by default | Its documented caching setting |
| OpenHands (`1ab436f`) | 80.7% on Haiku 5.5 | – | Nothing found | – |

All 126 Sonnet runs behind this table passed their task check.

![API cost of the same 9 runs with default settings and with caching fixed](reports/cost.png)

### Three different kinds of finding

- **A fault in the agent (Cline).** Caching is on, but the marker never moves forward, so most of each prompt is re-sent at full price. This was already reported upstream; I measured the open fix.
- **A gap (smolagents, agno).** smolagents sends no markers at all. agno has caching options, but they cover only the system prompt and tools, never the conversation, which is the part that grows.
- **A default (Pydantic AI, LangChain, OpenAI Agents SDK, Strands).** Nothing is broken. Each documents how to turn caching on, but none does so by default, so an agent built from the quick-start pays full price for every repeated token. For these four I wrote the same minimal one-tool agent in each framework; see [reports/screen.md](reports/screen.md).

## Why this matters

An agent re-sends its whole conversation on every step. With Anthropic prompt caching, a repeated
prefix is billed at one tenth of the normal input price. Without it, a 20-step task pays full price
for the first message 20 times. The single number that shows which case you are in:

```
cache hit rate = cache_read / (input + cache_write + cache_read)
```

In these measurements, agents with working caching scored between 75% and 94% over a run.

## The Cline fault is long-standing

The same tasks run against 11 published Cline releases and 10 OpenHands releases:

![Cache hit rate and cost per run by release](reports/history.png)

- **Cline:** between 20.0% and 40.1% in every release from June to November 2026.
- **OpenHands:** between 91.5% and 94.0% on a model it recognises. It sent no cache markers for Haiku 5.5 until release 1.39.1; current code handles unrecognised Claude models.

Numbers: [reports/history.csv](reports/history.csv).

## Existing tools did not flag it

I replayed the logged requests through Anthropic's cache diagnostics and ran two agent sessions under
Arize Phoenix. Neither flagged missing caching or a cache marker placed too early. For the
diagnostics this is documented scope, not a defect: they compare request structure up to the last
marker. promptfoo was tried on a single prompt only, not on an agent. Details:
[reports/competitors/hands_on_tests.md](reports/competitors/hands_on_tests.md).

## Reported upstream

| Project | What I posted |
|---|---|
| smolagents | Measurements on the existing issue: [huggingface/smolagents#1419](https://github.com/huggingface/smolagents/issues/1419#issuecomment-7212344700) |
| Cline | Measurements on the existing issue and the open fix: [cline/cline#15167](https://github.com/cline/cline/issues/15167#issuecomment-7212345089), [#15340](https://github.com/cline/cline/pull/15340#issuecomment-7217777215) |
| agno | New issue: [agno-agi/agno#12001](https://github.com/agno-agi/agno/issues/12001) |
| OpenHands | Release-history data: [OpenHands/software-agent-sdk#7172](https://github.com/OpenHands/software-agent-sdk/issues/7172) |
| Arize Phoenix | Feature request for a cache hit rate view: [Arize-ai/phoenix#18291](https://github.com/Arize-ai/phoenix/issues/18291) |

Nothing has been merged as a result of these yet.

## Limits

- Three small tasks on one small Python repository ([humanize](https://github.com/python-humanize/humanize)), 3 repeats each. A scout on longer tasks found nothing new.
- Costs are logged token counts multiplied by Anthropic list prices ([proxy/prices.json](proxy/prices.json)), not billed amounts.
- The four framework agents are minimal ones I wrote with a single tool, so absolute costs will differ in a real application.
- OpenHands was not run on Sonnet. Sessions of hundreds of calls were not tested. Only Anthropic models were tested.
- The full list is in [reports/SUMMARY.md](reports/SUMMARY.md).

## How it works

```mermaid
flowchart LR
    A[Agent under test] -->|every API call| P[Local LiteLLM proxy]
    P -->|real API key| C[Anthropic API]
    P --> L[audit_logger.py]
    L --> J[calls.jsonl: tokens and cost per call]
    L --> R[requests/: full request bodies]
    L --> S[spend cap: refuses calls over budget]
```

Each agent talks to a local [LiteLLM](https://github.com/BerriAI/litellm) proxy instead of Anthropic.
[proxy/audit_logger.py](proxy/audit_logger.py) records the token usage and request body of every call,
prices it, and refuses new calls once a spend cap is reached. The agent never sees the real API key.
The whole study cost $26.05 in logged API spend.

| Path | What it holds |
|---|---|
| `scripts/tasks.py` | The tasks, the injected bugs and the pass/fail check for each task |
| `scripts/run.py` | Runs one agent on one task and writes `result.json` |
| `scripts/batch.py`, `scripts/history.py` | Run a set of tasks, or a series of published releases |
| `scripts/summarize.py`, `scripts/compare.py`, `scripts/screen_table.py`, `scripts/history_table.py` | Turn logs into tables |
| `scripts/overview_chart.py`, `scripts/history_chart.py` | Draw the charts on this page from those tables |
| `agents/` | The small wrappers that start smolagents, OpenHands, agno and the four framework agents |
| `logs/<agent>/<label>/<task>-r<n>/` | `calls.jsonl` (one line per API call), `requests/` (request bodies), `agent.out`, `result.json` |
| `reports/` | The summary, one page per agent, and per-run CSVs that name their log folders |
| `drafts/` | Comments posted upstream and the diffs that were tested |

## Running it yourself

This was run on Windows 11 with Python 3.13 and Node 24. The setup is not packaged, so expect to
adapt paths. In outline:

1. Copy `.env.example` to `.env` and add an Anthropic API key and a spend cap.
2. Create `.venv` with `litellm[proxy]` 1.111.0, and one environment per agent (`.venv-smol`, `.venv-oh`) plus `.venv-task` with `pytest` and `freezegun`.
3. Clone the agents into `repos/` at the commits above, and humanize (`a950045`) and click (`08b803c`) into `repos/_fixture/`.
4. `python scripts/batch.py baseline 3` runs the three tasks three times for each agent.
5. `python scripts/summarize.py baseline` writes the per-run table.

## Notes on the logs

- The Windows account name in file paths was replaced with `user` after the runs. Nothing else in the logs was edited.
- Request bodies contain the agents' own system prompts and tool definitions, which belong to their projects.

## Credits

AI tools (Claude) helped run the measurements and write the code and reports. Code in this
repository is under the MIT licence; see [LICENSE](LICENSE).
