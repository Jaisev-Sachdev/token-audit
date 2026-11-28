"""Run one task with one of several agent frameworks at its default settings.

Usage: python run_screen.py <prompt file>   (run from the task's working directory)
The framework is the part of AUDIT_AGENT after "screen-": pydantic-ai, langchain, openai-agents,
strands or llama-index. Each gets the same single tool, a shell command runner, so the only thing
that differs between runs is the framework's own loop and how it builds the Anthropic request.
A label starting with "cache-on" switches on each framework's own prompt-caching option.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

framework = os.environ["AUDIT_AGENT"].removeprefix("screen-")
model_id = os.environ["AUDIT_MODEL"]
proxy_url = os.environ["AUDIT_PROXY_URL"]
proxy_key = os.environ["AUDIT_PROXY_KEY"]
prompt = Path(sys.argv[1]).read_text(encoding="utf-8")
cache_on = os.environ["AUDIT_LABEL"].startswith("cache-on")
MAX_STEPS = 40


def run_shell(command: str) -> str:
    """Run a shell command in the repository and return its exit code and output."""
    done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
    return f"exit code {done.returncode}\n{done.stdout}{done.stderr}"[:20000]


if framework == "pydantic-ai":
    from pydantic_ai import Agent
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider

    model = AnthropicModel(model_id, provider=AnthropicProvider(api_key=proxy_key, base_url=proxy_url))
    settings = {"cache": True} if cache_on else None
    print(Agent(model, tools=[run_shell], model_settings=settings).run_sync(prompt).output)

elif framework == "langchain":
    from langchain.agents import create_agent
    from langchain_anthropic import ChatAnthropic

    model = ChatAnthropic(model=model_id, anthropic_api_key=proxy_key, anthropic_api_url=proxy_url)
    middleware = []
    if cache_on:
        from langchain_anthropic.middleware import AnthropicPromptCachingMiddleware

        middleware.append(AnthropicPromptCachingMiddleware())
    agent = create_agent(model, tools=[run_shell], middleware=middleware)
    result = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, {"recursion_limit": 2 * MAX_STEPS})
    print(result["messages"][-1].content)

elif framework == "openai-agents":
    from agents import Agent, ModelSettings, Runner, function_tool, set_tracing_disabled
    from agents.extensions.models.litellm_model import LitellmModel

    set_tracing_disabled(True)  # tracing would try to upload to OpenAI
    model = LitellmModel(model="anthropic/" + model_id, base_url=proxy_url, api_key=proxy_key)
    settings = ModelSettings()
    if cache_on:
        # Passed through to LiteLLM, which adds the Anthropic cache markers.
        points = [{"location": "message", "role": "system"}, {"location": "message", "index": -1}]
        settings = ModelSettings(extra_args={"cache_control_injection_points": points})
    agent = Agent(name="coder", model=model, model_settings=settings, tools=[function_tool(run_shell)])
    print(Runner.run_sync(agent, prompt, max_turns=MAX_STEPS).final_output)

elif framework == "strands":
    from strands import Agent, tool
    from strands.models.anthropic import AnthropicModel

    options = {}
    if cache_on:
        from strands.models.model import CacheConfig

        options["cache_config"] = CacheConfig(strategy="auto")
    model = AnthropicModel(client_args={"api_key": proxy_key, "base_url": proxy_url}, model_id=model_id, max_tokens=8192, **options)
    print(Agent(model=model, tools=[tool(run_shell)])(prompt))

elif framework == "llama-index":
    from llama_index.core.agent.workflow import FunctionAgent
    from llama_index.llms.anthropic import Anthropic

    llm = Anthropic(model=model_id, api_key=proxy_key, base_url=proxy_url, max_tokens=8192, cache_idx=-1 if cache_on else None)
    agent = FunctionAgent(tools=[run_shell], llm=llm)

    async def main():
        return await agent.run(prompt, max_iterations=MAX_STEPS)

    print(asyncio.run(main()))

else:
    sys.exit(f"unknown framework {framework}")
