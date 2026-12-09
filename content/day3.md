# Tools by hand

Day 3 · Tools by hand

Today the answers become real numbers: your code runs Claude's SQL on your own warehouse and sends the rows back.

Tue 8 Dec · Module 3 · 1-hour session, then tasks

## Where we left off

Day 2's agent writes SQL from the docs. **Nobody runs it**, so the manager still gets a query, not a number.

**By the end you can**

- Run Claude's SQL in your own code and send the rows back for an answer.
- Send a failed query's error back so Claude can fix it.
- Say what a run_query tool would need to tell Claude.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | **Tools by hand** | Agent SDK and MCP | Guardrails | PII masking | Subagents | Sessions and memory | Capstone | Capstone |

## A query is still not an answer

*The problem*

| Who | Message | Note |
|---|---|---|
| user | Which department sold the most in Q3 2026? | |
| assistant | `Net Sales by today's department for 1 July to 30 September 2026. The query isn't run yet.` | day 2's best |

- The manager wanted a department and a number, not SQL to paste somewhere.
- Somebody has to run the query and read the result back to Claude.

## Claude asks, your code runs, and the result goes back

*What it is*

1. **Claude**: writes the SQL, as day 2's JSON
2. **Your code**: runs it on the warehouse
3. **Back to Claude**: the rows, or the database's error
4. **Claude**: answers from the rows, or fixes the SQL

- This is the tool loop by hand: the request, the run and the result are all in your code.
- The result goes back in the same session, so Claude still sees the question and its own SQL.

## A number Claude reads is better than a number Claude remembers

*Why it matters*

**Without the rows**

- Claude can only describe the query
- or guess a number that looks right
- and the manager can't tell which

**With the rows**

- Claude answers from the warehouse's own result
- a wrong query fails loudly instead
- and every number has a source

- The prompt now says every number must come from the rows, with the reason: a guess looks just as certain.
- An error is useful: it tells Claude exactly what to fix.

## One function runs one query and returns plain rows

*How it works · Part A · Run the SQL*

`agent/db.py`

```python
def run(sql: str) -> list[dict]:
    """Run one query and return at most MAX_ROWS rows."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute(sql)
        columns = [c.name for c in cur.description]
        return [dict(zip(columns, map(plain, row))) for row in cur.fetchmany(MAX_ROWS)]
```

`DATABASE_URL` points at your own Gold layer from Module 2, or the seeded copy until you set it.

At most `MAX_ROWS` (100) rows come back, because Claude reads every one.

`plain` turns decimals and dates into numbers and text that JSON can carry.

## The outcome becomes the next message for Claude

*How it works · Part A · Run the SQL*

`agent/answer.py`

```python
try:
    rows = db.run(out.sql)
except psycopg.Error as error:
    problem = str(error).strip().splitlines()[0]
    prompt = f"The query failed with this error: {problem}. Fix the SQL and reply again in the same format."
    continue

turn.sql, turn.rows = out.sql, rows
options.output_format, options.resume = None, session_id
prompt = f"The query returned these rows:\n{json.dumps(rows)}\nAnswer in one to three sentences, using only these numbers."
```

- An error goes back as the database wrote it, so Claude can fix the exact thing.
- Your code runs the query, so it isn't a step: the steps show only Claude's work.
- Rows go back with one instruction: answer only from these numbers.

## Errors loop back up to three times; rows get one answer

*How it works · Part B · Rows back, or errors back*

`agent/answer.py`

```python
for _ in range(1 + RETRIES):
    options.resume = session_id
    async for message in query(prompt=prompt, options=options):
        ...
    try:
        rows = db.run(out.sql)
    except psycopg.Error as error:
        prompt = f"The query failed with this error: {error}. Fix the SQL and reply again in the same format."
        continue
    ...
else:
    turn.text = f"I couldn't get a query that works: {problem}."
```

- A failed query sends the loop round again, in the same session.
- `resume` with the last `session_id` continues that session, so Claude sees its own SQL and what went wrong. The next chat question still starts fresh until day 8.
- After three retries the loop's `else` says so, instead of looping forever.
- With rows, `output_format` is switched off, so Claude answers in plain sentences.

## A wrong column comes back as an error, and the next query works

*How it works · Part B · Rows back, or errors back*

| Step | Output |
|---|---|
| Act | your code runs the first query |
| Observe | column "f.net_amount" does not exist |
| Think | Fix the column and reply again |
| Act | your code runs the fixed query |
| Observe | one row |
| Answer | Womenswear's net sales in Q3 2026 were Rs 66,999,537.10. · $0.040 |

- The error was forced for the demo, and Claude's second query was right.
- The SDK messages panel shows the error going back and the new SQL coming in.

## A failed query goes back for a fix; an empty result is an answer

*How it works · Part B · Rows back, or errors back*

**The query failed**

- `column f.net_amount does not exist`
- Your code sends the error back
- Claude fixes the SQL and tries again

**The query found nothing**

- Transactions in December 2026: 0 rows
- Your code sends the empty rows back
- "No transactions dated December 2026", with no retry

- Retrying an empty result wastes a turn, and can tempt Claude into a looser query that finds something.
- Day 4's tools add a hint to every error, so Claude knows what to try next.

## The rows also become the table under the answer

*How it works · Part C · Answers from the rows*

| Region | Net sales | Contribution % |
|---|---|---|
| Central | 81,788,533 | 65.8% |
| West | 25,236,435 | 20.3% |
| East | 17,183,315 | 13.8% |

- October 2026 by region, from the reference run: the chat draws `turn.rows` as this table.
- Columns ending in `_pct` show as percentages, so the prompt asks for them out of 100.

## A run_query tool would need to say what your code knows

*How it works · Part C · Answers from the rows*

1. **What it does**
   Runs one read-only SELECT on the warehouse.
2. **What it returns**
   At most 100 rows, as JSON.
3. **What to send**
   One PostgreSQL SELECT, naming tables with their schema.
4. **What an error looks like**
   The database's message, and a hint on what to check.

- Today your code decides when to run a query. Tomorrow Claude decides, so the tool must explain itself.
- Write this down: it becomes day 4's tool description.

## The department question again, answered from your warehouse

*In our app*

| Who | Message | Note |
|---|---|---|
| user | Which department sold the most in Q3 2026? | |
| assistant | `Womenswear sold the most in Q3 2026, with Net Sales of Rs 66,999,537.10. Menswear was next at Rs 51,820,550.85, then Kids at Rs 49,110,673.70.` | 3 docs read · 5 rows · $0.035 |

- Real numbers from the seeded warehouse; on your own Gold layer they are yours.
- Every number in the answer is in the rows under it.

## Your code chose the query, so it can only ever run one

*Watch out*

1. **Sending raw database types back**
   Decimals and dates don't fit JSON. Turn them into plain numbers and text first.
2. **Retrying without a limit**
   A query that can't work will loop forever. Stop after three and say so.
3. **Expecting a second look at the data**
   Claude writes one query before seeing any rows. It can't explore or check a value's spelling. That's day 4.
4. **Expecting your code to stop a bad query**
   Nothing checks the SQL today: the read-only role refuses writes, and errors go back to Claude. Day 5 adds proper guards.

## Claude asks, your code runs, the result goes back

*Remember*

1. Your code runs Claude's SQL on your own Gold layer and sends the rows back in the same session.
2. A failed query's exact error goes back, up to three times, so Claude can fix it.
3. A run_query tool would have to say what it does, what it returns, what to send and what an error looks like.

## Required: real numbers from your own warehouse

*Your tasks*

**By the end of today, your chat answers with numbers from your own Module 2 Gold layer.**

1. Point `DATABASE_URL` at your own Gold layer and write `db.run`.
2. Run Claude's SQL, and send the rows back in the same session for a short answer.
3. Send a failed query's error back, and stop after three retries.
4. Write down what a `run_query` tool would need to tell Claude.

**Done when**

- Answers give the right numbers on your own database
- A bad query is retried and never crashes the app
- The rows show as a table under the answer

**Start from**

Your day 2 work, or the `day-02` branch

## Optional: done early? Try these

*Your tasks*

1. **The same loop on the raw API**
   Define run_query as a tool, read `tool_use`, send `tool_result`, and stop on `stop_reason`.
2. **A second query when the first isn't enough**
   Let Claude ask for one more query before it answers, and see what that costs.

## One query, chosen before seeing any data

*Next*

Claude still can't look at a table or check how a label is spelled. Day 4 gives it its own tools, so it explores and queries by itself.

Day 4 · Agent SDK and MCP →
