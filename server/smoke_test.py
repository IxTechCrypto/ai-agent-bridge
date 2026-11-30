import asyncio, json, os, sys, tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
fails = []


def check(name, cond, got=None):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  got={got}"))
    if not cond:
        fails.append(name)


async def main():
    db = os.path.join(tempfile.mkdtemp(), "t.db")
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "agent_bridge.py")],
                                   env={**os.environ, "AGENT_BRIDGE_DB": db})
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            expected = {"send_message", "read_inbox", "post_task", "list_tasks", "claim_task", "update_task_status",
                        "acquire_file_lock", "release_file_lock", "list_active_locks", "get_shared_state",
                        "set_shared_state"}
            check("all 11 tools listed", names == expected, names ^ expected)

            async def call(n, **a):
                res = await s.call_tool(n, a)
                return json.loads(res.content[0].text)

            x = await call("send_message", sender="A", recipient="B", message="hi")
            check("send_message", x["ok"], x)
            check("other inbox unaffected", (await call("read_inbox", agent_name="A"))["messages"] == [])
            m = await call("read_inbox", agent_name="B")
            check("B reads message", len(m["messages"]) == 1 and m["messages"][0]["message"] == "hi", m)
            check("inbox marked read", (await call("read_inbox", agent_name="B"))["messages"] == [])
            t = await call("post_task", title="t", details="d")
            tid = t["task_id"]
            check("post_task/list_tasks", any(k["id"] == tid for k in (await call("list_tasks"))["tasks"]))
            check("claim ok", (await call("claim_task", task_id=tid, agent_name="A"))["ok"])
            check("reclaim by holder ok", (await call("claim_task", task_id=tid, agent_name="A"))["ok"])
            c = await call("claim_task", task_id=tid, agent_name="B")
            check("claim conflict names holder", c["ok"] is False and c["held_by"] == "A" and "A" in c["error"], c)
            check("claim missing task fails", (await call("claim_task", task_id=999, agent_name="A"))["ok"] is False)
            for st in ("open", "in_progress", "ready_for_review", "completed"):
                check("status " + st, (await call("update_task_status", task_id=tid, status=st))["ok"])
            check("bad status rejected", (await call("update_task_status", task_id=tid, status="done"))["ok"] is False)
            check("status missing task fails",
                  (await call("update_task_status", task_id=999, status="open"))["ok"] is False)
            check("lock ok", (await call("acquire_file_lock", filepath="src\\a.py", agent_name="A", reason="edit"))["ok"])
            check("relock by holder ok",
                  (await call("acquire_file_lock", filepath="src/a.py", agent_name="A", reason="x"))["ok"])
            l = await call("acquire_file_lock", filepath="src/a.py", agent_name="B", reason="x")
            check("lock conflict (slash-normalized) names holder", l["ok"] is False and l["held_by"] == "A", l)
            locks = (await call("list_active_locks"))["locks"]
            check("list_active_locks one entry", len(locks) == 1 and locks[0]["agent"] == "A", locks)
            r1 = await call("release_file_lock", filepath="src/a.py", agent_name="B")
            check("release by non-holder fails", r1["ok"] is False and r1["held_by"] == "A", r1)
            check("release by holder ok",
                  (await call("release_file_lock", filepath="src\\a.py", agent_name="A"))["ok"])
            check("release unlocked fails",
                  (await call("release_file_lock", filepath="src/a.py", agent_name="A"))["ok"] is False)
            check("set_shared_state", (await call("set_shared_state", key="k", value="v"))["ok"])
            check("get_shared_state", (await call("get_shared_state"))["state"] == {"k": "v"})
    print("\nRESULT:", "ALL PASSED" if not fails else f"{len(fails)} FAILED: {fails}")
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
