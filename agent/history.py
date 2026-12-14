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


def add(chat_id: str, question: str, turn: Answer, point: dict | None) -> None:
    """Append one question and its finished answer, with the point in the session where a fork can leave."""
    HISTORY.mkdir(parents=True, exist_ok=True)
    entry = {"question": question, "answer": turn.model_dump(mode="json"), "point": point}
    with file(chat_id).open("a", encoding="utf-8") as chat:
        chat.write(json.dumps(entry, ensure_ascii=False) + "\n")


def chats(user: str) -> list[dict]:
    """List the user's chats, latest first, each titled with its first question."""
    found = []
    for chat_id, saved in session.load().items():
        if saved["user"] == user and file(chat_id).exists():
            with file(chat_id).open(encoding="utf-8") as chat:
                first = json.loads(chat.readline())
            updated = datetime.fromtimestamp(file(chat_id).stat().st_mtime, UTC).isoformat()
            found.append({"id": chat_id, "title": first.get("title", first["question"]), "updated": updated})
    return sorted(found, key=lambda chat: chat["updated"], reverse=True)


def turns(chat_id: str, user: str) -> list[dict]:
    """Return a chat's questions and answers, only to its owner."""
    saved = session.load().get(chat_id)
    if not saved or saved["user"] != user or not file(chat_id).exists():
        raise session.NotOwner(chat_id)
    return [json.loads(line) for line in file(chat_id).read_text(encoding="utf-8").splitlines()]


def fork(chat_id: str, user: str, source: str, keep: int) -> None:
    """Start a new chat with the first `keep` turns of another; its first answer forks the session there."""
    kept, sessions = turns(source, user)[:keep], session.load()
    point = kept[-1].get("point")
    if chat_id in sessions or not point:
        raise session.NotOwner(chat_id)
    kept[0]["title"] = f"{kept[0].get('title', kept[0]['question'])} (fork)"
    file(chat_id).write_text("".join(json.dumps(turn, ensure_ascii=False) + "\n" for turn in kept), encoding="utf-8")
    # A fork's running cost carries on from the session it leaves, which may belong to an earlier chat than the source.
    spent = max((s["spent"] for s in sessions.values() if s["session_id"] == point["session_id"]), default=0.0)
    # Answers saved before their point had a cost only know the page's costs, which include the question checks.
    skipped = spent - point.get("spent", sum(turn["answer"]["usage"]["cost_usd"] for turn in kept))
    session.save(chat_id, user, point["loaded_at"], point["session_id"], spent, skipped, point["message_id"])
