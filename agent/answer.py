"""Answer one question from the chat: Claude explores and queries the warehouse through our tools."""

from collections.abc import AsyncIterator
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, create_sdk_mcp_server, query

from agent import tools
from agent.prompts import SYSTEM_PROMPT
from app.contract import Answer, Usage
from app.steps import record_steps

ROOT = Path(__file__).resolve().parent.parent


async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    turn = Answer()
    server = create_sdk_mcp_server(tools.SERVER, tools=tools.make_tools(turn))
    options = ClaudeAgentOptions(
        model="claude-opus-5-5",
        cwd=ROOT,
        system_prompt=SYSTEM_PROMPT,
        tools=[],
        mcp_servers={tools.SERVER: server},
        allowed_tools=[f"mcp__{tools.SERVER}__*"],
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=20,
        max_budget_usd=0.50,
    )
    async for message in query(prompt=question, options=options):
        record_steps(turn, message)
        if isinstance(message, ResultMessage):
            usage = message.usage or {}
            turn.text = message.result or f"I stopped before finishing ({message.subtype})."
            turn.usage = Usage(
                input_tokens=usage.get("input_tokens", 0),
                output_tokens=usage.get("output_tokens", 0),
                cost_usd=message.total_cost_usd or 0.0,
            )
        yield turn
