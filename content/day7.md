# Subagents

Day 7 · Subagents

Today reports go to a specialist: a subagent that writes from the exact rows, and nothing else.

Mon 14 Dec · Module 7 · 1-hour session, then tasks

## Where we left off

Days 1 to 6 built one careful agent. It finds the data **and** writes the answer, and its reports come out uneven.

**By the end you can**

- Say what a subagent is, and when one is worth the extra call.
- Build a report-writer subagent with a full brief, and check its numbers in the main agent.
- Return typed errors, so the main agent knows what kind of thing went wrong.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | Tools by hand | Agent SDK and MCP | Guardrails | PII masking | **Subagents** | Sessions and memory | Capstone | Capstone |

## One agent juggling queries and prose writes uneven reports

*The problem*

| Who | Message | Note |
|---|---|---|
| user | Summarise Q3 2026 by region. | |
| assistant | `Central did well, around two thirds of sales. West and East were smaller. Discounts were similar.` | no figures, no period, nothing to watch |

- After many queries, the write-up gets whatever attention is left.
- A report needs its own rules: the headline, the mover, what fell, what to watch, every number exact.

## A subagent is a second agent with its own brief and nothing else

*What it is*

1. **Main agent**: queries the warehouse and gets the rows
2. **Agent tool**: hands over the question, the period and the exact rows
3. **Report writer**: its own prompt, no tools, starts empty
4. **Main agent**: checks every number against the rows, then answers

- The writer sees only what it is handed, so it can't wander off or query anything.
- To the main agent, the writer is one more tool call and one more result.

## A subagent is worth it when the job has its own rules

*Why it matters*

**Not worth it**

- A one-sentence answer
- a job the main brief already covers
- anything that needs the warehouse

**Worth it**

- A report with its own shape
- a brief that would crowd the main prompt
- work on rows already fetched

- Every handover is another model call, with its own time and cost.
- A short answer stays with the main agent; only summaries and reports go to the writer.

## The writer's brief: only these rows, four sentences, or an error

*How it works · Part A · Write the brief*

`agent/prompts.py`

```python
REPORT_WRITER_PROMPT = """You write short sales reports for store managers.
You are given the question, the period and the exact rows from the warehouse. Use only those rows:
never add a number that isn't in them, because you have no other way to check it.
Write four sentences at most: the headline, the biggest mover, anything that fell, and one thing worth
watching. Money in Rs with thousands separators, percentages to one decimal place.
If there are no rows, or they don't cover the period asked about, write no report. Reply with one line
instead, in the form "error empty_period: <what is missing>" or "error wrong_period: <what you got>"."""
```

- Only the rows it is given, with the reason: it has no way to check anything else.
- A fixed shape, so every report reads the same way.
- A typed error line instead of a report when the rows can't support one.

## The report writer is one focused Claude call

*How it works · Part A · Write the brief*

`the first required task`

```python
async def write_report(question: str, period: str, rows: list[dict]) -> str:
    options = ClaudeAgentOptions(system_prompt=REPORT_WRITER_PROMPT, tools=[], setting_sources=[], max_turns=1)
    brief = f"Question: {question}\nPeriod: {period}\nRows:\n{json.dumps(rows)}"
    async for message in query(prompt=brief, options=options):
        if isinstance(message, ResultMessage):
            report = message.result
    return report
```

- One call, no tools, one turn: the brief and the rows go in, a report comes out.
- Get this right first; part B turns the same brief into a subagent.
- On the Q3 2026 rows it wrote four sentences from the three rows alone, for under a cent.

## The brief carries the question, the period and the exact rows

*How it works · Part A · Write the brief*

`what the writer was handed`

```text
Question: Summarise Q3 2026 by region.
Period: 1 July to 30 September 2026
Rows:
[{"region": "Central", "net_sales": 170308035.15},
 {"region": "West", "net_sales": 51288442.55},
 {"region": "East", "net_sales": 36537624.85}]
```

Labels travel with the numbers, so 170,308,035.15 is Central's and nobody has to guess.

Hand over the goal and the period, not the steps; the writer's prompt already holds the rules.

Its report: Central at 66.0% of Rs 258,134,102.55, then West and East, and nothing it couldn't see.

## The writer is an AgentDefinition the main agent can call

*How it works · Part B · Hand it over*

`agent/answer.py`

```python
REPORT_WRITER = AgentDefinition(
    description="Writes a short sales report for a manager. Give it the question, the period and the exact rows.",
    prompt=REPORT_WRITER_PROMPT,
    tools=[],
)

# in the options:
tools=["Agent"],
agents={"report-writer": REPORT_WRITER},
allowed_tools=["Agent", f"mcp__{tools.SERVER}__*"],
env={"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
```

- The description tells the main agent when to call it and what to hand over.
- `tools=[]`: the writer can't query, read or run anything.
- The `Agent` tool is how the main agent calls it, so it must be allowed.
- The `env` line makes the main agent wait for the report; otherwise the writer runs in the background.

## The main agent's brief says when to delegate and what to check

*How it works · Part B · Hand it over*

1. **When**
   Any summary, report or overview of a period, however few the rows: get the totals with run_query, then hand the question, the period and the exact rows to the writer. Never write it yourself.
2. **Check**
   Check every number in its report against the rows; fix or remove any that don't match, because the writer never sees the data.
3. **On an error**
   If it replies with an error line, don't write a report yourself; tell the manager what was missing.

- Three rules added to the main prompt, each with its reason.

## With no rows, the writer sends a typed error instead of a report

*How it works · Part C · Typed errors*

| Step | Output |
|---|---|
| Act | delegate(report-writer) · Summarise Q1 2024 by region · rows: (no rows) |
| Observe | error empty_period: no rows returned for 1 Jan 2024 to 31 Mar 2024 (Q1 2024 by region) |
| Answer | No report: the warehouse has no sales for that period. |

- A test that called the writer with no rows: it wrote no report, just the error line.
- In a normal run the main agent noticed first: the data starts on 1 Jan 2025.

## The tools type their errors too, because each kind needs a different fix

*How it works · Part C · Typed errors*

| Kind | When | What to try |
|---|---|---|
| validation | A wrong table, column or name | Fix the SQL; describe_table shows the real names |
| timeout | The query ran past 10 seconds | Aggregate more in SQL, or narrow the period |
| permission | A table the read-only role can't read | Only the gold tables and the load log can be read |

- `Error (timeout): …` tells Claude not to retry the same query.
- The kind is the first word Claude reads, so it picks the right next step.

## A failed helper returns a clear error, never silence

*How it works · Part C · Typed errors*

1. **Never an empty success**
   An empty report looks like nothing went wrong. Send `error empty_period: …` instead.
2. **"It failed" is not "nothing found"**
   Zero rows is an answer; a query that broke is an error. Say which one it was.
3. **Say what was missing**
   The error names it, so the main agent can tell the manager instead of guessing.

- Given no rows for Q3 2027, the one-call writer replied: "error empty_period: no rows were returned for Q3 2027..."

## The main agent splits the work and checks every result

*How it works · Part D · Split and check*

1. **Split**: decide which rows the report needs
2. **Query**: run_query gets them
3. **Hand over**: the writer gets the question, the period and the rows
4. **Check**: every number in the report is in the rows

- A gap in the report means the split was wrong: hand over the missing rows, don't patch the prose.
- The main agent is the only one that sees both the data and the report, so the check is its job.

## Fixed steps for a predictable job, a flexible plan for an open question

*How it works · Part D · Split and check*

**Fixed steps**

- "Summarise Q3 2026 by region"
- query the totals, then hand them to the writer
- the same path every time, easy to check

**Flexible plan**

- "Why did East fall in September?"
- Claude picks the next query from what it finds
- more calls and cost, harder to check

- Write the fixed steps into the brief when the job is predictable.
- Let Claude plan only when the question is open, and expect to check more.

## The region summary again: queried by one agent, written by another

*In our app*

| Step | Output |
|---|---|
| Act | run_query · net sales, transactions, units, basket and discount by region, Q3 2026 |
| Observe | 3 rows |
| Act | delegate(report-writer) · the question, the period and the 3 rows |
| Observe | Central led Q3 2026 with net sales of Rs 170,308,035, a 66.0% contribution... |
| Answer | Central was the biggest region by far at Rs 170,308,035 (66.0%), then West Rs 51,288,443 and East Rs 36,537,625. · 10 steps · $0.161 |

- Every number in the report is in the rows, and the table under the answer shows them.
- The delegate step opens to show exactly what the writer was handed.

## Hand over the rows, not the job

*Watch out*

1. **Giving the writer the warehouse tools**
   It starts querying on its own, and the main agent can no longer check the numbers.
2. **Handing over a summary of the rows**
   The writer can only be as exact as what it's given. Hand over the rows themselves.
3. **Showing the SDK's framing as the step's result**
   The SDK wraps a subagent's reply in a note. Show the reply that follows it.
4. **Letting the writer run in the background**
   Claude Code's default. The step returns "Async agent launched", and the main agent writes the report itself.

## A specialist with its own brief, checked by the main agent

*Remember*

1. A subagent has its own brief and sees only what it's handed; use one when a job has its own rules.
2. The report writer is an AgentDefinition with no tools, and the main agent checks its numbers.
3. Typed errors, from the writer and the tools, tell the main agent what kind of thing went wrong.

## Required: reports through a report writer

*Your tasks*

**By the end of today, report requests go to a writer with its own brief, and its numbers are checked.**

1. Write the report writer as one focused call first: the brief, the rows in, a report out.
2. Turn it into an SDK subagent with `AgentDefinition`, no tools, and allow the `Agent` tool.
3. Add the main agent's rules: when to delegate, check every number, and what to do on an error.
4. Return typed errors from the writer and from the tools.

**Done when**

- The report writer is used, and its numbers match the warehouse
- An empty period gives a typed error, not a made-up report

**Start from**

Your day 6 work, or the `day-06` branch

## Optional: done early? Try these

*Your tasks*

1. **A data-checker subagent**
   A second specialist that re-runs the totals and confirms the report before it's shown.

## Every question still starts fresh

*Next*

Each question is a new session, so "And last month?" has nothing to follow. Day 8 saves each chat's session, keeps it private and starts fresh when the data changes.

Day 8 · Sessions and memory →
