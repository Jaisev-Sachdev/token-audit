# Token audit: what three open-source coding agents actually pay per token

I ran three open-source agents (smolagents, Cline and OpenHands) on the same coding tasks through a
logging proxy, measured where the API cost went, applied fixes and reran. Every figure below comes
from a logged run in this repository.

**On Claude Sonnet 5.5, fixing prompt caching cut API cost by 63% for smolagents and 41% for Cline
on the same 9 runs. OpenHands had nothing to fix.** Article: [ARTICLE.md](ARTICLE.md). Full write-up: [reports/SUMMARY.md](reports/SUMMARY.md).

## Findings

| Agent | Problem | Cost of 9 runs on Sonnet 5.5, before → after | Fix |
|---|---|---|---|
| smolagents (`474bb33`) | Sends no cache markers, so every prompt token is billed at full price on every call | $1.5248 → $0.5591 (−63.3%) | One LiteLLM option in the caller, no change to smolagents |
| Cline (`cbc7d14`) | The cache marker stays on the first user message during a tool loop, so later turns are re-sent uncached | $0.9198 → $0.5409 (−41.2%) | Upstream PR [cline/cline#15340](https://github.com/cline/cline/pull/15340) (not my code) |
| agno (3.2.1) | Caching is off by default, and its own caching options do not cover the conversation history | $1.7617 → $0.7402 (−58.0%) | One extra model option in the caller, no change to agno |
| OpenHands (`1ab436f`) | None found | – | – |

A fourth agent, agno, was measured afterwards on the same tasks; details in [reports/agno.md](reports/agno.md).

The smolagents and Cline problems were already reported upstream. I added measurements to the existing issues:
[huggingface/smolagents#1419](https://github.com/huggingface/smolagents/issues/1419#issuecomment-7212344700) and
[cline/cline#15167](https://github.com/cline/cline/issues/15167#issuecomment-7212345089).

### Four agent frameworks all ship with caching off

I then built the same minimal agent in four frameworks and ran the same tasks on Sonnet 5.5:

| Framework | Cache hit rate, defaults | Cache hit rate, caching option on | Cost of 9 runs, defaults → option on |
|---|---|---|---|
| Pydantic AI 2.77.0 | 0.0% | 85.2% | $1.9710 → $0.7825 (−60.3%) |
| LangChain 1.5.2 | 0.0% | 81.7% | $1.9449 → $0.7859 (−59.6%) |
| OpenAI Agents SDK 0.26.0 (via LiteLLM) | 0.0% | 84.2% | $2.9433 → $0.9907 (−66.3%) |
| Strands 1.68.0 | 0.0% | 80.9% | $2.0987 → $0.7801 (−62.8%) |

All 72 Sonnet runs passed. Nothing is broken here: each framework documents the option, but none
turns it on by default. Of the eight agents and frameworks measured, only OpenHands cached well
without being told to. Details and limits: [reports/screen.md](reports/screen.md).

### The problem is long-standing in Cline

The same tasks run against 11 published Cline releases and 10 OpenHands releases:

![Cache hit rate and cost per run by release](reports/history.png)

Cline's cache hit rate was between 20.0% and 40.1% in every release from June to November 2026.
OpenHands stayed between 91.5% and 94.0% on a model it recognises, but sent no cache markers at all
for Haiku 5.5 until release 1.39.1. Numbers: [reports/history.csv](reports/history.csv).

### Existing tools did not flag either problem

I replayed the logged requests through Anthropic's cache diagnostics and ran two agent sessions under
Arize Phoenix. Neither flagged missing caching or a cache marker placed too early. promptfoo was
tried on a single prompt only, not on an agent. Details and limits of these tests: [reports/competitors/hands_on_tests.md](reports/competitors/hands_on_tests.md).

## Limits

- Three small tasks on one small Python repository ([humanize](https://github.com/python-humanize/humanize)), 3 repeats each. A scout on longer tasks found nothing new.
- Costs are logged token counts multiplied by Anthropic list prices ([proxy/prices.json](proxy/prices.json)), not billed amounts.
- Sessions of hundreds of calls were not tested.
- The full list is in [reports/SUMMARY.md](reports/SUMMARY.md).

## How it works

Each agent talks to a local [LiteLLM](https://github.com/BerriAI/litellm) proxy instead of Anthropic.
[proxy/audit_logger.py](proxy/audit_logger.py) records the token usage and request body of every call,
prices it, and refuses new calls once a spend cap is reached. The agent never sees the real API key.

| Path | What it holds |
|---|---|
| `scripts/tasks.py` | The tasks, the injected bugs and the pass/fail check for each task |
| `scripts/run.py` | Runs one agent on one task and writes `result.json` |
| `scripts/batch.py`, `scripts/history.py` | Run a set of tasks, or a series of published releases |
| `scripts/summarize.py`, `scripts/compare.py`, `scripts/history_table.py`, `scripts/history_chart.py` | Turn logs into the tables and the chart |
| `agents/` | The small wrappers that start smolagents and OpenHands |
| `logs/<agent>/<label>/<task>-r<n>/` | `calls.jsonl` (one line per API call), `requests/` (request bodies), `agent.out`, `result.json` |
| `reports/` | The summary, one page per agent, and per-run CSVs that name their log folders |
| `drafts/` | The two comments posted upstream and the diff of the Cline PR that was tested |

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
