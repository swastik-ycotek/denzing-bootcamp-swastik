"""Answer one question from the chat: SQL from the warehouse docs, as JSON."""

from collections.abc import AsyncIterator
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

from agent.prompts import SYSTEM_PROMPT
from agent.reply import SqlReply
from app.contract import Answer, Usage
from app.steps import record_steps

ROOT = Path(__file__).resolve().parent.parent

OPTIONS = ClaudeAgentOptions(
    model="claude-opus-5-5",
    cwd=ROOT,
    system_prompt=SYSTEM_PROMPT,
    tools=[],
    permission_mode="dontAsk",
    setting_sources=[],
    max_budget_usd=0.50,
    output_format={"type": "json_schema", "schema": SqlReply.model_json_schema()},
)


def to_text(reply: SqlReply) -> str:
    if reply.sql:
        return f"{reply.explanation or ''}\n\n```sql\n{reply.sql}\n```".strip()
    return reply.reply or reply.explanation or ""


async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    turn = Answer()
    async for message in query(prompt=question, options=OPTIONS):
        record_steps(turn, message)
        if isinstance(message, ResultMessage):
            usage = message.usage or {}
            if message.structured_output:
                turn.text = to_text(SqlReply.model_validate(message.structured_output))
            else:
                turn.text = message.result or ""
            turn.usage = Usage(
                input_tokens=usage.get("input_tokens", 0),
                output_tokens=usage.get("output_tokens", 0),
                cost_usd=message.total_cost_usd or 0.0,
            )
        yield turn
