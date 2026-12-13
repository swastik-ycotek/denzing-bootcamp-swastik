"""Run one query on the Snowflake warehouse and return plain rows."""

import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import snowflake.connector

ROOT = Path(__file__).resolve().parent.parent
MAX_ROWS = 50
TIMEOUT_SECONDS = 10


def plain(value):
    """Turn decimals and dates into numbers and text that JSON can carry."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        # Read the key ourselves: a key mounted from Windows looks world-writable, and private_key_file refuses it.
        private_key=(ROOT / os.environ["SNOWFLAKE_PRIVATE_KEY_FILE"]).read_text(),
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        session_parameters={"QUERY_TAG": "retail-agent", "STATEMENT_TIMEOUT_IN_SECONDS": TIMEOUT_SECONDS},
        enable_server_session_keep_alive_auto_detection=False,
    )


def run(sql: str) -> list[dict]:
    """Run one query and return at most MAX_ROWS rows, with lowercase column names."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute(sql)
        columns = [c.name.lower() for c in cur.description]
        return [dict(zip(columns, map(plain, row))) for row in cur.fetchmany(MAX_ROWS)]


def loaded_at() -> str:
    """Return when any GOLD table last changed, which moves every time the data is loaded."""
    return run("SELECT MAX(last_altered) AS loaded_at FROM INFORMATION_SCHEMA.TABLES WHERE table_schema = 'GOLD'")[0]["loaded_at"]
