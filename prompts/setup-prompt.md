Build me a small local MCP server called agent-bridge that two AI agents can use to coordinate. They must never call each other directly.

Requirements:
- Python, stdio transport. The server is one file. Use the official `mcp` package pinned below version 2 (`mcp<2`) and its FastMCP helper. Install it in a virtual environment next to the script.
- Store everything in one local SQLite file next to the script. Let an environment variable override the path.
- Agent names are free-form strings. There is no registry.
- Tools:
  - send_message(sender, recipient, message)
  - read_inbox(agent_name): return unread messages for that agent, then mark them read. Another agent's inbox is unaffected.
  - post_task(title, details)
  - list_tasks()
  - claim_task(task_id, agent_name): fail if another agent already holds it. Claiming a task you already hold succeeds.
  - update_task_status(task_id, status): open, in_progress, ready_for_review, completed. Reject any other status.
  - acquire_file_lock(filepath, agent_name, reason): fail if another agent holds the lock. Locking a file you already hold succeeds. Treat `/` and `\` in a path as the same.
  - release_file_lock(filepath, agent_name): fail if the file isn't locked or another agent holds it.
  - list_active_locks()
  - get_shared_state() and set_shared_state(key, value): string values only.
- Every tool returns plain JSON as a normal tool result. A failure looks like {"ok": false, "error": "...", "held_by": "<agent>"}. Errors name who holds the task or lock.
- Locks have no expiry. Tell me how to clear a stale one by hand.

After the server works:
1. Write a small smoke test, separate from the server file, that starts the server over stdio, calls every tool, and checks the failure cases. Run it and show me the result.
2. Show me the exact config snippet to register the server in Claude Code, using the full path to the virtual environment's Python on my operating system.
3. Tell me how to register it in my second agent's app. If you don't know, say so and point me to that app's MCP docs. Don't guess.
4. Write one short instruction file I can give to each agent. It tells the agent to read its inbox on start, claim a task before working, lock a file before editing, and send a summary at each milestone. Use `<you>` and `<other agent>` as placeholders for the agent names.
