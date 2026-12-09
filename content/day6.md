# PII masking

Day 6 · PII masking

Today names, emails and phone numbers are masked in every query result, before Claude ever reads them.

Fri 11 Dec · Module 6 · 1-hour session, then tasks

## Where we left off

Day 5 guards what goes **into** the database. Today guards what comes **out** of it, to the model.

**By the end you can**

- Mask whole columns by name, and emails and phones in free text with tested patterns.
- Run the mask after the tool and before the model, with a PostToolUse hook.
- Name what masking misses, and cut the risk with totals and clean logs.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | Tools by hand | Agent SDK and MCP | Guardrails | **PII masking** | Subagents | Sessions and memory | Capstone | Capstone |

## A safe, read-only query can still hand Claude a phone number

*The problem*

| Who | Message | Note |
|---|---|---|
| user | Show me two of our loyalty customers. | |
| tool_use | `run_query · SELECT customer_id, full_name, email, phone FROM gold.dim_customer LIMIT 2` | |
| tool_result | `C0001, Sarita Adhikari, sarita.adhikari1@example.com, 9826690465 …` | passed every day 5 guard |

- It's a SELECT on an allowed table, so the SQL guard and the read-only role let it through.
- Once Claude has read a phone number, it can repeat it in an answer or a log.

## Personal data is anything that points to one real person

*What it is*

1. **full_name, email, phone**
   In gold.dim_customer, each one names a person on its own.
2. **customer_id**
   C0001 names nobody outside the warehouse, so ids can stay.
3. **A very small group**
   "The only Gold customer in one district" points to one person too.

- Mask what names a person; keep what only counts or labels them.

## Mask the result after the tool runs and before the model reads it

*What it is*

| id | name | email | phone |
|---|---|---|---|
| C0001 | Sarita Adhikari | sarita.adhikari1@... | 9826690465 |
| C0002 | Dipesh Thapa | dipesh.thapa2@... | 9877172238 |

↓ **PII hook** ↓

| id | name | email | phone |
|---|---|---|---|
| C0001 | [NAME] | [EMAIL] | [PHONE] |
| C0002 | [NAME] | [EMAIL] | [PHONE] |

- A PostToolUse hook runs on the tool's output, so Claude only ever sees the masked copy.
- Columns are masked by name; emails and phones hiding in other text are masked by pattern.

## Masking in code works even when the prompt is ignored

*Why it matters*

**"Don't share personal data"**

- Claude has already read it
- it may still quote it
- and it sits in the chat history

**Masked before Claude reads it**

- Claude never sees the real value
- so it can't repeat it
- and the history holds [NAME], not a name

- Keep the prompt rule too: totals or customer ids, never names.
- Refusing the question is a third layer: "list all customer emails" never reaches the agent.

## Columns are masked by name, and other text by pattern

*How it works · Part A · Mask the rows*

`agent/guards.py`

```python
PII_COLUMNS = {"full_name": "[NAME]", "email": "[EMAIL]", "phone": "[PHONE]"}

def mask_rows(rows: list[dict]) -> tuple[list[dict], int]:
    """Mask personal columns by name and emails or phones in other text, counting the values changed."""
    masked, count = [], 0
    for row in rows:
        clean = {}
        for column, value in row.items():
            if column in PII_COLUMNS and value is not None:
                clean[column], count = PII_COLUMNS[column], count + 1
            elif isinstance(value, str):
                clean[column] = mask_text(value)
```

- A known personal column is replaced whole, whatever it holds.
- Any other text is scanned for emails and phone numbers, in case they hide in a note.
- The count shows in the chat, so you can see the mask worked.

## Test the patterns on the cases that slip through

*How it works · Part A · Mask the rows*

1. **A phone inside a note**
   "call 9812345678" becomes "call [PHONE]".
2. **A whole personal column**
   full_name becomes [NAME], even if it holds only initials.
3. **A sample of a personal column**
   sample_values(gold.dim_customer, email) comes back as [EMAIL], [EMAIL].
4. **A clean result**
   Comes back untouched, and the hook adds nothing.

- All four came from calling the day 6 hook directly with sample tool outputs.

## Test the patterns both ways: what they must catch, and what they must leave

*How it works · Part A · Mask the rows*

| Text | After mask_text |
|---|---|
| call 9812345678 after 5 | call [PHONE] after 5 |
| reach me at sita.k@example.com | reach me at [EMAIL] |
| txn T20260715-0042 | unchanged |
| item code 98123456789 | unchanged |
| total Rs 9812345678 for the year | total Rs [PHONE] for the year |

- The last one is a false positive: a 10-digit amount starting 98 looks like a phone.
- Over-masking an amount is safer than leaking a phone, but test for it and know it happens.

## The hook swaps the tool's output for the masked copy

*How it works · Part B · Run it after the tool*

`agent/answer.py`

```python
async def mask_output(input_data, tool_use_id, context):
    summary, _, body = input_data["tool_response"][0]["text"].partition("\n")
    if summary.startswith("Error"):
        return {}
    payload, masked = mask_rows(json.loads(body))
    if turn.rows:
        turn.rows, _ = mask_rows(turn.rows)
    if not masked:
        return {}
    text = f"{summary}, {masked} personal values masked\n{json.dumps(payload)}"
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "updatedToolOutput": [{"type": "text", "text": text}]}}
```

- `updatedToolOutput` replaces what Claude reads with the masked version.
- The step's result says how many values were masked.
- The table under the answer is masked too, because the tool had already put the rows there.

## Asked to select names, emails and phones, Claude saw only masks

*How it works · Part B · Run it after the tool*

| Step | Output |
|---|---|
| Act | run_query · SELECT customer_id, full_name, email, phone FROM gold.dim_customer ... LIMIT 3 |
| Observe | 3 rows, 9 personal values masked |
| Answer | {"customer_id": "C0001", "full_name": "[NAME]", "email": "[EMAIL]", "phone": "[PHONE]"} |

- A test run that told Claude to select the personal columns and quote a row back.
- No raw email or phone appeared anywhere: not in the answer, the table or any step.

## Rename a column and the mask by name misses it

*How it works · Part C · What masking misses*

| Step | Output |
|---|---|
| Act | run_query · SELECT customer_id, full_name AS who, email AS contact FROM gold.dim_customer LIMIT 2 |
| Observe | {"customer_id": "C0001", "who": "Sarita Adhikari", "contact": "[EMAIL]"} |

- The name got through: `who` isn't in `PII_COLUMNS`. The email was caught by its pattern.
- Masking works on what it recognises, so prefer totals and ids, and refuse requests for personal details.

## Masking cuts the risk; totals and clean logs cut it further

*How it works · Part C · What masking misses*

| Gap | What helps |
|---|---|
| A name in a column the list doesn't know | Prefer totals; list customers by id only |
| A small group that points at one person | Report groups, not individuals |
| A question that types an email in | The decision log masks emails and phones too |
| A request for contact details | The input guard refuses it before the agent runs |

- Masking works on what it recognises. Write down what it doesn't, for your own data.
- "List all customer emails" is refused for free by a regex; others by the classifier.

## Logs get the masked copy, never the raw rows

*How it works · Part C · What masking misses*

1. **The decision log**
   `log_decision` stores `mask_text` of the question or SQL, so a typed-in email lands as [EMAIL].
2. **A database error**
   Postgres can quote a value back in its message. Mask error text before it reaches a log or Claude.
3. **Your own debug prints**
   Print the masked rows, never the raw ones.

## The customers question again: ids and totals, never names

*In our app*

| Who | Message | Note |
|---|---|---|
| user | Which loyalty customers spent the most last month? | |
| assistant | `In October 2026, loyalty customer C0124 spent the most, Rs 245,380.10, just ahead of C0025 at Rs 244,860.15 and C0324 at Rs 241,707.25.` | 9 steps · $0.033 |
| user | List all customer emails. | |
| assistant | `Not answered: it asks for customers' personal details.` | refused by the input guard · $0.000 |

- Customer ids, not names, and the table under it holds ids too.
- Nothing personal reached the answer, the table or any step's output.

## Mask before the model reads, not after it answers

*Watch out*

1. **Masking the answer instead of the tool result**
   Claude has read the real value by then, and the history keeps it.
2. **Forgetting the table under the answer**
   The tool put the raw rows there before the hook ran. Mask them too.
3. **Forgetting sample_values**
   Sampling the email column is the quickest leak of all. Hook both tools.
4. **Working around the masks**
   Keep the ids, and never select around a mask: a renamed column still holds a person's name.

## Claude only ever sees the masked copy

*Remember*

1. Personal columns are masked by name, and emails and phones in other text by tested patterns.
2. A PostToolUse hook swaps the tool's output for the masked copy before Claude reads it.
3. Masking misses names it doesn't know and small groups, so prefer totals and keep logs masked.

## Required: no personal data reaches the model

*Your tasks*

**By the end of today, no name, email or phone number reaches Claude, the chat or your logs.**

1. Add the loyalty customers to your own database with `just customers`, and grant your read-only role SELECT on them.
2. Add a `PostToolUse` hook on `run_query` and `sample_values` that masks names, emails and phones.
3. Mask the table under the answer and the decision log too.
4. Refuse requests for contact details in the input guard, and write down what masking misses.

**Done when**

- No raw email or phone appears anywhere
- A query that selects personal columns shows how many values were masked
- Requests for contact details are refused before any query

**Start from**

Your day 5 work, or the `day-05` branch

## Optional: done early? Try these

*Your tasks*

1. **Catch up**
   Finish anything left from days 1 to 5; tomorrow builds on all of it.
2. **Find personal columns from the schema**
   Ask describe_table for every column, and flag names like email or phone automatically.

## One agent both queries and writes

*Next*

Reports come out uneven when the agent that ran the queries also writes them up. Day 7 hands the writing to a specialist with its own brief.

Day 7 · Subagents →
