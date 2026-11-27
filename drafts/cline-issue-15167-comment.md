<!-- Posted 27 Nov 2026: https://github.com/cline/cline/issues/15167#issuecomment-7212345089 -->

Independent measurement of this, in case it helps prioritise the fix. I ran the CLI from source at `cbc7d14` with the direct Anthropic provider, before and after applying #15340 unchanged.

**Numbers (Claude Sonnet 5.5, 3 coding tasks × 3 runs each, headless CLI):**

| | Uncached prompt tokens | Cost of 9 runs | Price paid per 1M prompt tokens |
|---|---|---|---|
| `main` at `cbc7d14` | 276,581 of 548,101 (50%) | $0.92 | $1.26 |
| With #15340 applied | 120 of 450,997 | $0.54 | $0.71 |

That is 41% lower cost on the same tasks. All 18 runs passed the same task checks.

**What the request logs show on `main`:** the `cache_control` marker is on message 0 in every call of a tool loop. In one 4-call run, calls 2–4 sent 8,596, 10,892 and 12,087 uncached input tokens while reading the same 4,998 cached tokens each time. This matches the description above: `ai-sdk.ts` marks the last message with role `user`, and tool results have role `tool`.

**Limits:** three short tasks (5–8 calls each) on one small repo, 3 runs each. On the shortest task the before and after cost ranges overlapped, and on Claude Haiku 5.5 that task cost 11% more with the fix (two extra calls, plus cache-write pricing). I did not test #15174. Costs are logged token counts × Anthropic list prices, measured through a local LiteLLM proxy.

AI tools (Claude) helped me run the measurements and draft this comment.
