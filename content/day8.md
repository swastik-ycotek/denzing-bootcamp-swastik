# Sessions and memory

Day 8 · Sessions and memory

Today chats outlive the server, belong to whoever started them, and start fresh when the warehouse reloads.

Tue 15 Dec · Module 8 · 1-hour session, then tasks

## Where we left off

Until now, every question started a new session. **A follow-up has nothing to follow.**

**By the end you can**

- Save each chat's session and resume it on the next question, even after a restart.
- Keep each chat private to its owner, and start fresh when the data has changed.
- Keep a long chat cheap without losing its exact numbers.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | Agentic AI and LLM basics | Prompting | Tools by hand | Agent SDK and MCP | Guardrails | PII masking | Subagents | **Sessions and memory** | Capstone | Capstone |

## Without a saved session, a follow-up has nothing to follow

*The problem*

| Who | Message | Note |
|---|---|---|
| user | Net sales by region in October 2026? | |
| assistant | `Central had Rs 81,788,532.90, then West and East.` | |
| user | And the same month last year? | |
| assistant | `Which figure would you like compared with last year?` | a new session |

- Each question started a new session, so Claude never saw the first answer.
- Keep the session id in memory and a restart loses it; and anyone who knows a chat's id could open it.

## A session is saved with its owner and the load it started on

*What it is*

1. **Look up the chat**: in .sessions.json
2. **Owner?**: anyone else gets "chat not found"
3. **Same load?**: if the warehouse reloaded, start fresh
4. **Resume**: the SDK continues the saved session
5. **Save**: the session id, owner, load and cost

- The SDK keeps the messages; your code only keeps which session belongs to which chat.
- Three answers from one lookup: resume, start fresh, or refuse.

## A chat that outlives its data gives yesterday's numbers today

*Why it matters*

**Resume regardless**

- "And last week?" after a reload
- Claude reuses numbers it read before
- which the new load may have changed

**Resume while the data is the same**

- The load time is saved with the session
- a newer load means a fresh start
- and the answer says so

- `etl.load_runs` says when the warehouse last loaded; that's the test.
- Starting fresh costs a few cents; a stale number costs trust.

## Each chat saves its session, owner, load and cost

*How it works · Part A · Save and resume*

`agent/session.py`

```python
def save(chat_id: str, user: str, loaded_at: str, session_id: str, spent: float) -> None:
    """Record the chat's session, owner, the load it started on, and the session's running cost."""
    sessions = load()
    sessions[chat_id] = {"user": user, "loaded_at": loaded_at, "session_id": session_id, "spent": spent}
    STORE.write_text(json.dumps(sessions, indent=2))
```

- One small JSON file keeps every chat's session, so a restart loses nothing.
- `spent` keeps day 1's running-total fix working across restarts.

## The page keeps the chat too, so a reload continues it

*How it works · Part A · Save and resume*

1. **The chat id**
   The page keeps it for the tab until New chat is pressed.
2. **The owner**
   Each browser has its own id, sent with every question.
3. **The conversation**
   Lives in the saved SDK session, not in the page.

- After a reload the page starts empty, but the next question continues the same chat.

## One lookup decides: resume, start fresh, or refuse

*How it works · Part B · Private and fresh*

`agent/session.py`

```python
def lookup(chat_id: str, user: str, loaded_at: str) -> tuple[str | None, float, str | None]:
    """Return the session to resume and what it has cost so far, or a fresh start with a note on why."""
    saved = load().get(chat_id)
    if not saved:
        return None, 0.0, None
    if saved["user"] != user:
        raise NotOwner(chat_id)
    if saved["loaded_at"] != loaded_at:
        return None, 0.0, RELOADED
    return saved["session_id"], saved["spent"], None
```

- Another user gets `NotOwner`, and the chat says "chat not found", so they can't tell the chat exists.
- A newer load starts a fresh session, and the answer opens with a note saying why.

## Three runs, three different outcomes

*How it works · Part B · Private and fresh*

| Who asks | When | What happens |
|---|---|---|
| The owner | After a server restart and a page reload | Resumes: "And the same month last year?" answered with one query, $0.045 |
| Another user | Same chat id | Not answered: chat not found |
| The owner | After the warehouse reloads | Starts fresh, and says so before answering |

- Real runs on the day-08 branch; the reload was simulated by changing the saved load time.

## Every turn resends the whole session

*How it works · Part C · Small and cheap*

| Question | Tokens sent |
|---|---|
| Question 1 | 6,892 tokens on its first call |
| Question 2 | 10,838 · all of question 1, sent again |
| Question 3 | 12,792 · both questions before it, sent again |

- Each call sends the whole session so far, so a resumed chat starts where the last answer ended.
- Within one answer it grows too: question 1's five calls went from 6,892 to 10,699 tokens.

## A resumed chat stays cheap because the history is cached

*How it works · Part C · Small and cheap*

| Question | Cost |
|---|---|
| First question | $0.072 · explored, queried |
| Follow-up after a restart | $0.045 · resumed, one new query |

- The earlier messages are sent again, but as cache reads, at a tenth of the price: 12,561 of question 3's 12,792 tokens.
- The cache holds the unchanged start of each call for about five minutes by default, so anything that changes goes after it.
- Rows are capped at 50 before they enter the history, so one big result can't swell every later call.
- On a very long chat, Claude Code summarises the earlier part to make room.

## A summary keeps the story; a facts block keeps the numbers

*How it works · Part C · Small and cheap*

1. **What a summary loses**
   "Central led October" survives; Rs 81,788,532.90 may not.
2. **A facts block**
   Keep each number a chat relied on, with its period and query, and send it with the next question.

- The reference keeps sessions short enough not to need it; a facts block is today's optional task.

## The October follow-up again, after a restart and a reload

*In our app*

| Who | Message | Note |
|---|---|---|
| user | Net sales by region in October 2026? | |
| assistant | `Central had the most net sales at Rs 81,788,532.90. West followed with Rs 25,236,435.10 and East had Rs 17,183,315.05.` | |
| system | The app restarts, and the page reloads. | |
| user | And the same month last year? | |
| assistant | `In October 2025, Central had Rs 77,885,076.95, then West with Rs 24,686,640.20 and East with Rs 16,103,791.70, so all three were lower than in October 2026.` | resumed · 1 query · $0.045 |

- "The same month" still meant October, because the session came back from disk.
- Opened by someone else, the same chat is "not found".

## Save who and when, not just what

*Watch out*

1. **Saving the session without its owner**
   Anyone with the chat id can read it. Check the owner on every question.
2. **Resuming across a reload**
   Claude reuses numbers the new load may have changed. Save the load time and compare it.
3. **Resetting the cost on resume**
   The SDK's total is still the session's running total. Save it, and subtract it next time.

## Saved, private, and fresh when the data changes

*Remember*

1. Each chat's session is saved to disk and resumed, so a restart or a reload loses nothing.
2. Only the owner can open a chat, and a warehouse reload starts it fresh, with a note.
3. Cached history keeps follow-ups cheap; a facts block keeps exact numbers if the history is ever summarised.

## Required: chats that are saved, private and current

*Your tasks*

**By the end of today, follow-ups work after a restart, nobody opens another person's chat, and a reload starts fresh.**

1. Save one SDK session per chat to a file, with its owner, the load time and the running cost.
2. Look it up on every question: refuse other users, start fresh after a new load, otherwise resume.
3. Read the load time from `etl.load_runs`.

**Done when**

- A follow-up continues the chat, and another user can't open it
- A follow-up still works after restarting the app
- After a reload, the answer says it started fresh

**Start from**

Your day 7 work, or the `day-07` branch

## Optional: done early? Try these

*Your tasks*

1. **A facts block**
   Keep the numbers a chat relied on, and send them with each follow-up.
2. **Fork a session for "what if"**
   Pass `fork_session=True` with `resume` to branch a chat; the original stays as it was. A fork of stale data is still stale.

## Many parts, checked one day at a time

*Next*

The agent works, but each part was checked only on its own day, and only in your own folder. Day 9 joins it into one way in and proves it from a clean clone.

Day 9 · Capstone →
