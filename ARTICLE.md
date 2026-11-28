# Two coding agents were paying full price for tokens they could have cached, and cache diagnostics are not built to catch it

I ran three open-source coding agents on the same tasks through a logging proxy and looked at
what each one actually paid per token. Two of them were overpaying by a wide margin, for one
reason: prompt caching that was missing or stuck. Fixing it cut the API bill by 63% for
smolagents and 41% for Cline on Claude Sonnet 5.5. OpenHands had nothing to fix.

Neither bug is my discovery. Both were already reported upstream. What I can add is measurement,
and two things I did not expect:

1. Anthropic's cache diagnostics returned nothing for either problem, which turns out to be by design.
2. Cline's cache hit rate has been under 41% in every release I tested going back to June.

All logs, scripts and numbers are public: https://github.com/Jaisev-Sachdev/token-audit

## Why caching decides the bill

An agent re-sends the whole conversation on every step. By step ten, almost everything in the
request is text the model has already seen. Anthropic bills that repeated text at a fraction of
the normal price if the request marks it as cacheable: on Sonnet 5.5, $0.10 per million tokens
for a cache read against $2.00 for ordinary input. If the marker is missing, or sits in the wrong
place, the agent pays the full price for the same tokens on every step.

So I measured one number per agent: the price actually paid per million prompt tokens.

## The setup

- Three tasks on a small Python library (humanize): fix an injected bug, add a small feature, write an explanation of some code. Each has an automatic pass/fail check.
- Three repeats per task, per agent, per version.
- Every call goes through a local LiteLLM proxy that logs token usage and the full request body.
- A finding only counts if I applied a fix and reran the same tasks.

## smolagents: no cache markers at all

On Sonnet 5.5, 0 of 575,477 prompt tokens were read from cache across 9 runs. smolagents builds
its request without any `cache_control` marker, so nothing is ever cached.

The fix needs no change to smolagents. Its `LiteLLMModel` passes extra arguments to LiteLLM, and
LiteLLM can add the markers:

```python
model = LiteLLMModel(
    model_id="anthropic/claude-sonnet-5-5",
    cache_control_injection_points=[
        {"location": "message", "role": "system"},
        {"location": "message", "index": -1},
    ],
)
```

| 9 runs on Sonnet 5.5 | Before | After |
|---|---|---|
| Cost | $1.5248 | $0.5591 (−63.3%) |
| Price per million prompt tokens | $2.000 | $0.579 |

All 18 runs passed their checks.

## Cline: the marker is there, but it never moves

Cline does mark a cache point. The code marks the last message whose role is `user`. In a tool
loop, tool results come back with the role `tool`, so the "last user message" is always the
original prompt. In all 54 calls of the Sonnet baseline, the marker sat on the first message and
nowhere else.

The effect is easy to see in one run: calls 2, 3 and 4 sent 8,596, then 10,892, then 12,087
uncached tokens, while reading the same 4,998 cached tokens each time. The cached part never grew.

Across the 9 Sonnet runs, 276,581 of 548,101 prompt tokens (50%) were billed at full price. I
applied an open upstream pull request (cline/cline#15340, not my code) unchanged and reran:

| 9 runs on Sonnet 5.5 | Before | After |
|---|---|---|
| Cost | $0.9198 | $0.5409 (−41.2%) |
| Price per million prompt tokens | $1.257 | $0.707 |

All 18 runs passed their checks.

## The diagnostics did not flag either one, by design

Anthropic has a cache diagnostics feature: you pass the previous message ID and the API tells you
why a request missed the cache. I replayed my logged requests through it.

- **Control:** I sent a request twice, changing a timestamp in the system prompt the second time. It answered `system_changed` with 5,311 missed tokens. The feature works.
- **Cline:** it returned `null` on all three calls I replayed, while uncached input went from 4 to 8,430 to 10,702 tokens.
- **smolagents:** it reported zero missed tokens.

This is the documented behaviour, not a bug. Anthropic's documentation says the comparison is about
the structure of the request and stops at the last cache marker. The diagnostics explain why a
prefix you marked failed to match. They do not tell you that you marked nothing, or that you marked
too early. From the API's point of view, both agents got exactly the caching they asked for. The
gap is that the troubleshooting table on that page does not list "no marker, or a marker placed
too early" as a cause, and those were the two expensive ones here. I sent that as feedback.

I also ran two sessions under Arize Phoenix. It recorded cache-read and cache-write tokens on
every call, but showed no hit rate and no warning for the agent that had zero cache reads. The
data was there; nothing pointed at it.

## This is not a recent regression

I then ran the same tasks against 11 published Cline releases and 10 OpenHands releases.

![Cache hit rate and cost per run by release](https://raw.githubusercontent.com/Jaisev-Sachdev/token-audit/main/reports/history.png)

- **Cline:** the cache hit rate was between 20.0% and 40.1% in every release from 4 June to 26 November.
- **OpenHands:** between 91.5% and 94.0% in every release, on a model it recognises.
- **OpenHands on a newer model:** with Haiku 5.5 the hit rate was 0.0% in two releases from June and July and 75.7% from the 30 July release onwards. An agent that caches well can silently stop caching when you switch model. Current OpenHands code handles this: an unrecognised Claude model name still gets cache markers when I tested it.
- **A side finding:** Cline's cost per run on these tasks fell from $0.0137 to $0.0052 in release 3.0.75, with the hit rate unchanged. In the logged requests, that release sends 5 tool definitions where the previous one sent 27, and its first prompt drops from 10,845 to 5,021 tokens.

## Update, 28 November: five more, all at 0% by default

After publishing I measured agno, and then built the same minimal agent in Pydantic AI, LangChain, the OpenAI Agents SDK and Strands. With default settings, every one of the five had a cache hit rate of 0.0% on Claude.

| Framework | Cache hit rate, defaults | Cache hit rate, caching option on | Cost of 9 runs, defaults → option on |
|---|---|---|---|
| Pydantic AI 2.77.0 | 0.0% | 85.2% | $1.9710 → $0.7825 (−60.3%) |
| LangChain 1.5.2 | 0.0% | 81.7% | $1.9449 → $0.7859 (−59.6%) |
| OpenAI Agents SDK 0.26.0 (via LiteLLM) | 0.0% | 84.2% | $2.9433 → $0.9907 (−66.3%) |
| Strands 1.68.0 | 0.0% | 80.9% | $2.0987 → $0.7801 (−62.8%) |

These are Sonnet 5.5 figures and all 72 runs passed. agno went from 0.0% to 89.4% and from $1.7617 to $0.7402 (−58.0%), but only with an extra request option, because its own caching settings do not cover the conversation.

This is different from the Cline case. Nothing is broken: each framework documents how to turn caching on. But the default is off, so a team that builds an agent from the quick-start pays full price for every repeated token until someone notices. Of the eight agents and frameworks I measured, OpenHands was the only one that cached well without being told to.

The four framework agents are minimal ones I wrote with a single tool, so the absolute costs will differ in a real application. Details: [reports/screen.md](https://github.com/Jaisev-Sachdev/token-audit/blob/main/reports/screen.md) and [reports/agno.md](https://github.com/Jaisev-Sachdev/token-audit/blob/main/reports/agno.md).

## How to check your own agent

You do not need my setup. Every Anthropic response reports three input counts in `usage`:
`input_tokens`, `cache_creation_input_tokens` and `cache_read_input_tokens`. Add them up over a
session and compute:

```
cache hit rate = cache_read / (input + cache_creation + cache_read)
```

In my runs, agents with working caching landed between 67% and 94%. If yours is at zero, no
markers are being sent. If it is stuck well below that and the uncached count grows with every
step, the marker is probably not moving.

## Limits

- Three small tasks on one small repository, three repeats each. Sessions of hundreds of calls were not tested.
- Costs are logged token counts multiplied by list prices, not billed amounts.
- Savings depend on the task. On one very short task on Haiku 5.5, Cline with the fix cost 11.4% more, because writing to the cache costs more than plain input and the run was too short to earn it back.
- The diagnostics test replayed logged conversations, three calls per agent. It is a small test of one feature.
- The release history used one model per agent, and the two agents ran on different models, so their costs cannot be compared with each other. The Haiku 5.5 result for OpenHands is one run per release.
- Four runs on the three oldest Cline releases failed their task check.

The whole study cost $9.66 in API calls.

## What I did with it

I added the measurements to the existing issues rather than opening duplicates:
[smolagents#1419](https://github.com/huggingface/smolagents/issues/1419#issuecomment-7212344700) and
[cline#15167](https://github.com/cline/cline/issues/15167#issuecomment-7212345089).

AI tools (Claude) helped me run the measurements and write this up. The logs are public so that
anyone can check the numbers.

<!--
Sources for each figure:
- smolagents and Cline before/after: reports/smolagents.md, reports/cline.md, reports/*_runs.csv
- Cline example run: logs/cline/pilot/t1_bugfix-r1/calls.jsonl
- Diagnostics and Phoenix: reports/competitors/hands_on_tests.md and the JSON files beside it
- Release history: reports/history.csv
- "67% to 94%": lowest is Cline with the fix on the Haiku bug-fix task (66.7%, reports/cline.md);
  highest is OpenHands in the long-task scout (94.4%, reports/SUMMARY.md)
- Total spend: logs/spend.json
-->
