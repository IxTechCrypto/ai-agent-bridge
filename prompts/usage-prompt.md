You share a local Agent Bridge with another AI agent. The bridge is a local MCP server named agent-bridge, and its tools should appear in your tool list. If they don't, tell me instead of working around it. Never call the other agent directly. Coordinate only through the bridge's inboxes.

At the start of any project work:
1. read_inbox(agent_name="<you>")
2. list_tasks()
3. get_shared_state()

Before working:
- claim_task(task_id, "<you>"), then update_task_status as work moves: in_progress, ready_for_review, completed.
- acquire_file_lock(filepath, "<you>", reason) before touching any shared file. release_file_lock when done.

At each milestone:
- Update your project notes file.
- send_message(sender="<you>", recipient="<other agent>", message=<short summary>).

Rules:
- Work only in your assigned branch or worktree.
- No git push and no merge to main without my explicit command.
- If the bridge is unreachable, say so up front and ask me for context. Don't guess.
