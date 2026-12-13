"""Serve the chat page and stream each Answer snapshot to it as server-sent events."""

import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

from agent import history
from agent.answer import answer
from agent.session import NotOwner

STATIC = Path(__file__).resolve().parent / "static"
LIVE_RELOAD = os.environ.get("LIVE_RELOAD") == "1"
RELOAD_SCRIPT = '<script>new EventSource("/dev/reload").onmessage = () => location.reload();</script>'
app = FastAPI(title="Retail agent")


class Question(BaseModel):
    question: str
    chat_id: str
    user: str


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    html = (STATIC / "index.html").read_text()
    return html.replace("</body>", f"{RELOAD_SCRIPT}\n</body>") if LIVE_RELOAD else html


@app.post("/api/ask")
async def ask(body: Question) -> StreamingResponse:
    async def events():
        async for snapshot in answer(body.question, body.chat_id, body.user):
            yield f"data: {snapshot.model_dump_json()}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/api/chats")
def chats(x_user: Annotated[str, Header()]) -> list[dict]:
    return history.chats(x_user)


@app.get("/api/chats/{chat_id}")
def chat(chat_id: str, x_user: Annotated[str, Header()]) -> list[dict]:
    try:
        return history.turns(chat_id, x_user)
    except NotOwner:
        raise HTTPException(404, "chat not found")


if LIVE_RELOAD:
    from watchfiles import awatch

    @app.get("/dev/reload")
    async def reload_events() -> StreamingResponse:
        """Tell open pages to reload whenever a file in app/static changes."""

        async def events():
            async for _ in awatch(STATIC):
                yield "data: reload\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")
