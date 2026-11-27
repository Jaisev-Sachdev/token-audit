"""Per-call logger and spend cap for the token audit.

For every model call that passes through the proxy this writes:
  logs/<run>/requests/<call_id>.json   the request body the agent sent
  logs/<run>/calls.jsonl               one line per call: tokens, cost, timing, errors
The run name is read from logs/CURRENT_RUN, which the run script sets.
Total spend is kept in logs/spend.json; once it reaches AUDIT_BUDGET_USD the
proxy refuses further calls.
"""

import json
import os
import time
from pathlib import Path

from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
PRICES = json.loads((ROOT / "proxy" / "prices.json").read_text())
BUDGET_USD = float(os.environ.get("AUDIT_BUDGET_USD", "30"))

# Only these request fields are saved. Headers and keys are never written.
BODY_FIELDS = ("model", "system", "messages", "tools", "tool_choice", "max_tokens", "stream", "thinking", "cache_control")


def run_dir() -> Path:
    name = (LOGS / "CURRENT_RUN").read_text().strip() if (LOGS / "CURRENT_RUN").exists() else "untagged"
    path = LOGS / name
    (path / "requests").mkdir(parents=True, exist_ok=True)
    return path


def spent_usd() -> float:
    path = LOGS / "spend.json"
    return json.loads(path.read_text())["usd"] if path.exists() else 0.0


def normalise_usage(usage: dict) -> dict:
    """Return uncached input, cache write, cache read and output token counts."""
    read = usage.get("cache_read_input_tokens") or 0
    write = usage.get("cache_creation_input_tokens") or 0
    if "input_tokens" in usage:  # Anthropic format: input_tokens already excludes cached tokens
        uncached = usage["input_tokens"] or 0
        output = usage.get("output_tokens") or 0
    else:  # OpenAI format: prompt_tokens includes cached tokens
        uncached = (usage.get("prompt_tokens") or 0) - read - write
        output = usage.get("completion_tokens") or 0
    return {"input": uncached, "cache_write": write, "cache_read": read, "output": output}


def cost_usd(model: str, tokens: dict) -> float | None:
    name = model.split("/")[-1]
    if name not in PRICES:
        return None
    table = PRICES[name]
    prompt_tokens = tokens["input"] + tokens["cache_write"] + tokens["cache_read"]
    tier = "long" if prompt_tokens > table.get("long_prompt_threshold", float("inf")) else "standard"
    return sum(tokens[kind] * table[tier][kind] for kind in tokens) / 1_000_000


def to_dict(obj) -> dict:
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return dict(obj) if obj is not None else {}


class AuditLogger(CustomLogger):
    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if spent_usd() >= BUDGET_USD:
            raise HTTPException(status_code=429, detail=f"Audit budget of ${BUDGET_USD} reached")
        body = {field: data[field] for field in BODY_FIELDS if field in data}
        call_id = data.get("litellm_call_id") or str(time.time_ns())
        (run_dir() / "requests" / f"{call_id}.json").write_text(json.dumps(body, default=str))
        return data

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        usage_raw = to_dict(to_dict(response_obj).get("usage"))
        tokens = normalise_usage(usage_raw)
        model = kwargs.get("model", "")
        cost = cost_usd(model, tokens)
        self.write_line(kwargs, start_time, end_time, {"ok": True, "tokens": tokens, "usage_raw": usage_raw, "cost_usd": cost})
        if cost:
            (LOGS / "spend.json").write_text(json.dumps({"usd": spent_usd() + cost}))

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self.write_line(kwargs, start_time, end_time, {"ok": False, "error": str(kwargs.get("exception"))[:500]})

    def write_line(self, kwargs, start_time, end_time, extra: dict):
        line = {
            "call_id": kwargs.get("litellm_call_id"),
            "model": kwargs.get("model"),
            "start": start_time.isoformat(),
            "seconds": (end_time - start_time).total_seconds(),
            **extra,
        }
        with open(run_dir() / "calls.jsonl", "a") as f:
            f.write(json.dumps(line, default=str) + "\n")


proxy_handler_instance = AuditLogger()
