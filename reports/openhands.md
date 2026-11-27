# Token waste report: OpenHands

Tested the OpenHands agent SDK at commit `1ab436f` (26 Nov 2026), version 1.64.1, set up as in its
hello-world example (terminal, file editor and task tracker tools), running locally on Windows.

## Finding

**No waste found on these tasks.**

- **Caching works.** The cache marker moves to the newest message on every call. Across the 9 baseline runs, 146 of 1,305,486 prompt tokens (0.01%) were uncached, and 1,054,012 (81%) were cache reads.
- **No duplicate tool calls** in any of the 9 runs.
- **No failed or retried calls.**
- **Tool outputs were not oversized.** The largest single tool result was about 28,500 characters, a whole-file read that the explain task needed.

## Baseline (Haiku 5.5, median per run, min–max in brackets, 3 runs each)

| Task | Calls | Cost | Cache hit rate |
|---|---|---|---|
| bug fix | 6 | $0.0045 (0.0043–0.0047) | 78.7% |
| feature | 7 | $0.0064 (0.0063–0.0079) | 81.7% |
| explain | 7 | $0.0123 (0.0114–0.0135) | 79.4% |

9 runs cost $0.0713 in total. The price paid per million prompt tokens was $0.0321 against a list price of $0.10.
All 9 runs passed their task check.

## One observation, not a finding

OpenHands sends the largest fixed prompt of the three agents: about 16,600 characters of system
prompt and 11,900 characters of tool definitions on every call, against about 4,600 and 9,900 for
Cline. Because it is cached, it is cheap after the first call. I did not test whether it could be
smaller without hurting results, so this is not a claim of waste.

## Caveats

- Haiku 5.5 only. OpenHands was not run on Sonnet because there was no fix to confirm.
- Three short tasks. Long sessions, where context condensing and large outputs matter, were not tested.
- The agent logic lives in `OpenHands/software-agent-sdk` (about 1,400 stars), not the main `OpenHands/OpenHands` repo.

## Logs

`logs/openhands/baseline/`, summarised in `reports/baseline_runs.csv`.
