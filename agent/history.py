"""What each chat showed on the page, so old chats can be listed and opened again."""

import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from agent import session
from app.contract import Answer

HISTORY = session.SESSIONS / "history"


def file(chat_id: str) -> Path:
    # The page sends the chat id, so quote it: an id with slashes must not reach another folder.
    return HISTORY / f"{quote(chat_id, safe='')}.jsonl"


def add(chat_id: str, question: str, turn: Answer) -> None:
    """Append one question and its finished answer, without the raw SDK messages."""
    HISTORY.mkdir(parents=True, exist_ok=True)
    entry = {"question": question, "answer": turn.model_dump(mode="json", exclude={"messages"})}
    with file(chat_id).open("a", encoding="utf-8") as chat:
        chat.write(json.dumps(entry, ensure_ascii=False) + "\n")


def chats(user: str) -> list[dict]:
    """List the user's chats, latest first, each titled with its first question."""
    found = []
    for chat_id, saved in session.load().items():
        if saved["user"] == user and file(chat_id).exists():
            with file(chat_id).open(encoding="utf-8") as chat:
                title = json.loads(chat.readline())["question"]
            updated = datetime.fromtimestamp(file(chat_id).stat().st_mtime, UTC).isoformat()
            found.append({"id": chat_id, "title": title, "updated": updated})
    return sorted(found, key=lambda chat: chat["updated"], reverse=True)


def turns(chat_id: str, user: str) -> list[dict]:
    """Return a chat's questions and answers, only to its owner."""
    saved = session.load().get(chat_id)
    if not saved or saved["user"] != user or not file(chat_id).exists():
        raise session.NotOwner(chat_id)
    return [json.loads(line) for line in file(chat_id).read_text(encoding="utf-8").splitlines()]
