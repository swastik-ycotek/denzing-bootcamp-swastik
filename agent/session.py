"""Which SDK session belongs to which chat, who owns it, and the data it started on."""

import json
from pathlib import Path

SESSIONS = Path(__file__).resolve().parent.parent / "sessions"
STORE = SESSIONS / "sessions.json"
# The SDK writes each session's transcript here instead of in ~/.claude.
SESSION_STORE = SESSIONS / "session_store"
RELOADED = "The sales data has been updated since your last question, so I've started fresh."
EXPIRED = "This chat's earlier messages are no longer saved, so I've started fresh."


class NotOwner(Exception):
    """The chat belongs to someone else."""


def load() -> dict:
    text = STORE.read_text(encoding="utf-8") if STORE.exists() else ""
    return json.loads(text) if text.strip() else {}


def save(chat_id: str, user: str, loaded_at: str, session_id: str, spent: float) -> None:
    """Record the chat's session, owner, the load it started on, and the session's running cost."""
    sessions = load()
    sessions[chat_id] = {"user": user, "loaded_at": loaded_at, "session_id": session_id, "spent": spent}
    STORE.parent.mkdir(exist_ok=True)
    STORE.write_text(json.dumps(sessions, indent=2), encoding="utf-8")


def lookup(chat_id: str, user: str, loaded_at: str) -> tuple[str | None, float, str | None]:
    """Return the session to resume and what it has cost so far, or a fresh start with a note on why."""
    saved = load().get(chat_id)
    if not saved:
        return None, 0.0, None
    if saved["user"] != user:
        raise NotOwner(chat_id)
    if saved["loaded_at"] != loaded_at:
        return None, 0.0, RELOADED
    # Claude Code deletes old transcripts, after 30 days by default.
    if not any(SESSION_STORE.glob(f"projects/*/{saved['session_id']}.jsonl")):
        return None, 0.0, EXPIRED
    return saved["session_id"], saved["spent"], None
