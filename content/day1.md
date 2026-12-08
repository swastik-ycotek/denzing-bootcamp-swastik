# Agentic AI and LLM basics

Day 1 · Agentic AI and LLM basics

Today you build the Agent SDK quickstart together: an agent that reads a buggy file, finds what would crash it and fixes it. Then you put it in the chat and experiment.

Mon 30 Nov · Modules 0 and 1 · 1-hour session, then tasks

## Where we're going

Earlier in the bootcamp you built the retail warehouse. Over ten days you build an agent that answers questions about it. **Today it starts on a small Python file.**

**By the end you can**

- Tell a chat call, a workflow and an agent apart.
- Run an agent on the Agent SDK and follow each tool call it makes.
- Say what each answer costs, and why a follow-up forgets the last answer.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|----|
| Syllabus | **Agentic AI and LLM basics** | Prompting | Tools by hand | Agent SDK and MCP | Guardrails | PII masking | Subagents | Sessions and memory | Capstone | Capstone |

## An agent is a model in a loop that uses tools until the job is done

*What it is*

Think → Act → Observe → Think (until the task is done)

- Think: the model decides the next step from everything it has seen.
- Act: it calls a tool, such as reading a file or running a command.
- Observe: the tool's result comes back, and the loop goes round again.

## An agent picks its own next step; a workflow follows yours

*Why it matters*

| Chat call | Workflow | Agent |
|---|---|---|
| One question, one answer, no tools. | Your code fixes the steps; the model fills in each one. | The model chooses each step and stops when the job is done. |
| `Explains how it would fix utils.py` | `Your script reads utils.py, then asks for a fix` | `Writes tests, runs them, fixes, runs them again` |

- Use a workflow when you know the steps, and an agent when they depend on what it finds.
- Every extra step costs time and money, so an agent is for jobs that need it.

## A model call is a list of messages, sent in full every time

*How it works · Part A · Messages*

1. **system**: The brief: who the model is and its rules
2. **user**: The question
3. **assistant**: The reply
4. **user**: The follow-up, sent with everything before it

- The model remembers nothing between calls; the whole list goes with every request.
- So a follow-up only makes sense because the earlier messages travel with it.

## Tool calls travel as messages too

*How it works · Part A · Messages*

1. **assistant · tool_use**: Claude asks: read utils.py
2. **user · tool_result**: Your side answers with its 10 lines
3. **assistant · tool_use**: Claude asks: write a fixed utils.py
4. **user · tool_result**: Saved
5. **assistant**: The answer, once no tool is needed

- A `tool_use` sits in an assistant message; its `tool_result` comes back in a user message.
- An assistant message is a list of blocks: text, thinking, or a tool call. Print only the text and you miss the rest.
- The loop ends when Claude replies without asking for a tool.

## The quickstart is one query() call with two options

*How it works · Part B · The quickstart, together*

`playground/agent.py`

```python
async for message in query(
    prompt="Review utils.py for bugs that would cause crashes. Fix any issues you find.",
    options=ClaudeAgentOptions(allowed_tools=["Read", "Edit", "Glob"], permission_mode="acceptEdits"),
):
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if hasattr(block, "text"):
                print(block.text)
            elif hasattr(block, "name"):
                print(f"Tool: {block.name}")
    elif isinstance(message, ResultMessage):
        print(f"Done: {message.subtype}")
```

- `query()` runs think, act, observe for you, and yields each message as it happens.
- A block is Claude's text, a tool it wants to use, or its thinking, which has neither, so check before printing.
- `allowed_tools` lets Read, Edit and Glob run without asking; `acceptEdits` lets it change files.

## It found the file, read it and fixed it in three steps

*How it works · Part B · The quickstart, together*

| Step | Output |
|---|---|
| Act | Tool: Glob |
| Act | Tool: Read |
| Act | Tool: Write |
| Answer | I found two crash risks in utils.py and fixed both. I haven't run the code or any tests. |
| Observe | Done: success · $0.031 |

- An empty list no longer divides by zero, and a missing user no longer raises an error.
- It says itself that it never ran the code: none of its tools can.

## The chat uses the quickstart's options, plus Bash

*How it works · Part C · Into the chat*

`agent/answer.py`

```python
options = ClaudeAgentOptions(
    allowed_tools=["Read", "Edit", "Glob", "Bash"],
    permission_mode="acceptEdits",
)
```

Bash is the quickstart's own "Run commands in the terminal" option: now it can run the code. Whether it does depends on what you ask.

It starts in `/app`, where the whole repo is mounted, so it can list and read every file in it, not just `playground/`.

## query() streams the loop as messages; the last one is the result

*How it works · Part C · Into the chat*

`agent/answer.py`

```python
turn = Answer()
async for message in query(prompt=question, options=options):
    record_steps(turn, message)
    if isinstance(message, ResultMessage):
        turn.text = message.result
        turn.usage = Usage(cost_usd=message.total_cost_usd)
    yield turn
```

`record_steps` turns each `tool_use` and its `tool_result` into a step, and logs every message for the Messages panel.

The `ResultMessage` comes last, with the answer, the cost and a `subtype`: `success`, or an error such as `error_max_turns` when a safety cap stopped it.

Each `query()` starts a new session, so a follow-up remembers nothing of the last answer.

## Every call resends the whole conversation, so the tokens sent grow each turn

*How it works · Part C · Into the chat*

| Call | Tokens sent | What's in it |
|---|---|---|
| Call 1 | 16,629 | instructions, tool definitions, the question |
| Call 2 | 17,185 | plus the file it found |
| Call 3 | 17,503 | plus utils.py |
| Call 4 | 18,827 | plus the tests and their first run |
| Call 5 | 19,058 | plus the next command's output |
| Call 6 | 19,188 | plus the last output, then the answer |

- You pay for tokens sent and tokens returned. This run sent about 108,000 and got 1,956 back, 277 of them thinking: $0.055.
- Nearly everything sent was a cache read of what earlier calls already sent, which costs a tenth of the price.

## The same question in the chat: Bash is there, but it runs nothing

*In our app*

| Step | Output |
|---|---|
| Act | Glob: utils.py |
| Act | Read: utils.py |
| Act | Write: utils.py |
| Answer | Both crash risks fixed: an empty list and a missing user now return a safe value. · $0.014 |

- Asked only to review and fix, it reads and writes. Nothing in the task needs a command, so it runs none.
- A tool makes an action possible; the prompt decides whether it happens.

## Ask it to test the fix, and it runs the tests, sees them fail, fixes and runs them again

*In our app*

| Step | Output |
|---|---|
| Act | Read: utils.py |
| Act | Write: test_utils.py |
| Act | Bash: python -m pytest -q test_utils.py |
| Observe | 16 failed, 2 passed |
| Act | Write: utils.py |
| Act | Bash: python -m pytest -q test_utils.py |
| Observe | 18 passed |
| Answer | I added test_utils.py with 18 test cases, and all of them pass now. Before I changed utils.py, 16 of the 18 failed. · $0.084 |

- The prompt: "Write unit tests for utils.py that check it handles bad input without crashing, run them, and fix any failures."
- Bash closes the loop: it observes real test output, not just the file it wrote. Open the two Bash steps to see them fail, then pass.

## Check the steps, not just the answer

*Watch out*

1. **Asking again on a fixed file**
   The last run's fix is still in `utils.py`, so the next run has little to find. Put it back with `git checkout playground/` first.
2. **Allowing Bash allows every command**
   `Bash` in `allowed_tools` approves any command. Docker keeps it inside the container, but the repo is mounted, so it can change any file in it. Day 2 takes Bash away.
3. **Trusting "all tests pass" in the answer**
   Open the last Bash step. Its output shows whether they did.
4. **Committing your key**
   Keep it in `.env`, which git ignores, and use a key with a spend limit.

## An agent loops think, act, observe until the job is done

*Remember*

1. A chat call answers once, a workflow follows your steps, and an agent picks its own.
2. `query()` runs the loop with the tools you allow, and each tool call shows as a step.
3. Each answer reports its own cost, and starts with no memory of the last one.

## Required: put the quickstart in your chat

*Your tasks*

**By the end of today, your chat runs the quickstart agent: it fixes `playground/utils.py` and shows each answer's cost.**

1. Copy `.env.example` to `.env` with your key, start the app with `just start`, then move the quickstart's `query()` into `agent/answer.py` and add Bash.
2. Show every tool call as a step with `record_steps(turn, message)`.
3. Show each answer's cost from the `ResultMessage`.

**Done when**

- Asked the quickstart's question, Claude fixes `utils.py`, and the steps show the read and the fix
- Asked for tests, it runs them with Bash, and the steps show them fail, then pass
- Each answer shows its own cost

**Start from**

`main`, and the quickstart you ran in the session

## Then experiment: change one thing, ask again, compare the steps

*Your tasks*

1. **Other prompts**
   Add docstrings, add type hints, or write a README for utils.py.
2. **A system prompt**
   Give it a role and rules with `system_prompt`, and see what changes.
3. **Vaguer requests**
   Ask it to "test utils.py" without saying what must hold, and see whether its tests catch the bugs.
4. **Make it remember**
   Ask a follow-up and watch it forget. Then pass the last answer's `session_id` back as `resume`.
5. **No tools at all**
   The same question on the plain client SDK: one message in, one reply out. See what the Agent SDK adds.

## It can do anything, and that is the problem

*Next*

Today's agent runs any command, edits any file in the repo and answers any question. Day 2 narrows it to reading the warehouse docs and writing SQL from them.

Day 2 · Prompting →
