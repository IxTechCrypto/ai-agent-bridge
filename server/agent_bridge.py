"""agent-bridge: local MCP server (stdio) for two agents to coordinate via SQLite."""
import os
import sqlite3
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DB_PATH = os.environ.get("AGENT_BRIDGE_DB") or str(Path(__file__).resolve().parent / "agent_bridge.db")
STATUSES = ("open", "in_progress", "ready_for_review", "completed")

mcp = FastMCP("agent-bridge")


def _db():
    c = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)  # autocommit; we BEGIN explicitly
    c.row_factory = sqlite3.Row
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT, recipient TEXT, message TEXT, created REAL, read INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, details TEXT, status TEXT DEFAULT 'open', claimed_by TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS locks(filepath TEXT PRIMARY KEY, agent TEXT, reason TEXT, locked_at REAL);
        CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT);
        """
    )
    return c


def _err(msg, held_by=None):
    r = {"ok": False, "error": msg}
    if held_by is not None:
        r["held_by"] = held_by
    return r


def _norm(p):
    return p.strip().replace("\\", "/")


@mcp.tool()
def send_message(sender: str, recipient: str, message: str) -> dict:
    """Leave a message in recipient's inbox."""
    c = _db()
    cur = c.execute("INSERT INTO messages(sender,recipient,message,created) VALUES(?,?,?,?)",
                    (sender, recipient, message, time.time()))
    return {"ok": True, "id": cur.lastrowid}


@mcp.tool()
def read_inbox(agent_name: str) -> dict:
    """Return unread messages for agent_name and mark them read."""
    c = _db()
    c.execute("BEGIN IMMEDIATE")
    rows = c.execute("SELECT id,sender,message,created FROM messages WHERE recipient=? AND read=0 ORDER BY id",
                     (agent_name,)).fetchall()
    c.execute("UPDATE messages SET read=1 WHERE recipient=? AND read=0", (agent_name,))
    c.execute("COMMIT")
    return {"ok": True, "messages": [dict(r) for r in rows]}


@mcp.tool()
def post_task(title: str, details: str) -> dict:
    """Create an open task."""
    c = _db()
    cur = c.execute("INSERT INTO tasks(title,details,created) VALUES(?,?,?)", (title, details, time.time()))
    return {"ok": True, "task_id": cur.lastrowid}


@mcp.tool()
def list_tasks() -> dict:
    """List all tasks."""
    rows = _db().execute("SELECT id,title,details,status,claimed_by FROM tasks ORDER BY id").fetchall()
    return {"ok": True, "tasks": [dict(r) for r in rows]}


@mcp.tool()
def claim_task(task_id: int, agent_name: str) -> dict:
    """Claim a task. Fails if another agent holds it."""
    c = _db()
    c.execute("BEGIN IMMEDIATE")
    try:
        t = c.execute("SELECT claimed_by FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not t:
            return _err(f"task {task_id} not found")
        if t["claimed_by"] and t["claimed_by"] != agent_name:
            return _err(f"task {task_id} is held by {t['claimed_by']}", t["claimed_by"])
        c.execute("UPDATE tasks SET claimed_by=? WHERE id=?", (agent_name, task_id))
        return {"ok": True, "task_id": task_id, "claimed_by": agent_name}
    finally:
        c.execute("COMMIT")


@mcp.tool()
def update_task_status(task_id: int, status: str) -> dict:
    """Set status: open, in_progress, ready_for_review, completed."""
    if status not in STATUSES:
        return _err(f"invalid status {status!r}; use one of {', '.join(STATUSES)}")
    cur = _db().execute("UPDATE tasks SET status=? WHERE id=?", (status, task_id))
    if cur.rowcount == 0:
        return _err(f"task {task_id} not found")
    return {"ok": True, "task_id": task_id, "status": status}


@mcp.tool()
def acquire_file_lock(filepath: str, agent_name: str, reason: str) -> dict:
    """Lock a file. Fails if another agent holds it. '/' and backslash are equivalent."""
    fp = _norm(filepath)
    c = _db()
    c.execute("BEGIN IMMEDIATE")
    try:
        r = c.execute("SELECT agent FROM locks WHERE filepath=?", (fp,)).fetchone()
        if r and r["agent"] != agent_name:
            return _err(f"{fp} is locked by {r['agent']}", r["agent"])
        c.execute("INSERT OR REPLACE INTO locks(filepath,agent,reason,locked_at) VALUES(?,?,?,?)",
                  (fp, agent_name, reason, time.time()))
        return {"ok": True, "filepath": fp, "locked_by": agent_name}
    finally:
        c.execute("COMMIT")


@mcp.tool()
def release_file_lock(filepath: str, agent_name: str) -> dict:
    """Release a lock you hold. Fails if unlocked or held by another agent."""
    fp = _norm(filepath)
    c = _db()
    c.execute("BEGIN IMMEDIATE")
    try:
        r = c.execute("SELECT agent FROM locks WHERE filepath=?", (fp,)).fetchone()
        if not r:
            return _err(f"{fp} is not locked")
        if r["agent"] != agent_name:
            return _err(f"{fp} is locked by {r['agent']}", r["agent"])
        c.execute("DELETE FROM locks WHERE filepath=?", (fp,))
        return {"ok": True, "filepath": fp}
    finally:
        c.execute("COMMIT")


@mcp.tool()
def list_active_locks() -> dict:
    """List all held locks."""
    rows = _db().execute("SELECT filepath,agent,reason,locked_at FROM locks ORDER BY filepath").fetchall()
    return {"ok": True, "locks": [dict(r) for r in rows]}


@mcp.tool()
def get_shared_state() -> dict:
    """Return all shared key/value state (string values)."""
    rows = _db().execute("SELECT key,value FROM state").fetchall()
    return {"ok": True, "state": {r["key"]: r["value"] for r in rows}}


@mcp.tool()
def set_shared_state(key: str, value: str) -> dict:
    """Set a shared state key. Values are strings only."""
    if not isinstance(value, str):
        return _err("value must be a string")
    _db().execute("INSERT OR REPLACE INTO state(key,value) VALUES(?,?)", (key, value))
    return {"ok": True, "key": key}


if __name__ == "__main__":
    mcp.run(transport="stdio")
