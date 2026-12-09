# Agent SDK and MCP

Day 4 · Agent SDK and MCP

Today your day 3 code becomes tools Claude calls itself: it looks at tables, checks spellings and runs as many queries as it needs.

Wed 9 Dec · Module 4 · 1-hour session, then tasks

## Where we left off

Day 3's code runs Claude's SQL. But it runs **one query, chosen before seeing any data**.

**By the end you can**

- Describe a tool so Claude picks it and fills in its input correctly.
- Serve your tools from an MCP server inside the app, and allow only them.
- Return tool errors that Claude can fix by itself.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | Tools by hand | **Agent SDK and MCP** | Guardrails | PII masking | Subagents | Sessions and memory | Capstone | Capstone |

## One blind query can't match the manager's words to the data

*The problem*

| Who | Message | Note |
|---|---|---|
| user | How much did the web store sell in womens wear last month? | |
| assistant | `… WHERE department = 'womens wear' AND location_name = 'web store'` | the data says Womenswear and Web |
| user | It says zero. | |

- The data spells it Womenswear, and the web store is a location type, not a name.
- Claude can't look before it writes, so a filter on the manager's words finds nothing.

## Claude calls your tools itself, through an MCP server in the app

*What it is*

1. **Claude**: decides it needs to look or query
2. **tool_use**: describe_table · sample_values · run_query
3. **MCP server**: your Python functions, inside the app
4. **tool_result**: back to Claude, which decides the next step

- MCP is a standard way to offer tools to a model. Here the server is just Python in the same process.
- Claude now runs day 1's loop on your warehouse: think, act, observe, until it can answer.

## Tools let Claude look before it answers

*Why it matters*

**Day 3: your code decides**

- One query per question
- Written before seeing any data
- schema.md can drift from the database

**Day 4: Claude decides**

- As many queries as the question needs
- Checks tables and spellings first
- describe_table reads the real database

- The obvious shortcut, a bigger prompt with every table, still can't show what values look like.
- `describe_table` replaces `schema.md`: the database describes itself, so nothing drifts.

## A tool's description is how Claude decides to call it

*How it works · Part A · Describe the tools*

`agent/tools.py`

```python
@tool(
    "run_query",
    "Run one read-only SELECT on the warehouse and get back at most 100 rows. Use it for every number in "
    "your answer, and aggregate in SQL instead of fetching raw rows.",
    {"sql": Annotated[str, "One PostgreSQL SELECT, naming tables with their schema, such as gold.fact_sales"]},
    READ_ONLY,
)
async def run_query(args):
    sql = args["sql"]
    ...
```

- The description says what it does, what it returns, and when to use it.
- `Annotated` describes each input, so Claude fills it in the way your code expects.
- Day 3's notes on what run_query must say end up right here.

## Three tools: look at the tables, check the labels, run the query

*How it works · Part A · Describe the tools*

| describe_table | sample_values | run_query |
|---|---|---|
| With no table, lists every table; with one, its columns and types. | Up to 20 distinct values of a column, to check a spelling. | One read-only SELECT, at most 100 rows back. |
| `10 columns` | `Accessories, Footwear, Kids…` | `2 rows` |

- Each output starts with a one-line summary, which the chat shows as the step's result.
- `sample_values` puts names into SQL text, so it accepts plain names only.

## @tool turns the inputs into a schema, the form Claude fills in

*How it works · Part A · Describe the tools*

`sample_values: the input schema Claude sees`

```json
{
  "type": "object",
  "properties": {
    "table": {"type": "string", "description": "A table such as gold.dim_item"},
    "column": {"type": "string", "description": "A column in that table"}
  },
  "required": ["table", "column"]
}
```

Each `Annotated` input becomes a typed, described property, and is marked `required`.

`describe_table` writes its schema by hand and leaves `table` out of `required`, so Claude may skip it.

The schema guides Claude; your code still checks each input, as `sample_values` does with plain names.

## A short tool list gets better picks

*How it works · Part A · Describe the tools*

| Few tools, clear jobs | One tool, two jobs | Many similar tools |
|---|---|---|
| Claude picks the right one reliably. | Jobs that differ by one option belong in one tool. | Picks get worse, however good the descriptions. |
| `Three warehouse tools, and nothing else` | `describe_table with no table lists them all` | `A tool per table would mean one per table` |

- Steer which tool Claude picks with the descriptions and the prompt.
- Jobs that really differ go to separate agents instead: day 7.

## Only the warehouse tools can run

*How it works · Part B · Serve them over MCP*

`agent/answer.py`

```python
server = create_sdk_mcp_server(tools.SERVER, tools=tools.make_tools(turn))
options = ClaudeAgentOptions(
    system_prompt=SYSTEM_PROMPT,
    tools=[],
    mcp_servers={tools.SERVER: server},
    allowed_tools=[f"mcp__{tools.SERVER}__*"],
    permission_mode="dontAsk",
    setting_sources=[],
    max_turns=20,
)
```

`create_sdk_mcp_server` serves the tools inside the app; `mcp_servers` hands them to Claude.

`tools=[]` keeps every built-in tool off. The query rules and metrics are still pasted into the brief; only the schema moved to a tool.

`allowed_tools` approves `mcp__warehouse__*`; with `dontAsk`, anything else is refused.

`max_turns` caps the loop now that Claude chooses how many steps to take.

## The tools put the main query's rows under the answer

*How it works · Part B · Serve them over MCP*

`agent/tools.py`

```python
def make_tools(turn: Answer) -> list:
    """Make this question's tools; run_query puts the main query's rows on `turn` for the table under the answer."""
    ...
        if "fact_sales" in sql.lower():
            turn.rows = rows
        return reply(f"{len(rows)} rows", rows)

    return [describe_table, sample_values, run_query]
```

- The tools are made per question, so they can fill in that question's answer.
- There is no Show SQL any more: Claude may run several queries, and each one is a run_query step with its SQL and rows.
- Claude often runs a small check query after the main one, so the table keeps the last query on sales.

## An error says what went wrong and what to try instead

*How it works · Part C · Errors Claude can fix*

`agent/tools.py`

```python
def error(message: str, hint: str) -> dict:
    """Return an error Claude can act on: what went wrong, and what to try instead."""
    return {"content": [{"type": "text", "text": f"Error: {message}\nHint: {hint}"}], "is_error": True}

if not rows:
    return error(f"there is no table called {table}", "Call describe_table with no table to list the tables.")
```

- `is_error` marks the result as failed, so Claude treats it as something to fix.
- The hint names the next tool to call, so Claude recovers in one step.

## Call the tools from a script before giving them to Claude

*How it works · Part C · Errors Claude can fix*

`test_tools.py, a scratch script`

```python
async def main():
    describe_table, sample_values, run_query = make_tools(Answer())
    print(await describe_table.handler({}))
    print(await sample_values.handler({"table": "gold.dim_location", "column": "location_type"}))
    print(await run_query.handler({"sql": "SELECT COUNT(*) AS sales_lines FROM gold.fact_sales"}))

asyncio.run(main())
```

- Each result starts `6 tables`, `2 values` and `1 rows`, with 598,926 sales lines: every tool works, with no model and no cost.
- If a tool breaks here, fix the tool. Claude can't fix your code.

## Every bad input gets an error with a way forward

*How it works · Part C · Errors Claude can fix*

| Call | What comes back |
|---|---|
| describe_table(gold.orders) | Error: there is no table called gold.orders · Hint: call describe_table with no table |
| sample_values(gold.dim_item; DROP TABLE x, department) | Error: table and column must be plain names |
| run_query(SELECT dept FROM gold.dim_item) | Error: column "dept" does not exist · Hint: describe_table shows the real columns |

- Real replies from calling the day 4 tools directly.
- None of them crashes the app; each one tells Claude what to do next.

## The web store question again: Claude looked first, then answered

*In our app*

| Step | Output |
|---|---|
| Act | describe_table → 6 tables, then dim_item, dim_location, fact_sales |
| Act | sample_values(gold.dim_item, department) → 5 values |
| Act | sample_values(gold.dim_location, location_type) → 2 values |
| Act | run_query: the last load → data runs to 2 November, so last month is October |
| Act | run_query: Womenswear at the Web store, September and October |
| Answer | The web store sold Rs 5,570,223.90 of Womenswear in October 2026, up 44.6% on September. · 13 steps · $0.097 |

- It found the real spellings before filtering, and read "last month" from the load log.
- Every step shows in the chat with its full input and output.

## Only the prompt stops a DELETE today

*Watch out*

1. **Trusting `readOnlyHint`**
   It's a hint Claude sees, not a lock. `run_query` would still run a DELETE. Day 5 locks it.
2. **Letting column names become headings unchecked**
   Claude named columns `ww_net` and `d1`. Ask for plain names and only the columns the answer needs.
3. **Putting user input into SQL text**
   `sample_values` builds SQL from names, so it lets through plain identifiers only.
4. **Rewording the prompt when Claude skips a tool**
   Claude chooses from the descriptions, so fix the tool's description first.
5. **Raising `max_turns` until it stops**
   It's a safety net. A loop that hits it is lost; read its steps instead.

## Claude explores and queries with tools you describe

*Remember*

1. A tool's description and input notes are how Claude picks it and fills it in.
2. `@tool` functions on an in-app MCP server; only `mcp__warehouse__*` and reading the docs can run.
3. Errors come back with `is_error` and a hint, so Claude fixes them itself.

## Required: let Claude explore and query by itself

*Your tasks*

**By the end of today, Claude finds tables, checks spellings and runs its own queries through your tools.**

1. Turn day 3's code into `describe_table`, `sample_values` and `run_query` with `@tool`, each well described.
2. Serve them with `create_sdk_mcp_server` and remove the pipeline.
3. Allow only `mcp__warehouse__*`, in `dontAsk` mode, with no built-in tools; `schema.md` leaves the prompt.
4. Return errors with `is_error` and a hint.

**Done when**

- Words that don't match the data's spelling still find the right rows
- Nothing outside the allowed tools can run
- Each tool call shows as a step with its input and output

**Start from**

Your day 3 work, or the `day-03` branch

## Optional: done early? Try these

*Your tasks*

1. **A standalone MCP server**
   Serve the same tools over stdio and use them from Claude Code.
2. **A `lookup_metric` tool**
   Return one definition from `metrics.md`, and show it under the answer.

## Only the prompt stops a DELETE

*Next*

Claude can run any SQL it writes, and nothing but a polite rule says it must be a SELECT. Day 5 puts locks in code.

Day 5 · Guardrails →
