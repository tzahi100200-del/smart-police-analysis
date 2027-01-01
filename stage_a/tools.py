import os, json
import pandas as pd

CSV_PATH = os.environ.get("AGENT_CSV", "police_calls.csv")
df = pd.read_csv(CSV_PATH)
VALID_DISTRICTS = ["North", "South", "East", "West"]


# ---------- Data tools ----------
def dataset_info() -> str:
    """Return row count, column names, districts, and call_types in the active police dataset."""
    return json.dumps({
        "rows": len(df),
        "columns": list(df.columns),
        "districts": sorted(df["district"].unique().tolist()),
        "call_types": sorted(df["call_type"].unique().tolist()),
    })


def describe(column: str) -> str:
    """Return summary statistics (count, mean, min, max) of a numeric column over ALL districts together. For a value per district use aggregate."""
    if column not in df.columns:
        return json.dumps({"error": f"Unknown column: {column}"})
    s = df[column].describe()
    stats = {k: round(float(v), 2) for k, v in s.items() if k in ("count", "mean", "min", "max")}
    return json.dumps({"scope": "all districts together, use aggregate for one district", **stats})


def aggregate(group_by: str, metric: str, agg: str = "mean") -> str:
    """Group incidents by a category (district, call_type, priority) and compute mean, max, min, or count of metric."""
    if group_by not in df.columns or metric not in df.columns:
        return json.dumps({"error": "Invalid column name"})
    fn = agg if agg in ("mean", "max", "min", "count", "sum") else "mean"
    res = df.groupby(group_by)[metric].agg(fn).round(2).to_dict()
    return json.dumps({str(k): float(v) for k, v in res.items()})


def top(column: str, n: int = 5, ascending: bool = False) -> str:
    """Return top n incidents sorted by column (e.g. slowest response_min when ascending=False)."""
    if column not in df.columns:
        return json.dumps({"error": f"Unknown column: {column}"})
    sub = df.sort_values(by=column, ascending=ascending).head(int(n))
    return json.dumps(sub[["case_id", "district", "call_type", "priority", column]].to_dict(orient="records"))


def filter_rows(column: str, op: str, value: str, max_Priority: int | None = None) -> str:
    """Filter incidents by condition (op in '>', '<', '>=', '<=', '=='). Optionally restrict to priority <= max_Priority (e.g. 2 for Priority 1-2)."""
    if column not in df.columns:
        return json.dumps({"error": f"Unknown column: {column}"})
    work = df[df["priority"] <= int(max_Priority)] if max_Priority is not None else df
    s = work[column]
    val = float(value) if pd.api.types.is_numeric_dtype(s) else str(value)
    ops = {">": s > val, "<": s < val, ">=": s >= val, "<=": s <= val, "==": s == val}
    # From here to the end of highlight_rows the guide's page is cut off; completed from its description.
    if op not in ops:
        return json.dumps({"error": f"Unknown operator: {op}"})
    res = work[ops[op]]
    cols = ["case_id", "district", "call_type", "priority", "response_min", "units_sent"]
    return json.dumps({"count": int(len(res)), "rows": res[cols].head(12).to_dict(orient="records")})


# Guide section 8, upgrade 2
def audit_district_sla(sla_minutes: float = 20.0) -> str:
    """Audit Priority 1-2 emergency calls against sla_minutes threshold and return breach counts and case_ids per district."""
    emerg = df[df["priority"].isin([1, 2])]
    breaches = emerg[emerg["response_min"] > float(sla_minutes)]
    by_dist = breaches.groupby("district")["case_id"].apply(list).to_dict()
    return json.dumps({"total_breaches": int(len(breaches)), "breaches_by_district": by_dist})


# ---------- UI tools (return a command that the dashboard applies) ----------
def set_filters(districts: list[str] | None = None, priorities: list[int] | None = None) -> str:
    """Filter the dashboard by districts (North, South, East, West) and/or priorities (1, 2, 3)."""
    d = [x.title() for x in (districts or []) if x.title() in VALID_DISTRICTS]
    p = [int(x) for x in (priorities or []) if int(x) in (1, 2, 3)]
    return json.dumps({"ui_action": "set_filters", "districts": d, "priorities": p})


def set_chart(chart_type: str = "scatter", x: str = "case_id", y: str = "response_min") -> str:
    """Change the central chart: chart_type is 'scatter' or 'bar', x and y are column names."""
    if chart_type not in ("scatter", "bar") or x not in df.columns or y not in df.columns:
        return json.dumps({"error": "Invalid chart_type or column name"})
    return json.dumps({"ui_action": "set_chart", "chart_type": chart_type, "x": x, "y": y})


def highlight_rows(names: list[str]) -> str:
    """Highlight incidents on the chart with orange stars. names is a list of exact case_ids like CAD-1019."""
    known = set(df["case_id"])
    valid = [n.upper() for n in names if n.upper() in known]
    if not valid:
        return json.dumps({"error": "No valid case_ids given"})
    return json.dumps({"ui_action": "highlight_rows", "names": valid})


# Guide section 8, upgrade 1
def draw_threshold_line(value: float, label: str = "Policy SLA Limit") -> str:
    """Draw a horizontal dashed policy threshold line at y=value on the dashboard chart."""
    return json.dumps({"ui_action": "draw_threshold_line", "value": float(value), "label": label})
