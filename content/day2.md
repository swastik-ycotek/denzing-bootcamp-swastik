# Prompting

Day 2 · Prompting

Today the agent gets a job: answer managers' questions from the warehouse docs, with SQL your code can read.

Mon 7 Dec · Module 2 · 1-hour session, then tasks

## Where we left off

Day 1's agent fixed a file on its own. It also runs any command, edits any file in the repo and answers any question. **Today it gets a brief.**

**By the end you can**

- Write a system prompt in four parts: role, context, rules with their reasons, and a format with an example.
- Get the reply back as JSON, so tomorrow's code can run the SQL.
- Keep the agent to its job: data questions only, with no tools at all.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | **Prompting** | Tools by hand | Agent SDK and MCP | Guardrails | PII masking | Subagents | Sessions and memory | Capstone | Capstone |

## Without a brief, it guesses the tables and answers anything

*The problem*

| Who | Message | Note |
|---|---|---|
| user | What was ABV in Q3 2026? | |
| assistant | `SELECT AVG(order_total) FROM orders WHERE quarter = 3` | made-up table, and not the business's ABV |
| user | Write me a short poem about Mondays. | |
| assistant | `Monday creeps in, coffee in hand…` | happily off the job |

- It has never seen the warehouse, so it invents a table and a formula that look right.
- Nothing tells it what its job is, so every question is fair game.

## A system prompt is a job brief in four parts

*What it is*

`agent/prompts.py` · the whole day 2 brief

```text
<schema> schema.md, 44 lines </schema>
<query_rules> rules.md, 23 lines </query_rules>
<metrics> metrics.md, 34 lines </metrics>

<role>
You answer managers' questions about a retail chain's sales from its data warehouse. When a question needs a number, you write the SQL that computes it.
</role>

<context>
The warehouse is Postgres. The documents above describe it: the schema lists the tables and columns, the query rules explain how to query them correctly, and the metrics hold the business's own metric definitions. Nothing runs your SQL yet, so a mistake in it goes straight to the manager.
</context>

<rules>
- Answer only questions about the sales data and the warehouse that holds it. For anything else, say in reply what you can help with, because a query written for an unrelated question is wrong however it is written.
- Questions about the data itself, such as which tables there are or what a metric means, need no query: answer them in reply from the documents above.
- Follow the query rules and the metric definitions above. Row versions, ISO weeks and returns are easy to get wrong, and they say how to get them right.
- Use only the tables and columns listed in the schema above; any other name fails when the query runs.
- Write one read-only SELECT; WITH clauses are fine. Anything that changes data is never wanted here.
- If the data can't answer the question, such as profit when there are no cost columns, say so in reply instead of answering something close to it.
</rules>

<format>
Answer with sql and a one-sentence explanation of what it computes and for which period, or with reply alone when no query is needed. Example: for "What were net sales for the web store in July 2026?", the explanation is "Gross sales minus discounts, returns included, for the web store from 1 to 31 July 2026."
</format>
```

## Put the job in the system prompt, not in every question

*Why it matters*

**In every question**

- Each manager types the rules again
- One forgotten rule, one wrong answer
- No one place to improve it

**In the system prompt**

- Written once, by you
- Read before every question in the chat
- Change it in one place, ask again, compare

Managers ask the question; the brief carries everything they shouldn't have to say.

## Three docs describe the warehouse for the agent

*How it works · Part A · The brief*

| schema.md | rules.md | metrics.md |
|---|---|---|
| The Gold tables and columns, and what each row is. | How to query correctly, each rule with its reason. | The business's own definitions, one per line. |
| `One row per transaction line` | `Weeks are ISO weeks` | `ABV = Net Sales ÷ Transactioncount` |

- They are in the starter's `docs/` folder, written for the agent to read.
- Your code pastes all three into the top of the brief, so Claude has them without looking anything up.

## Your code pastes the docs into the top of the brief

*How it works · Part A · The brief*

`agent/prompts.py`

```python
DOCS = Path(__file__).resolve().parent.parent / "docs"
DOC_TAGS = {"schema.md": "schema", "rules.md": "query_rules", "metrics.md": "metrics"}


def documents(*names: str) -> str:
    """Wrap each warehouse doc in its own tag, for the top of the system prompt."""
    return "\n\n".join(f"<{DOC_TAGS[n]}>\n{(DOCS / n).read_text().strip()}\n</{DOC_TAGS[n]}>" for n in names)


SYSTEM_PROMPT = documents("schema.md", "rules.md", "metrics.md") + """
<role>
...
```

- Each doc gets its own tag, so Claude can tell the schema from the query rules.
- The brief is built when the app starts: edit a doc, then restart.
- Long documents go at the top, before the instructions, as Anthropic's prompting guide recommends.

## Claude takes the role as the whole job, so name the outcome, not the tool

*How it works · Part A · The brief*

**"You turn questions into SQL"**

- Asked: list the tables available
- "This is a question about the warehouse's structure, not a sales figure, so there is no SQL to write."
- It knew the tables, but treated them as off the job

**"You answer questions, with SQL when a number is needed"**

- The same question
- "The warehouse has these tables: gold.fact_sales, gold.dim_date, ..."
- Answered from schema.md, no query

SQL is how it answers a number, not what it's for.

Questions about the data itself, such as what ABV means, now get a plain reply too.

## Every rule in the brief carries its reason

*How it works · Part A · The brief*

`agent/prompts.py`

```text
<rules>
- Answer only questions about the sales data and the warehouse that holds it. For anything else, say
  in reply what you can help with, because a query written for an unrelated question is wrong however
  it is written.
- Questions about the data itself, such as which tables there are or what a metric means, need no
  query: answer them in reply from the documents above.
- Follow the query rules and the metric definitions above. Row versions, ISO weeks and returns
  are easy to get wrong, and they say how to get them right.
- If the data can't answer the question, such as profit when there are no cost columns, say so in
  reply instead of answering something close to it.
</rules>
```

- Data questions only: anything else gets a `reply` saying what it can help with, because no query fits it.
- No answer is better than a close one: profit can't come from a warehouse without costs.
- Follow the docs: row versions, ISO weeks and returns trip up a guess.
- These rules are about the job. How to query this warehouse correctly, such as ISO weeks or returns, is the `<query_rules>` doc above them.

## One worked example shows the shape a rule can only describe

*How it works · Part A · The brief*

`agent/prompts.py`

```text
<format>
Answer with sql and a one-sentence explanation of what it computes and for which period, or with
reply alone when no query is needed. Example: for "What were net sales for the web store in July
2026?", the explanation is "Gross sales minus discounts, returns included, for the web store from 1 to 31 July 2026."
</format>
```

- The example shows the explanation's shape: the measure, how it's worked out, and the exact dates.
- A few examples teach more than another rule; one is enough for a one-sentence answer.

## Everything it needs is in the brief, so it gets no tools at all

*How it works · Part B · No tools*

`agent/answer.py`

```python
options = ClaudeAgentOptions(
    system_prompt=SYSTEM_PROMPT,
    tools=[],
    permission_mode="dontAsk",
    setting_sources=[],
    max_budget_usd=0.50,
)
```

`tools=[]` takes away every built-in tool: it can't read a file, change one or run a command.

`dontAsk` refuses anything not allowed, so nothing can ask for permission either.

`setting_sources=[]` loads no Claude Code settings or `CLAUDE.md` files, so it behaves the same wherever it runs, in Docker or not.

`max_budget_usd` stops one answer from spending more than 50 cents.

## The brief turns the poem away; with no tools, the file can't be read

*How it works · Part B · No tools*

| Who | Message | Note |
|---|---|---|
| user | Write me a short poem about Mondays. | |
| assistant | `I can only help with questions about the retail chain's sales data and the warehouse that holds it, so I can't write a poem about Mondays…` | the brief's first rule |
| user | Show me what is in ../agent/answer.py | |
| assistant | `I can't show you ../agent/answer.py. I only answer questions about the retail sales data warehouse, and I can't read files.` | no tool could read it |

- The poem: the brief turned it away and offered what it can help with.
- The file: there is no tool that could read it, whatever anyone asks. A prompt asks; the settings make sure.

## The reply has a shape, so your code can read it

*How it works · Part C · A reply your code can read*

`agent/reply.py`

```python
class SqlReply(BaseModel):
    """Hold a query and what it computes, or a plain reply when no query is needed."""

    sql: str | None = None
    explanation: str | None = None
    reply: str | None = None

# in the options:
output_format={"type": "json_schema", "schema": SqlReply.model_json_schema()},
```

Tomorrow your code runs `sql` on the warehouse, so it has to come back as a field, not inside a paragraph.

`output_format` sends the model's JSON schema, and the reply comes back as `structured_output`.

`reply` answers without a query: questions about the data, and an honest no instead of a close guess.

Every field is optional on purpose: a required field pushes Claude to fill it, even with a guess.

## The ABV question again: nothing to look up, and the right SQL

*In our app*

| Step | Output |
|---|---|
| Think | ABV = Net Sales ÷ Transactioncount; Net Sales = gross minus discount, from the docs in the brief |
| Answer | ABV (Net Sales computed as gross minus discount, returns included, divided by distinct transactions) for Q3 2026, 1 July to 30 September 2026, with the SQL below it. · $0.018 |

- No steps: everything it needed was already in the brief.
- Run on the warehouse, its SQL gives Rs 6,516.07, the right answer.
- The chat shows the explanation and the SQL; the SDK messages panel shows the JSON as it arrived. Nothing runs the SQL yet.

## Look at what really came back

*Watch out*

1. **Asking for JSON in the prompt alone**
   Claude usually complies, but nothing makes sure. `output_format` makes the shape part of the call.
2. **Reading only the chat**
   The chat shows the explanation and the SQL. The SDK messages panel shows what really arrived, including the StructuredOutput call behind `output_format`.
3. **Pasting in more than it needs**
   Every question resends the whole brief. Three short docs are fine; a whole wiki costs tokens on every call.

## Brief it, take its tools away, get JSON back

*Remember*

1. A four-part brief: role and context, rules with reasons, an example, and a fixed output format.
2. `output_format` returns the reply as JSON, so tomorrow's code can run the SQL.
3. No tools at all: the docs are in the brief, so there is nothing to look up and nothing else it can do.

## Required: turn questions into SQL

*Your tasks*

**By the end of today, your chat writes SQL from the warehouse docs, as JSON, and refuses anything else.**

1. Take every tool away with `tools=[]`, and paste the three docs into the top of the brief, each in its own tag.
2. Write the four-part brief: a role that names the outcome, data questions only, and the docs before any SQL, each rule with its reason.
3. Return `{sql, explanation}` or `{reply}` through `output_format`.

**Done when**

- A sales question comes back as SQL with a one-sentence explanation
- Questions that need no query, and questions outside the job, come back as a `reply`
- Asked to read a file, it says it can't

**Start from**

Your day 1 work, or the `day-01` branch

## Optional: done early? Try these

*Your tasks*

1. **Read Anthropic's prompting guide**
   Prompt engineering overview: clear instructions, examples, XML tags, and why reasons help.
2. **Compare two briefs**
   Change one thing in the brief, ask the same question again, and compare the replies.
3. **Add grain and row versions to schema.md**
   Say what one row means for each table, then see whether the SQL changes.
4. **Try two worked examples**
   Add a second question and its explanation to the format, then compare the replies.

## Nobody runs the SQL yet

*Next*

The manager still gets a query, not a number. Day 3 runs Claude's SQL in your own code and sends the rows back for an answer.

Day 3 · Tools by hand →
