<!-- Posted 27 Nov 2026: https://github.com/huggingface/smolagents/issues/1419#issuecomment-7212344700 -->

I measured this on `main` at `474bb33` and found a workaround that needs no smolagents change.

**Numbers (Claude Sonnet 5.5, `CodeAgent` + `LiteLLMModel`, 3 coding tasks × 3 runs each):**

| | Cache reads | Cost of 9 runs | Price paid per 1M prompt tokens |
|---|---|---|---|
| Default | 0 of 575,477 prompt tokens | $1.52 | $2.00 |
| With the option below | 363,462 of 454,214 | $0.56 | $0.58 |

That is 63% lower cost on the same tasks. All 18 runs passed the same task checks. On Claude Haiku 5.5 the same comparison gave 46% lower cost.

**Workaround:** `LiteLLMModel` already forwards extra keyword arguments to LiteLLM, and LiteLLM can add the cache markers:

```python
model = LiteLLMModel(
    model_id="anthropic/claude-sonnet-5-5",
    cache_control_injection_points=[
        {"location": "message", "role": "system"},
        {"location": "message", "index": -1},
    ],
)
```

**Limits:** three short tasks on one small repo, 3 runs each, `LiteLLMModel` only. Costs are logged token counts × Anthropic list prices, measured through a local LiteLLM proxy.

If it would help, I'm happy to send a small docs PR that adds this to the `LiteLLMModel` documentation. Per CONTRIBUTING I'd need this issue (or a new one) assigned to me first.

AI tools (Claude) helped me run the measurements and draft this comment.
