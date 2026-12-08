"""Answer one question from the chat; day 1 connects Claude here."""

from collections.abc import AsyncIterator
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

from app.contract import Answer, Usage
from app.steps import record_steps

ROOT = Path(__file__).resolve().parent.parent

OPTIONS = ClaudeAgentOptions(
    model="claude-opus-5-5",
    cwd=ROOT,
    allowed_tools=["Read", "Edit", "Glob", "Bash"],
    permission_mode="acceptEdits",
)


async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    turn = Answer()
    async for message in query(prompt=question, options=OPTIONS):
        record_steps(turn, message)
        if isinstance(message, ResultMessage):
            usage = message.usage or {}
            turn.text = message.result or ""
            turn.usage = Usage(
                input_tokens=usage.get("input_tokens", 0),
                output_tokens=usage.get("output_tokens", 0),
                cost_usd=message.total_cost_usd or 0.0,
            )
        yield turn
