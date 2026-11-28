# Four agent frameworks: caching is off by default in all of them

Measured 28 Nov 2026. Numbers: `reports/screen.csv`, built by `scripts/screen_table.py` from the logs
under `logs/screen-*/`.

**Pydantic AI, LangChain, the OpenAI Agents SDK and Strands all had a 0.0% cache hit rate on Claude
with default settings. Each has a documented option that turns caching on, and with it the cost of
the same 9 runs on Sonnet 5.5 fell by 60% to 66%.** This is a default, not a bug: nothing here is
broken, but a team that never sets the option pays full price for every repeated token.

## What was run

One small runner, `agents/run_screen.py`, builds a minimal agent in each framework with the same
single tool (run a shell command) and the same three humanize tasks as the main study, 3 repeats
each. The only differences between frameworks are the framework's own loop and how it builds the
Anthropic request.

| Framework | Version | "Caching option on" means |
|---|---|---|
| Pydantic AI | 2.77.0 | `model_settings={"cache": True}` |
| LangChain | 1.5.2 (langchain-anthropic 1.7.13) | `AnthropicPromptCachingMiddleware()` |
| OpenAI Agents SDK | 0.26.0, through its LiteLLM model | LiteLLM's `cache_control_injection_points` on the system prompt and the last message |
| Strands | 1.68.0 | `CacheConfig(strategy="auto")` |

For the OpenAI Agents SDK the option belongs to LiteLLM, not to the SDK itself.

## Results on Claude Sonnet 5.5 (9 runs per row)

| Framework | Setup | Passed | Cache hit rate | Cost of 9 runs | Price per million prompt tokens |
|---|---|---|---|---|---|
| Pydantic AI | Defaults | 9 of 9 | 0.0% | $1.9710 | $2.0000 |
| Pydantic AI | Caching option on | 9 of 9 | 85.2% | $0.7825 (−60.3%) | $0.4540 |
| LangChain | Defaults | 9 of 9 | 0.0% | $1.9449 | $2.0000 |
| LangChain | Caching option on | 9 of 9 | 81.7% | $0.7859 (−59.6%) | $0.5374 |
| OpenAI Agents SDK | Defaults | 9 of 9 | 0.0% | $2.9433 | $2.0000 |
| OpenAI Agents SDK | Caching option on | 9 of 9 | 84.2% | $0.9907 (−66.3%) | $0.4796 |
| Strands | Defaults | 9 of 9 | 0.0% | $2.0987 | $2.0000 |
| Strands | Caching option on | 9 of 9 | 80.9% | $0.7801 (−62.8%) | $0.5570 |

## Results on Claude Haiku 5.5 (9 runs per row)

| Framework | Setup | Passed | Cache hit rate | Cost of 9 runs | Price per million prompt tokens |
|---|---|---|---|---|---|
| Pydantic AI | Defaults | 9 of 9 | 0.0% | $0.1570 | $0.1000 |
| Pydantic AI | Caching option on | 8 of 9 | 88.4% | $0.0707 (−55.0%) | $0.0234 |
| LangChain | Defaults | 9 of 9 | 0.0% | $0.2011 | $0.1000 |
| LangChain | Caching option on | 9 of 9 | 88.2% | $0.0837 (−58.4%) | $0.0235 |
| OpenAI Agents SDK | Defaults | 9 of 9 | 0.0% | $0.2398 | $0.1000 |
| OpenAI Agents SDK | Caching option on | 8 of 9 | 91.4% | $0.1041 (−56.6%) | $0.0198 |
| Strands | Defaults | 9 of 9 | 0.0% | $0.1799 | $0.1000 |
| Strands | Caching option on | 9 of 9 | 84.8% | $0.0685 (−61.9%) | $0.0274 |

## Runs that went wrong

- **Pydantic AI, caching on, Haiku, `t2_feature-r3`:** stopped at the 20-minute cap after 6 calls. The seventh call never reached the proxy. That run's cost is therefore too low, which flatters the Haiku saving for Pydantic AI.
- **OpenAI Agents SDK, caching on, Haiku, `t3_explain-r1`:** used all 40 turns allowed by the runner without finishing.
- **LangChain, caching on, Haiku, `t3_explain-r3`:** passed, but one call hung for 78 minutes and another was reset by the remote host. Network trouble on this machine, as in the long-task scout.
- **Pydantic AI, defaults, Haiku, `t3_explain-r3`:** passed, but its last call failed with a connection reset.

No Sonnet run failed or timed out.

## Limits

- These are minimal agents I wrote with one tool each, not the frameworks' own example agents. A real application has more tools and a larger system prompt, which changes the absolute numbers.
- Step counts vary between runs, so total cost moves for reasons other than caching. The price per million prompt tokens is the steadier number.
- Runs were back to back, so a run can read a cache entry written by the previous one. This favours the caching rows slightly.
- The Anthropic model class of each framework only. Bedrock, Vertex and other providers were not tested.
- LlamaIndex was in the plan but its Anthropic integration (llama-index-llms-anthropic 0.13.0) failed to start with anthropic 2.14.0, so it was not measured.
- Logged spend for this comparison, including pilot runs: $13.46.

AI tools (Claude) helped run the measurements and write this report.
