"""Run one task with the OpenHands SDK, set up as in its own hello-world example.

Usage: python run_openhands.py <prompt file>   (run from the task's working directory)
"""

import os
import sys
from pathlib import Path

from openhands.sdk import LLM, Agent, Conversation, Tool
from openhands.tools.file_editor import FileEditorTool
from openhands.tools.task_tracker import TaskTrackerTool
from openhands.tools.terminal import TerminalTool

llm = LLM(
    model="anthropic/" + os.environ["AUDIT_MODEL"],
    api_key=os.environ["AUDIT_PROXY_KEY"],
    base_url=os.environ["AUDIT_PROXY_URL"],
)
agent = Agent(
    llm=llm,
    tools=[Tool(name=TerminalTool.name), Tool(name=FileEditorTool.name), Tool(name=TaskTrackerTool.name)],
)
conversation = Conversation(agent=agent, workspace=os.getcwd())
conversation.send_message(Path(sys.argv[1]).read_text(encoding="utf-8"))
conversation.run()
