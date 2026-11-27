"""Run one task with smolagents' CodeAgent at its default settings.

No custom tools: the agent works on files by writing Python, which is smolagents' own mechanism.
Usage: python run_smolagents.py <prompt file>   (run from the task's working directory)
"""

import os
import sys
from pathlib import Path

from smolagents import CodeAgent, LiteLLMModel

extra = {}
if os.environ["AUDIT_LABEL"].startswith("cache-kwarg"):
    # No smolagents change: LiteLLMModel forwards extra keyword arguments to LiteLLM, and this
    # LiteLLM option adds Anthropic cache markers to the system prompt and the newest message.
    extra["cache_control_injection_points"] = [
        {"location": "message", "role": "system"},
        {"location": "message", "index": -1},
    ]

model = LiteLLMModel(
    model_id="anthropic/" + os.environ["AUDIT_MODEL"],
    api_base=os.environ["AUDIT_PROXY_URL"],
    api_key=os.environ["AUDIT_PROXY_KEY"],
    **extra,
)
agent = CodeAgent(tools=[], model=model, additional_authorized_imports=["*"])
agent.run(Path(sys.argv[1]).read_text(encoding="utf-8"))
