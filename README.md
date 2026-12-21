# Retail agent

A chat that answers questions about a retail warehouse in plain English. Claude writes the SQL, runs
it on the warehouse's Gold layer in Snowflake, and shows the answer with the rows, a chart and every
step it took.

## Start it

You need Docker, [just](https://just.systems/man/en/packages.html), a Claude token and a Snowflake
login for the agent:

- a user signed in with a key pair, not a password
- a role that can only `SELECT` on the Gold schema
- masking policies on `DIM_CUSTOMER.FULL_NM`, `EMAIL_ADDR` and `PHONE_NBR` for that role

```bash
cp .env.example .env     # fill in the token and the Snowflake settings
# put the private key at the path in SNOWFLAKE_PRIVATE_KEY_FILE, keys/agent_svc.p8 by default
just start               # builds the app and serves the chat
```

Then open http://localhost:8501.

## Ask it from the command line

```bash
just ask "What were net sales in October 2025?"
just ask "And the month before?"      # the command line keeps one chat, so this resumes it
```

It prints the answer, the number of steps and the cost. It goes through the same `run_agent` as
the chat, so it gets the same guards and masking.

## How it fits together

Every question, from the chat or `just ask`, goes through `run_agent`:

1. **Question check**: refused before any query if it's an attack, asks to change data, asks for
   personal data or has nothing to do with the store.
2. **Session**: finds the chat's Claude session, checks the chat belongs to whoever asks, and
   starts fresh if the data was reloaded since.
3. **Claude with the tools**: explores the tables and runs the queries.
4. **SQL guard**: a hook refuses anything but one read-only `SELECT`, and the Snowflake role is
   read-only anyway.
5. **Mask**: personal data is masked before Claude reads a result.
6. **Report writer**: summaries and reports are handed to a second agent that only sees the rows.

| File | What it does |
|---|---|
| `agent/run_agent.py` | The one way through: guard, session, agent, mask; also `just ask` |
| `agent/answer.py` | What the chat calls; it only calls `run_agent` |
| `agent/tools.py` | `describe_table`, `sample_values`, `run_query`, `show_chart`, `cite_metric`, `ask_user` |
| `agent/guards.py` | Question check, SQL guard, masking, decision log |
| `agent/session.py` | Each chat's Claude session, private to its owner |
| `agent/history.py` | What each chat showed, so old chats can be reopened and forked |
| `agent/subagent.py` | The report writer |
| `agent/prompts.py` | The main brief |
| `agent/db.py` | Snowflake login, 50-row cap, 10-second time limit |
| `app/` | The chat page and the `Answer` it draws |
| `docs/` | Query rules and metric definitions, pasted into the brief |

What the app writes, all ignored by git:

- `sessions/`: which chat uses which Claude session, Claude's own transcripts, and each chat's
  history
- `logs/.decisions.jsonl`: every question let through or refused, every refused query and every
  masked result

## Differences from the course's setup

The course builds the agent on a seeded Postgres warehouse. This one runs on Snowflake, so some
parts work differently:

- **The warehouse is Snowflake.** It's set by the `SNOWFLAKE_*` settings, not `APP_DATABASE_URL`.
  You need your own Snowflake access, because there's no seed to load.
- **Leftovers from the starter.** The Postgres `warehouse` and `seed` services, `db/` and
  `just customers` are still in the repo, and `just start` still starts Postgres. The agent never
  uses them.
- **`checks/` and `just check` aren't used.** They score the Postgres starter's questions.
- **"Today" comes from the data.** The latest sale day is `MAX(DAY_KY)` in `FCT_SALES`, not
  `etl.load_runs`. A chat starts fresh when any Gold table changes, from `LAST_ALTERED` in
  Snowflake's `INFORMATION_SCHEMA`.
- **Personal data is masked twice.** Snowflake's masking policies return `[NAME]`, `[EMAIL]` and
  `[PHONE]` to the agent's role, and the hook masks personal columns and emails again.
- **No login.** A chat's owner is a random id the browser keeps. The command line has its own
  chat, which doesn't show in the browser's history.
- **Sessions are kept in the repo.** Claude's transcripts go to `sessions/session_store` instead of
  the home folder, so chats survive a restart. Claude deletes transcripts after about 30 days; a
  chat then starts fresh and says so.
- **Charts.** One of the course's optional extras: Claude draws a bar or line chart with
  `show_chart` when the rows are a trend, a ranking or a comparison.
- **`app/` was changed**, for the features below.

## Changes to the chat page

- **History panel**: every chat you've had, newest first. Click one to reopen it with its answers,
  tables, charts and steps, and carry on where you left off.
- **Fork**: hover over one of your questions and click the fork button. This starts a new chat from
  just before that question, with the question ready to edit. The original chat stays as it was,
  and a fork of a fork works too.
- **Chart hover**: point at a bar or point to see its full name and exact value. Long names on the
  bottom axis are slanted so they don't overlap, and cut short when very long.
- **Two costs under each answer**: "This answer" is what that question cost, including its
  question check. "Chat so far" is the whole chat up to that answer.
- **SDK messages are saved**: the SDK messages panel fills in again when you reopen or fork a chat.
  Saved messages show no arrival time.
- **Fork costs are corrected**: a fork's running total in the SDK messages panel only counts the
  answers that are in it. Claude's own total also counts the questions left behind in the
  original chat.

## What masking misses

Customer names, emails and phones are masked in four places: Snowflake masking policies on
`DIM_CUSTOMER` for the agent's role, the PostToolUse hook (personal columns by name, emails by
pattern), Snowflake error text, and the decision log. The question check refuses requests for
contact details before the agent runs. These gaps remain:

- **Phones in free text (User's own question)** There is no phone pattern, on purpose: formats differ by country, and a loose pattern masks ids and dates. A phone typed into a question lands in the decision log as typed.
- **Names in free text (User's own question)** No pattern can tell a name from other text, so a name typed into a question is logged as typed.
- **A small group that points at one person**, such as the only Gold member in one store: report groups, not individuals.
