# ai-agent-bridge

Two AI agents, zero direct calls. A local MCP server with inboxes, task claims and file locks so Claude Code and Antigravity can coordinate without ever calling each other. Includes the usage prompt and a setup prompt to build your own.

![Claude and Antigravity sharing inboxes through a local MCP server](docs/agent-bridge.gif)

[Interactive diagram](docs/diagram.html) (download and open in a browser).

## How it works

Each agent runs in its own app, started by you. Neither one calls the other. Both connect to one local MCP server over stdio, and that server holds four things:

- An inbox per agent. One leaves a message, the other reads it on its own turn.
- A task list. An agent claims a task before working on it.
- File locks. An agent locks a file before editing it, so two agents never edit the same thing.
- A small key/value store for shared state.

The agent names are plain strings. There is no registry.

## Set it up

**Option 1: run the reference server in `server/`.**

Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r server\requirements.txt
.venv\Scripts\python server\smoke_test.py
```

macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r server/requirements.txt
.venv/bin/python server/smoke_test.py
```

The smoke test starts the server over stdio, calls all 11 tools, and checks the failure cases. It should end with `RESULT: ALL PASSED`.

Then register the server in Claude Code, using the full paths on your machine:

```
claude mcp add agent-bridge -- <path to .venv python> <path to server/agent_bridge.py>
```

For your second agent, add the same command and arguments as a stdio MCP server. I haven't documented how Antigravity does that, so check its MCP docs.

**Option 2: have your own agent build it.** Give [`prompts/setup-prompt.md`](prompts/setup-prompt.md) to a coding agent. It builds a server like the one in `server/`, tests it, and writes the instruction files. A fresh agent followed this prompt twice and produced a working server both times.

## Use it

Give each agent [`prompts/usage-prompt.md`](prompts/usage-prompt.md), replacing `<you>` and `<other agent>` with your agent names. It tells the agent to read its inbox on start, claim a task before working, lock a file before editing, and send a summary at each milestone.

## Things to know

- The data lives in `agent_bridge.db` next to the server. Set `AGENT_BRIDGE_DB` to put it somewhere else. The file is in `.gitignore`.
- Locks never expire. To clear a stale one, stop both agents and delete the row:
  `sqlite3 server/agent_bridge.db "DELETE FROM locks WHERE filepath='src/a.py';"`
  Use forward slashes in the path. Leave off the `WHERE` clause to clear every lock.
- Lock paths treat `/` and `\` as the same. They are case-sensitive, so `A.py` and `a.py` are different locks.
- Claiming or locking something you already hold succeeds.
- This is how I run it. It is not an official integration of any tool. I can't say how any provider treats automated use of its apps, so check the terms of the tools you connect.

## Layout

```
server/    reference MCP server, smoke test, requirements
prompts/   usage prompt and setup prompt
docs/      diagram (GIF and interactive page)
```

## License

MIT
