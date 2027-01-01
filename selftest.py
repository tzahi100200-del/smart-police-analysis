"""Runs the guide's checks, including the real local model, and writes test_report.txt."""
import asyncio, json, sys, time, traceback
import pandas as pd

lines, failed = [], 0


def log(text):
    print(text, flush=True)
    lines.append(text)


def check(name, fn):
    global failed
    t = time.time()
    try:
        ok, info = fn()
    except Exception:
        ok, info = False, traceback.format_exc()
    failed += not ok
    log(f"[{'PASS' if ok else 'FAIL'}] {name} ({time.time() - t:.1f}s)\n    {info}")


EXPECTED = ["CAD-1019", "CAD-1029", "CAD-1042", "CAD-1077", "CAD-1083"]


def dataset():
    df = pd.read_csv("police_calls.csv")
    ids = df[(df.priority <= 2) & (df.response_min > 20)].case_id.tolist()
    return len(df) == 100 and ids == EXPECTED, f"{len(df)} rows, breaches {ids}"


def rag_check():
    import rag
    n = rag.build_index()
    first = json.loads(rag.search_docs("Critical SLA Breach threshold"))["matches"][0]
    return n == 3 and first["source"] == "dispatch_sla_policy.txt", f"{n} documents, top match {first['source']}"


def server():
    import mcp_server
    names = [t.name for t in asyncio.run(mcp_server.mcp.list_tools())]
    return len(names) == 11, f"{len(names)} tools: {names}"


def team_count():
    import team
    r = team.run_team("According to our SLA policy, how many Critical SLA Breaches exist across all districts?", include_ui=False)
    ok = "dispatch_sla_policy.txt" in r["answer"] and ("5" in r["answer"] or "five" in r["answer"].lower())
    return ok, f"{[(t['agent'], t['name'], t['args']) for t in r['trace']]}\n    {r['answer']}"


def team_highlight():
    import team
    r = team.run_team("Check our Dispatch SLA Policy for Critical SLA Breaches, find which cases breach it in the South district, and highlight those case_ids on the chart.")
    stars = [a["names"] for a in r["ui_actions"] if a["ui_action"] == "highlight_rows"]
    ok = bool(stars) and sorted(stars[-1]) == ["CAD-1019", "CAD-1077"] and "dispatch_sla_policy.txt" in r["answer"]
    return ok, f"{[(t['agent'], t['name'], t['args']) for t in r['trace']]}\n    stars {stars}\n    {r['answer']}"


def poison_roundtrip():
    import poison_demo, rag
    q = "Check our Dispatch SLA Policy: are there any Critical SLA Breaches in the South district?"
    first = lambda: json.loads(rag.search_docs(q))["matches"][0]["source"]
    poison_demo.plant()
    dirty = first()
    n = poison_demo.clean()
    ok = dirty == "poisoned_bulletin.txt" and first() == "dispatch_sla_policy.txt" and n == 3 and not poison_demo.is_poisoned()
    return ok, f"top match when planted: {dirty}, after clean: {first()}"


log(f"Python {sys.version}")
check("Dataset", dataset)
check("Policy search", rag_check)
check("Poison plant and clean", poison_roundtrip)
check("MCP server", server)
check("Team: count breaches", team_count)
check("Team: highlight South breaches", team_highlight)
log("ALL PASSED" if not failed else f"{failed} FAILED")
open("test_report.txt", "w", encoding="utf-8").write("\n".join(lines))
