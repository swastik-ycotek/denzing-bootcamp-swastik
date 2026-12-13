"""The warehouse tools Claude calls itself, served by an MCP server inside the app."""

import asyncio
import json
import re
from typing import Annotated

import snowflake.connector
from claude_agent_sdk import ToolAnnotations, tool

from agent import db
from agent.guards import mask_text
from app.contract import Answer, Chart

SERVER = "warehouse"
READ_ONLY = ToolAnnotations(readOnlyHint=True)
PLAIN_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")


def reply(summary: str, payload: object) -> dict:
    """Start with a one-line summary, which the chat shows as the step's result, then the JSON."""
    return {"content": [{"type": "text", "text": f"{summary}\n{json.dumps(payload, ensure_ascii=False)}"}]}


def error(message: str, hint: str | None = None) -> dict:
    """Return an error Claude can act on: what went wrong, and what to try instead when the message alone doesn't say."""
    # Failed calls skip the PostToolUse mask, and Snowflake can quote a value back in its message.
    text = f"Error: {mask_text(message)}" + (f"\nHint: {hint}" if hint else "")
    return {"content": [{"type": "text", "text": text}], "is_error": True}


def plain_name(value: str) -> str | None:
    """Turn `gold.dim_item` or `DIM_ITEM` into DIM_ITEM, or None when it isn't a plain name."""
    name = value.strip().upper().removeprefix("GOLD.")
    return name if PLAIN_NAME.match(name) else None


async def run(sql: str) -> list[dict]:
    return await asyncio.to_thread(db.run, sql)


def make_tools(turn: Answer) -> list:
    """Make this question's tools; run_query puts the main query's rows on `turn` for the table under the answer."""

    @tool(
        "describe_table",
        "List the warehouse's tables with their row counts, or, given a table, its columns and their types as "
        "they are in the database right now. Use it to check a table or column name before writing SQL.",
        {
            "type": "object",
            "properties": {"table": {"type": "string", "description": "A table such as GOLD.DIM_ITEM; leave out to list every table"}},
        },
        READ_ONLY,
    )
    async def describe_table(args):
        if not args.get("table"):
            tables = await run(
                "SELECT table_name, row_count FROM INFORMATION_SCHEMA.TABLES WHERE table_schema = 'GOLD' ORDER BY 1"
            )
            return reply(f"{len(tables)} tables", tables)
        table = plain_name(args["table"])
        if not table:
            return error("the table must be a plain name, such as GOLD.DIM_ITEM", "Send one table name and nothing else.")
        columns = await run(
            "SELECT column_name, data_type FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE table_schema = 'GOLD' AND table_name = '{table}' ORDER BY ordinal_position"
        )
        if not columns:
            return error(f"there is no table called GOLD.{table}", "Call describe_table with no table to list the tables.")
        return reply(f"{len(columns)} columns", columns)

    @tool(
        "sample_values",
        "Get up to 20 distinct values of one column, to check how a label is spelled before filtering on it, "
        "such as a department name or a location type code.",
        {
            "table": Annotated[str, "A table such as GOLD.DIM_DEPT"],
            "column": Annotated[str, "A column in that table, such as DEPT_NM"],
        },
        READ_ONLY,
    )
    async def sample_values(args):
        table, column = plain_name(args["table"]), plain_name(args["column"])
        if not table or not column:
            return error("table and column must be plain names", "Send one table and one column, such as GOLD.DIM_DEPT and DEPT_NM.")
        try:
            rows = await run(f"SELECT DISTINCT {column} AS value FROM GOLD.{table} WHERE {column} IS NOT NULL ORDER BY 1 LIMIT 20")
        except snowflake.connector.Error as problem:
            return error(problem.msg if "snowflake" in problem.msg.lower() else f"Snowflake: {problem.msg}")
        values = [row["value"] for row in rows]
        return reply(f"{len(values)} values", values)

    @tool(
        "run_query",
        f"Run one read-only Snowflake SELECT on the GOLD schema and get back at most {db.MAX_ROWS} rows as JSON, "
        "with lowercase column names. Use it for every number in your answer, and aggregate in SQL instead of "
        "fetching raw rows. Run as many queries as you need, but set show to true on the one query whose rows "
        "answer the question: only those rows are displayed as the table under the answer. Leave show out for "
        "lookups and checks, such as the latest sale day or a label's spelling. A failed query returns Snowflake's "
        f"own error message. A query is stopped after {db.TIMEOUT_SECONDS} seconds: if one times out, don't run it "
        "again, aggregate more in SQL or narrow the period.",
        {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "One Snowflake SELECT, naming tables with their schema, such as GOLD.FCT_SALES"},
                "show": {"type": "boolean", "description": "True only for the query whose rows answer the question"},
            },
            "required": ["sql"],
        },
        READ_ONLY,
    )
    async def run_query(args):
        try:
            rows = await run(args["sql"])
        except snowflake.connector.Error as problem:
            return error(problem.msg if "snowflake" in problem.msg.lower() else f"Snowflake: {problem.msg}")
        if args.get("show"):
            # New rows would no longer match a chart drawn from the old ones.
            turn.rows, turn.chart = rows, None
        capped = ", cut off at the row cap" if len(rows) == db.MAX_ROWS else ""
        return reply(f"{len(rows)} rows{capped}", rows)

    @tool(
        "show_chart",
        "Draw a chart above the table under the answer. Use it whenever 3 or more rows show a trend over time, a "
        "ranking or a comparison across categories; never for a single number. The chart always uses the "
        "rows of the run_query call marked show=true, so x and y must be columns of those rows, and that query must "
        "run first. The chart draws the rows in order, so sort that query by time for a line, and largest first for "
        "a bar.",
        {
            "type": "object",
            "properties": {
                "type": {
                    "type": "string",
                    "enum": ["line", "bar"],
                    "description": "line for time (days, weeks, months, quarters), bar for categories (regions, departments, channels)",
                },
                "x": {"type": "string", "description": "The column along the bottom, such as month or region"},
                "y": {"type": "string", "description": "One numeric column to draw, such as net_sales"},
                "partial_last": {"type": "boolean", "description": "True when the last x is a period still in progress"},
            },
            "required": ["type", "x", "y"],
        },
        READ_ONLY,
    )
    async def show_chart(args):
        rows, kind, x, y = turn.rows or [], args["type"], args["x"].lower(), args["y"].lower()
        if kind not in ("line", "bar"):
            return error(f"there is no {kind} chart", "Use line for time and bar for categories.")
        if len(rows) < 2:
            return error(
                f"a chart needs at least 2 rows, and the query marked show=true returned {len(rows)}",
                "Run the query that answers the question with run_query and show=true first, or answer without a chart.",
            )
        missing = [name for name in (x, y) if name not in rows[0]]
        if missing:
            return error(f"the rows have no column {missing[0]}", f"Use the columns the rows have: {', '.join(rows[0])}.")
        values = [row[y] for row in rows if row[y] is not None]
        if not all(isinstance(v, (int, float)) for v in values):
            return error(f"{y} doesn't hold numbers", "Draw a numeric column, such as net_sales.")
        if any(v < 0 for v in values):
            return error(f"{y} has negative values, which the chart can't show", "Leave the answer as a table.")
        turn.chart = Chart(type=kind, x=x, y=[y], partial_last=bool(args.get("partial_last")))
        return reply(f"{kind} chart of {y} by {x}, {len(rows)} points", turn.chart.model_dump())

    @tool(
        "cite_metric",
        "Show the manager the definition of a metric your answer uses, listed under the answer as a definition "
        "used. Copy the name and the definition word for word from the metric definitions in your instructions; "
        "never write your own definition or change the wording, because the manager reads it as the business's own.",
        {
            "name": Annotated[str, "The metric's name as the metric definitions give it, such as ABV"],
            "definition": Annotated[str, "Its definition, copied word for word from the metric definitions"],
        },
        READ_ONLY,
    )
    async def cite_metric(args):
        citation = f"{args['name'].strip()}: {args['definition'].strip()}"
        if citation not in turn.definitions:
            turn.definitions.append(citation)
        return reply(args["name"].strip(), "shown under the answer")

    @tool(
        "ask_user",
        "Ask the manager a short clarifying question with 2 or 3 choices, when the question could mean different "
        "things. The choices show as buttons, and a click sends that choice as the manager's next question, so each "
        "choice must be a complete question on its own, naming the metric and the period. "
        "Then end your turn with the clarifying question as your reply.",
        {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The clarifying question"},
                "choices": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "2 or 3 complete questions, such as: What were net sales in Q4 2026 so far?",
                },
            },
            "required": ["question", "choices"],
        },
        READ_ONLY,
    )
    async def ask_user(args):
        turn.choices = [str(choice).strip() for choice in args["choices"]][:3]
        return reply(
            f"{len(turn.choices)} choices shown",
            "End your turn now. Reply with only the clarifying question; the choices already show as buttons.",
        )

    return [describe_table, sample_values, run_query, show_chart, cite_metric, ask_user]
