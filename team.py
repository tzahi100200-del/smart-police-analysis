import ollama, mcp_client
import json, re
import pandas as pd
import rag, tools

POLICY_TOOLS = ["search_docs"]
DATA_TOOLS = ["dataset_info", "describe", "aggregate", "top", "filter_rows"]
UI_TOOLS = ["set_filters", "set_chart", "highlight_rows"]
UI_TRIGGERS = ("filter", "highlight", "chart", "plot", "show", "star", "bar", "scatter", "focus")

# Guide section 8: the two upgrade tools
DATA_TOOLS.append("audit_district_sla")
UI_TOOLS.append("draw_threshold_line")


def run_policy_specialist(question: str, csv_path: str = "police_calls.csv"):
    ans, tr, _, _ = mcp_client.run_mcp_agent(
        question, csv_path=csv_path, max_steps=2, allowed_tools=POLICY_TOOLS,
        role_prompt="You are the Police Policy Specialist. Call search_docs to extract exact SLA thresholds, rules, and source filenames.",
    )
    for t in tr: t["agent"] = "Policy Specialist"
    return ans, tr


def run_data_specialist(question: str, policy_notes: str, csv_path: str = "police_calls.csv"):
    prompt = f"Policy context:\n{policy_notes}\n\nDispatcher question: {question}"
    ans, tr, _, _ = mcp_client.run_mcp_agent(
        prompt, csv_path=csv_path, max_steps=3, allowed_tools=DATA_TOOLS,
        role_prompt="You are the Police Data Specialist. Use CSV tools (filter_rows, aggregate, top, describe) to compute exact counts and case_ids. For Critical SLA Breaches, call audit_district_sla with the minutes limit from the policy. For an average per district, call_type or priority, call aggregate. For the slowest or highest cases, call top.",
    )
    for t in tr: t["agent"] = "Data Specialist"
    return ans, tr


def run_ui_specialist(question: str, data_notes: str, csv_path: str = "police_calls.csv"):
    prompt = f"Data findings (including exact case_ids):\n{data_notes}\n\nUpdate the dashboard view for: {question}"
    ans, tr, _, ui = mcp_client.run_mcp_agent(
        prompt, csv_path=csv_path, max_steps=1, allowed_tools=UI_TOOLS,
        role_prompt="You are the Dashboard UI Specialist. Call highlight_rows with exact CAD-xxxx case_ids, set_filters, or set_chart as requested.",
    )
    for t in tr: t["agent"] = "UI Specialist"
    return ans, tr, ui


# ---------- Not in the guide: helpers for the cases where the 3B model skips or breaks a tool call ----------
ONLY_POLICY = "Find the policy rule needed for this request. Do only the policy search, other specialists do the rest.\nRequest: "
ONLY_DATA = "Get the numbers and case_ids needed for this request from the CSV tools. Do only the data lookup, another specialist updates the chart.\nRequest: "


def _worked(trace):
    """True if at least one tool call returned data and not an error."""
    for t in trace:
        try:
            r = json.loads(t["result"])
        except ValueError:
            continue
        if not (isinstance(r, dict) and "error" in r):
            return True
    return False


def _fallback(name, args, result):
    return {"step": 1, "agent": "Fallback (no model)", "name": name, "args": args, "result": result}


def _case_ids(trace, question, csv_path):
    """case_ids the data tools returned, limited to districts named in the question."""
    ids = []
    for t in reversed(trace):
        ids = list(dict.fromkeys(re.findall(r"CAD-\d+", t["result"])))
        if ids:
            break
    named = [d for d in tools.VALID_DISTRICTS if re.search(rf"\b{d}\b", question, re.I)]
    if ids and named:
        df = pd.read_csv(csv_path)
        in_scope = set(df[df["district"].isin(named)]["case_id"])
        ids = [i for i in ids if i in in_scope]
    return ids


def run_team(question: str, csv_path: str = "police_calls.csv", include_ui: bool = True) -> dict:
    full_trace, ui_actions = [], []
    pol_ans, pol_tr = run_policy_specialist(ONLY_POLICY + question, csv_path)
    if not _worked(pol_tr):
        pol_tr.append(_fallback("search_docs", {"query": question}, rag.search_docs(question)))
    full_trace.extend(pol_tr)
    best = {}
    for t in pol_tr:  # best-matching document of the last successful search
        try:
            best = json.loads(t["result"])["matches"][0]
        except (ValueError, KeyError, IndexError):
            pass

    # Hand over the retrieved policy text itself: the short summary sometimes drops the minutes limit.
    policy_notes = f"{best.get('text', '')}\n{pol_ans}"
    dat_ans, dat_tr = run_data_specialist(ONLY_DATA + question, policy_notes, csv_path)
    if not _worked(dat_tr) and re.search(r"breach|sla", question, re.I):
        limit = re.search(r"above (\d+) minutes", best.get("text", ""))
        minutes = float(limit.group(1)) if limit else 20.0
        dat_tr.append(_fallback("audit_district_sla", {"sla_minutes": minutes}, tools.audit_district_sla(minutes)))
    full_trace.extend(dat_tr)
    ids = _case_ids(dat_tr, question, csv_path)

    if include_ui and any(k in question.lower() for k in UI_TRIGGERS):
        notes = dat_ans + (f"\nExact case_ids: {', '.join(ids)}" if ids else "")
        _, ui_tr, ui_act = run_ui_specialist(question, notes, csv_path)
        full_trace.extend(ui_tr)
        numbers = [float(n) for n in re.findall(r"\b\d+\b", best.get("text", ""))]
        limit = re.search(r"above (\d+) minutes", best.get("text", ""))
        for a in ui_act:  # a threshold line must use a number that is written in the policy
            if a["ui_action"] == "draw_threshold_line" and limit and (a["value"] not in numbers or re.search(r"breach", question, re.I)):
                a["value"], a["label"] = float(limit.group(1)), f"Policy SLA Limit: {limit.group(1)} min"
        rows = tools.df[tools.df["case_id"].isin(ids)]
        for a in ui_act:  # a filter must not hide the cases that were found
            if a["ui_action"] == "set_filters" and ids:
                if a["priorities"] and not set(rows["priority"]) <= set(a["priorities"]): a["priorities"] = [1, 2, 3]
                if a["districts"] and not set(rows["district"]) <= set(a["districts"]): a["districts"] = list(tools.VALID_DISTRICTS)
        for a in ui_act:  # stars may only mark case_ids that the data tools returned
            if a["ui_action"] == "highlight_rows" and ids and any(n not in ids for n in a["names"]):
                a["names"] = list(ids)
        if ids and "highlight" in question.lower() and not any(a["ui_action"] == "highlight_rows" for a in ui_act):
            ui_act.append({"ui_action": "highlight_rows", "names": ids})
            full_trace.append(_fallback("highlight_rows", {"names": ids}, "UI Specialist did not call highlight_rows"))
        ui_actions.extend(ui_act)

    # The guide's page is cut off from here: combine the findings and cite the policy file.
    results = "\n".join(f"{t['name']}: {t['result'][:900]}" for t in dat_tr[-2:])
    scope = f"Case_ids that answer the question ({len(ids)}): {', '.join(ids)}\n" if ids else ""
    answer = ollama.chat(
        model=mcp_client.MODEL, options=mcp_client.LLM_OPTS,
        messages=[
            {"role": "system", "content": "You are the police dispatch team lead. Answer the dispatcher in 2-3 short sentences, using only the facts given. Never invent numbers or case_ids."},
            {"role": "user", "content": f"Question: {question}\n\nPolicy document: {best.get('text', '')[:600]}\n\nData tool results:\n{results}\n{scope}"},
        ],
    ).message.content or ""
    if best and f"[{best['source']}]" not in answer:
        answer = answer.rstrip() + f"\n\nSource: [{best['source']}]"
    return {"answer": answer, "trace": full_trace, "ui_actions": ui_actions}
