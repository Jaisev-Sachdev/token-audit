# Token waste report: smolagents

Tested at commit `474bb33` (26 Nov 2026), `CodeAgent` with `LiteLLMModel`, default settings, no custom tools.

## Finding

**smolagents sends no Anthropic cache markers, so every prompt token is billed at full price on every call.**
Across 18 baseline runs (9 on Haiku 5.5, 9 on Sonnet 5.5) there were 0 cache writes and 0 cache reads.

- **Mechanism:** an agent loop re-sends the whole conversation on each step. Anthropic only caches a prefix if the request marks it with `cache_control`. `src/smolagents/models.py` contains no `cache_control` anywhere, so nothing is ever cached.
- **Where:** `LiteLLMModel.generate`, `src/smolagents/models.py` lines 1293–1313, builds the request and calls `litellm.completion` with no cache settings.

## Fix measured

No change to smolagents. `LiteLLMModel` forwards extra keyword arguments to LiteLLM, and LiteLLM
can add the markers itself:

```python
model = LiteLLMModel(
    model_id="anthropic/claude-sonnet-5-5",
    cache_control_injection_points=[
        {"location": "message", "role": "system"},
        {"location": "message", "index": -1},
    ],
)
```

This is in `agents/run_smolagents.py`. I found no mention of this option in the smolagents docs or issues.

## Before and after (median cost per run, min–max in brackets, 3 runs each)

| Model | Task | Before | After | Change | Cache hit rate after |
|---|---|---|---|---|---|
| Sonnet 5.5 | bug fix | $0.0947 (0.0773–0.1010) | $0.0344 (0.0299–0.0352) | −63.7% | 80.8% |
| Sonnet 5.5 | feature | $0.1186 (0.1086–0.1395) | $0.0542 (0.0460–0.0752) | −54.3% | 81.3% |
| Sonnet 5.5 | explain | $0.2893 (0.2786–0.3171) | $0.0895 (0.0882–0.1065) | −69.1% | 78.9% |
| Haiku 5.5 | bug fix | $0.0094 (0.0067–0.0161) | $0.0045 (0.0038–0.0144) | −52.2% | 85.8% |
| Haiku 5.5 | feature | $0.0091 (0.0060–0.0122) | $0.0027 (0.0026–0.0050) | −70.1% | 81.9% |
| Haiku 5.5 | explain | $0.0127 (0.0109–0.0135) | $0.0062 (0.0057–0.0072) | −51.1% | 85.0% |

On Sonnet the before and after ranges do not overlap on any task.

| Model | 9 runs before | 9 runs after | Change | Price per million prompt tokens |
|---|---|---|---|---|
| Sonnet 5.5 | $1.5248 | $0.5591 | −63.3% | $2.000 → $0.579 |
| Haiku 5.5 | $0.0965 | $0.0521 | −46.0% | $0.1000 → $0.0274 |

All 36 runs passed their task check.

## Caveats

- One Haiku bug-fix run with caching on took 21 calls (the others took 8). That is why the Haiku total fell less than the per-task medians.
- The option works for `LiteLLMModel` only. Other smolagents model classes were not tested.
- It marks the newest message on every call, which writes a new cache entry each step at 1.25× the input price. That cost is included in the numbers above.

## Upstream status

- Open issues asking for this: #1419, #1672, #2054. None is assigned.
- PR #2095 was closed by its author as stale. PR #2348 was closed by a maintainer on 15 Nov 2026 under the rule in `CONTRIBUTING.md`: a PR must link an issue a maintainer has assigned to its author.
- So the right next step is a comment on an open issue, not a PR. Draft: `drafts/smolagents-issue-1419-comment.md`.

## Logs

`logs/smolagents/{baseline,cache-kwarg,baseline-sonnet,cache-kwarg-sonnet}/`, summarised in the matching `reports/*_runs.csv`.
