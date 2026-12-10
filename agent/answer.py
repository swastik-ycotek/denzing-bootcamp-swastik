"""Answer one question from the chat: Claude writes the SQL, our code runs it on Snowflake, and the rows go back."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import snowflake.connector
from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

from agent import db
from agent.prompts import SYSTEM_PROMPT
from agent.reply import SqlReply
from app.contract import Answer, Step, Usage
from app.steps import record_steps

ROOT = Path(__file__).resolve().parent.parent
RETRIES = 3
SQL_FORMAT = {"type": "json_schema", "schema": SqlReply.model_json_schema()}


def options(session_id: str | None, output_format: dict | None) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model="claude-opus-5-5",
        cwd=ROOT,
        system_prompt=SYSTEM_PROMPT,
        tools=[],
        permission_mode="dontAsk",
        setting_sources=[],
        max_budget_usd=0.50,
        output_format=output_format,
        resume=session_id,
    )


def add_usage(turn: Answer, message: ResultMessage) -> None:
    """Tokens are per call, but a resumed session's cost is already its running total."""
    usage, old = message.usage or {}, turn.usage or Usage()
    turn.usage = Usage(
        input_tokens=old.input_tokens + usage.get("input_tokens", 0),
        output_tokens=old.output_tokens + usage.get("output_tokens", 0),
        cost_usd=message.total_cost_usd or old.cost_usd,
    )


async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    turn = Answer()
    prompt, session_id, problem = question, None, ""
    for _ in range(1 + RETRIES):
        result = None
        async for message in query(prompt=prompt, options=options(session_id, SQL_FORMAT)):
            record_steps(turn, message)
            if isinstance(message, ResultMessage):
                result = message
                add_usage(turn, message)
            yield turn
        session_id = result.session_id
        out = SqlReply.model_validate(result.structured_output or {})
        if not out.sql:
            turn.text = out.reply or out.explanation or result.result or ""
            yield turn
            return

        step = Step(tool="run SQL", input=" ".join(out.sql.split())[:90], full_input={"sql": out.sql}, by="app")
        turn.steps.append(step)
        yield turn
        try:
            rows = await asyncio.to_thread(db.run, out.sql)
        except snowflake.connector.Error as error:
            problem = " ".join(str(error.msg).split())
            step.done(problem, ok=False)
            prompt = f"The query failed with this error: {problem}. Fix the SQL and reply again in the same format."
            continue

        step.done(f"{len(rows)} rows", rows)
        turn.sql, turn.rows = out.sql, rows
        prompt = (
            f"The query returned these rows:\n{json.dumps(rows)}\n"
            "Answer in one to three plain sentences, not JSON, using only these numbers."
        )
        async for message in query(prompt=prompt, options=options(session_id, None)):
            record_steps(turn, message)
            if isinstance(message, ResultMessage):
                turn.text = message.result or ""
                add_usage(turn, message)
            yield turn
        return

    turn.text = f"I couldn't get a query that works: {problem}."
    yield turn
