# Hands-on tests of competing tools (first-hand, 27 Nov 2026)

These are direct tests run on this machine, not web research. They carry more weight than vendor
documentation for the specific question: "would this tool have caught the two caching problems our
audit found?" The two problems, measured earlier in this project:

- **Cline (commit cbc7d14):** the Anthropic cache marker stays on the first user message through a
  tool loop, so later turns are re-sent uncached. Fix cut cost 41% on Sonnet 5.5 (9 runs).
- **smolagents (commit 474bb33):** no cache markers are sent at all. Enabling caching cut cost 63% on
  Sonnet 5.5 (9 runs).

Only tools that run locally with no account were tested. Cloud products (Datadog, LangSmith,
Braintrust, Langfuse Cloud, Helicone, Grafana Cloud) were NOT tested hands-on because they need
sign-ups. Langfuse self-hosted was not tested because Docker was not running.

## 1. Anthropic cache diagnostics (provider-native)

Method: replayed logged requests straight to the Anthropic API with `diagnostics:
{"previous_message_id": ...}` threaded through, model claude-haiku-5-5. Script:
`scripts/cache_diag_replay.py`. Raw results: `reports/competitors/anthropic_cache_diagnostics_*.json`.

| Test | Result |
|---|---|
| Control: same request twice, second with a timestamp prepended to the system prompt | `{"cache_miss_reason": {"type": "system_changed", "cache_missed_input_tokens": 5311}}`. The feature works. |
| Cline baseline run, first 3 calls (marker stuck on message 0) | `diagnostics: null` on all 3 calls, while uncached input was 4, then 8,430, then 10,702 tokens and cache reads stayed at 4,998 |
| smolagents baseline run, first 3 calls (no markers) | `null`, then `{"type": "messages_changed", "cache_missed_input_tokens": 0}`, then `null`; 0 cache reads and 0 cache writes on every call |

Conclusion: the diagnostics explain why a prefix that WAS marked for caching failed to hit. They do
not flag caching that is absent or whose breakpoint is placed too early, which were the two
problems that cost 41% and 63%. The `messages_changed` result on the smolagents replay is an
artefact of replaying a logged conversation (the replayed assistant turn differs from the logged
one), and it reported zero missed tokens.

Note: the request was sent with the `cache-diagnosis-2026-04-07` beta header. Web research says the
feature went GA on 23 Sep 2026 and no longer needs the header.

## 2. Arize Phoenix 22.1.0 (open-source observability, local)

Method: ran Phoenix locally, added LiteLLM's `arize_phoenix` callback to the audit proxy, and ran one
smolagents session (no caching: 42,862 uncached prompt tokens, 0 cache reads, hit rate 0%) and one
OpenHands session (good caching: 92,037 cache-read of 111,619 prompt tokens, hit rate 82.5%) on the
same bug-fix task. Logs: `logs/*/baseline-phoenix/`.

- Phoenix received 36 spans. Each LLM span carries `llm.token_count.prompt_details.cache_read`,
  `llm.token_count.prompt_details.cache_write`, `llm.cost.total` and the full provider usage object.
- The default spans table shows columns for status, kind, name, input, output, model, latency,
  cumulative tokens and cumulative cost. There is no cache column and no hit-rate figure.
- The Metrics tab has charts for cost, token usage, and "Prompt token details: prompt tokens by
  input, cache, and audio parts". There is no cache hit rate metric, no warning that one agent had
  zero cache reads, and no recommendation.

Conclusion: the raw data needed to see the problem is there, but nothing in the default UI points at
it. A user would have to know to look at the prompt-token breakdown and notice that the cache part
is empty.

## 3. promptfoo (open-source eval / CI tool, local)

Method: ran a two-test evaluation of claude-haiku-5-5 through the audit proxy with `assert: type:
cost` at thresholds 0.00001 and 0.01. Config and results: `reports/competitors/promptfoo/`.

- Both tests passed; promptfoo recorded `cost: 3.8e-06` per test and a token usage object that
  includes `cached`, `cacheReadInputTokens` and `cacheCreationInputTokens` fields.
- The `cost` assertion is an absolute USD threshold per test case. In this test there was no option
  used or found for "fail if cost rose X% versus a baseline run".
- This was a single prompt, not a multi-step agent. To gate an agent's cost, the user would have to
  wrap the agent as a custom provider that reports its own cost. That was not tested.

Conclusion: promptfoo can fail a build on an absolute cost ceiling and it records cached tokens, so
part of "cost CI" is available today for free. A relative regression check against the previous
version, and cache hit rate as an assertable metric, were not available out of the box in this test.

## 4. LiteLLM proxy 1.111.0 (already used as the audit proxy)

- LiteLLM reports cached and cache-write tokens per call, and its `cache_control_injection_points`
  option adds Anthropic cache markers without any change to the calling framework. In our tests
  that single option took smolagents from 0% to about 80% cache hits.
- So for teams already routing through LiteLLM, the smolagents-type problem (no caching at all) is
  a one-line configuration fix once someone notices it.

## 5. Small open-source cache linters and cost-diff tools: NOT tested

The web research named several small single-author projects (cachelens, prefixwise,
promptcachelint, cachelint, prefixlens, seerlens, llmci, costdiff). Checked on 27 Nov 2026: cachelens
1.1.0, prefixwise 0.12.7, promptcachelint 0.1.0, seerlens 1.6.0, llmci 0.4.1 and prefixlens 0.1.0
exist on PyPI; cachelint 0.1.2 exists on npm; costdiff and cachedoctor were not found on either.

They were deliberately not installed or run: they are unvetted packages from unknown authors, and
this machine holds a live API key. Their claimed features are therefore unverified here. They
should be tried in an isolated sandbox before being counted as working competitors.

## Summary of hands-on results

| Tool | Sees cached tokens | Shows a cache hit rate | Would have flagged Cline's stuck marker | Would have flagged smolagents' missing caching |
|---|---|---|---|---|
| Anthropic cache diagnostics | n/a | No | No (returned null) | No (0 tokens missed) |
| Arize Phoenix 22.1.0 | Yes | No (breakdown chart only) | No | No |
| promptfoo | Yes | No | Not tested on agents | Not tested on agents |
| LiteLLM proxy | Yes | Not in what we used | No | No, but it can fix it with one option |

Spend on these tests: about 1 cent through the proxy, plus a few cents of direct Anthropic calls
that are not in `logs/spend.json`.
