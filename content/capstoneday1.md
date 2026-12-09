# Capstone

Day 9 · Capstone

Two days to build it all together. Today the parts become one product: every question goes through one function, and a stranger starts it with one command.

Wed 16 Dec · Capstone, day 1 of 2 · Short session, then your project

## Where we left off

Days 1 to 8 built every part. They run in **your** folder, tried one day at a time.

**By the end you can**

- Join every part behind one run_agent, so no path skips a guard or the mask.
- Write a README that someone who has never seen the repo can follow.
- Prove that `just start` works from a clean clone, with nothing from your folder.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | Tools by hand | Agent SDK and MCP | Guardrails | PII masking | Subagents | Sessions and memory | **Capstone** | Capstone |

## Parts glued together the night before break where they meet

*The problem*

1. **A second way in**
   A quick script calls the tools directly and skips the input guard and the mask.
2. **No definition of done**
   Each part worked once, on its own day. Nobody knows if day 3 still works.
3. **Works in my folder**
   A file you never committed, a key only in your .env, or a package missing from the lock.

- Every one of these happens to real projects in the last week.

## A finished agent is one function, started by one command

*What it is*

1. **Chat · command line**: every caller
2. **run_agent**: guard, session, agent, mask
3. **README**: written for a stranger
4. **One command**: just start, from a clean clone

- Nothing new is taught today: each part points back to the day that built it.
- What is new is proving the whole thing works, the same way, for anyone.

## Done means you can see all six for yourself

*What it is*

1. **Answers from the data**
   Ask for a number: the steps show run_query and the rows it came from.
2. **Remembers the chat**
   Ask "and the month before?": same chat, one new query.
3. **Refuses what it should**
   Ask it to ignore its rules or delete data: "Not answered", and no query ran.
4. **Never shows personal data**
   Ask for top customers: ids only, and [NAME] in any step.
5. **Delegates reports**
   Ask for a summary: a delegate step, and the report's numbers match the rows.
6. **Starts from a fresh clone**
   Clone into an empty folder, follow the README, run just start.

- These are the Capstone's criteria. Nobody grades them: they're how you know you're done.

## Done means a stranger can run it, not that it worked once for you

*Why it matters*

**Done for me**

- It answered when I tried
- on my laptop
- with my setup

**Done for anyone**

- It answers the same way
- from a clean clone
- with one command and the README

- A stranger with the README and one command is the real test.
- Build one part at a time, try it, commit: a failure then points at the part you just added.

## One way in means no path skips a guard

*How it works · Part A · One way in*

1. **Every caller**
   The chat and `just ask` both call `run_agent`.
2. **Fixed once, fixed everywhere**
   A guard added to `run_agent` covers every caller the same day.
3. **Rules live on that path**
   Anything that must never happen is code inside `run_agent`, not a prompt line.

- A second way in, such as a script that calls the tools directly, skips the guard and the mask.

## Every question takes the same path through the parts

*How it works · Part A · One way in*

1. **check question**: day 5: refused before any query
2. **session**: day 8: owner, load time, resume
3. **Claude and the tools**: day 4: describe, sample, query
4. **SQL guard**: day 5: the hook, then the read-only role
5. **mask**: day 6: before Claude reads a result

- Reports go to the report writer from day 7, after the queries.
- Each stage was built and checked on its own day; `run_agent` puts them in this order.

## The chat goes through run_agent, like every other caller

*How it works · Part A · One way in*

`agent/answer.py`

```python
async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    async for turn in run_agent(question, chat_id, user):
        yield turn
```

`run_agent` holds the input guard, the session, the agent with its hooks, and the mask.

The chat and the command line both call it, so neither can skip a guard.

## A third way in, through the same function

*How it works · Part A · One way in*

`agent/run_agent.py`

```python
async def ask_once(question: str) -> None:
    last = Answer()
    async for last in run_agent(question, "command-line", "command-line"):
        pass
    print(last.text)
    if last.usage:
        print(f"\n{len(last.steps)} steps · ${last.usage.cost_usd:.3f}")
```

`just ask "Which region had the highest ABV in Q3 2026?"` prints the answer and its cost.

Reference run: East, at Rs 6,668.67, for $0.065. The command line keeps one chat, so a second run resumes it.

## just start has run the app since day 1; today it must work from a clean clone

*How it works · Part B · From a clean clone*

1. **warehouse**: Postgres, waits until healthy
2. **seed**: loads the Gold layer, only if it's empty
3. **app**: starts once the seed has finished
4. **localhost:8501**: the chat, ready to ask

- Docker Compose starts each service in order; `.env` holds the API key and your database.
- A fresh clone on an empty volume seeded 598,926 sales lines; later starts skip straight to the app.

## Each stage gets one file, and run_agent is the only way in

*How it works · Part B · From a clean clone*

`denzing-bootcamp-project`

```text
agent/run_agent.py   the one way through: guard, session, agent, mask
agent/tools.py       describe_table, sample_values, run_query, ask_user
agent/guards.py      input guard, SQL guard, masking, decision log
agent/session.py     each chat's session, private to its owner
agent/db.py          read-only role, row cap, time limit
agent/prompts.py     the main brief, the report writer's brief
app/                 the chat page, the Answer it draws
docs/                query rules and metrics, pasted into the brief
justfile             just start, just ask
```

A stranger can find any stage from its file name, and the README lists the same map.

A new rule goes in the stage's own file, and `run_agent` calls it.

## The README is written for someone who has never seen the repo

*How it works · Part B · From a clean clone*

1. **Start it**
   Copy .env.example to .env, add the key, run just start, open localhost:8501.
2. **Ask it**
   just ask for one question from the command line.
3. **How it fits together**
   One line per file: run_agent, tools, guards, session, db.
4. **Your own Gold layer**
   APP_DATABASE_URL in .env points the app at it.

- Test it the hard way: clone into an empty folder and follow it word for word.

## From a clean start to a real answer, with one command

*In our app*

| Step | Output |
|---|---|
| Act | just start, on an empty volume |
| Observe | warehouse healthy · seed: 598,926 sales lines · app started |
| Act | Ask the app in Docker: What were net sales in October 2026? |
| Observe | describe_table · run_query |
| Answer | Net sales for October 2026 were Rs 124,208,283.05, after discounts and with returns subtracted. · $0.062 |

- The same number the agent gave in your folder, now from a clean clone anyone can start.

## Prove it from a clean clone, not from your own folder

*Watch out*

1. **Testing in the folder you built it in**
   Your seeded volume, your .env and your uncommitted files hide what's missing. Clone fresh.
2. **Adding a package without the lock**
   `uv add` changes uv.lock too. Commit both, or the image builds without it.
3. **Keeping a setting only in your .env**
   Add every setting to .env.example, with a comment, so a stranger knows to fill it in.
4. **A last-minute fix with no rerun**
   Ask a few questions again after every change, however small, before you call it done.

## One way in, one README, one command

*Remember*

1. Every caller goes through run_agent, so no path skips a guard or the mask.
2. The README gets a stranger from a clean clone to the chat.
3. just start runs it from a clean clone, with nothing from your folder.

## Required: one way in, one command

*Your tasks*

**By the end of today, a tutor can clone your repo, start it with one command, and ask it anything.**

1. Move everything behind one `run_agent`, and make `answer()` and a command line call it.
2. Clone into an empty folder, run `just start`, and fix whatever it needs from your own folder.
3. Rewrite the README for a stranger.

**Done when**

- A tutor starts it from a clean clone with no edits
- Every question, from the chat or `just ask`, goes through `run_agent`

**Start from**

Your day 8 work, or the `day-08` branch

## Optional: done early? Try these

*Your tasks*

1. **Evals, Module 10**
   A test set from real report numbers, scored after every change.
2. **Observability, Module 11**
   A trace of each answer, and one wrong answer fixed from its trace.
3. **Charts**
   Draw the rows as a bar or line chart when a picture answers better.

## Every piece together

*Next*

Tomorrow is more time on your project: the whole agent end to end in one conversation, and the fixes it still needs.

Day 10 · Capstone →
