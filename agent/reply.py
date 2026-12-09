"""The shape of the agent's reply, so code can read the SQL out of it."""

from pydantic import BaseModel, Field


class SqlReply(BaseModel):
    """Hold a query and what it computes, or a plain reply when no query is needed."""

    sql: str | None = None
    explanation: str | None = None
    reply: str | None = None

