"""The one way a question is answered: guard, session, Claude with its tools and hooks, then the mask.

Run it as `python -m agent.run_agent "question"` to ask from the command line."""

import asyncio
import sys
from collections.abc import AsyncIterator
from functools import partial
from pathlib import Path

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, HookMatcher, ResultMessage, create_sdk_mcp_server, query

from agent import db, history, session, tools
from agent.guards import check_question, deny_unsafe_sql, log_decision, mask_output
from agent.prompts import SYSTEM_PROMPT
from agent.subagent import SUBAGENTS
from app.contract import Answer, Usage
from app.steps import record_steps

ROOT = Path(__file__).resolve().parent.parent


async def run_agent(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows, for every caller: the chat and the command line."""
    turn = Answer()
    (reason, guard_cost), loaded_at = await asyncio.gather(check_question(question), asyncio.to_thread(db.loaded_at))
    if reason is None:
        try:
            session_id, fork_at, spent, skipped, note = session.lookup(chat_id, user, loaded_at)
        except session.NotOwner:
            reason = "this chat was not found"
    log_decision("question", question, "allowed" if reason is None else f"refused: {reason}", user)
    if reason:
        turn.blocked, turn.usage = reason, Usage(cost_usd=guard_cost)
        yield turn
        return

    server = create_sdk_mcp_server(tools.SERVER, tools=tools.make_tools(turn))
    options = ClaudeAgentOptions(
        resume=session_id,
        fork_session=bool(fork_at),
        resume_session_at=fork_at,
        model="claude-opus-5-5",
        effort="low",
        cwd=ROOT,
        system_prompt=SYSTEM_PROMPT,
        tools=["Agent"],
        agents=SUBAGENTS,
        # Without this the writer runs in the background, and the main agent writes the report itself.
        env={"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "CLAUDE_CONFIG_DIR": str(session.SESSION_STORE)},
        mcp_servers={tools.SERVER: server},
        allowed_tools=["Agent", f"mcp__{tools.SERVER}__*"],
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=20,
        max_budget_usd=0.50,
        # on_failure="block": if a guard itself crashes, the call is refused instead of going through unchecked.
        hooks={
            "PreToolUse": [
                HookMatcher(matcher=f"mcp__{tools.SERVER}__run_query", hooks=[partial(deny_unsafe_sql, user=user)], on_failure="block")
            ],
            "PostToolUse": [
                HookMatcher(
                    matcher=f"mcp__{tools.SERVER}__(run_query|sample_values)",
                    hooks=[partial(mask_output, turn=turn, user=user)],
                    on_failure="block",
                )
            ],
        },
    )
    message_id = None
    async for message in query(prompt=question, options=options):
        if isinstance(message, ResultMessage):
            total = message.total_cost_usd or 0.0
            # A fork's running total also counts the questions it left behind in the original chat.
            message.total_cost_usd = total - skipped
        record_steps(turn, message)
        if isinstance(message, AssistantMessage) and not message.parent_tool_use_id:
            message_id = message.uuid
        if isinstance(message, ResultMessage):
            usage = message.usage or {}
            text = message.result or f"I stopped before finishing ({message.subtype})."
            turn.text = f"{note}\n\n{text}" if note else text
            turn.usage = Usage(
                input_tokens=usage.get("input_tokens", 0),
                output_tokens=usage.get("output_tokens", 0),
                # A resumed session reports its running total, so take off what earlier questions cost.
                cost_usd=total - spent + guard_cost,
            )
            session.save(chat_id, user, loaded_at, message.session_id, total, skipped)
            point = {
                "session_id": message.session_id, "message_id": message_id, "loaded_at": loaded_at, "spent": message.total_cost_usd
            }
            history.add(chat_id, question, turn, point if message_id else None)
        yield turn


async def ask_once(question: str) -> None:
    """Answer one question in the command line's own chat, so a second run resumes it."""
    last = Answer()
    async for last in run_agent(question, "command-line", "command-line"):
        pass
    print(last.text or f"Not answered: refused because {last.blocked}.")
    if last.usage:
        print(f"\n{len(last.steps)} steps · ${last.usage.cost_usd:.3f}")


if __name__ == "__main__":
    asyncio.run(ask_once(" ".join(sys.argv[1:])))
