"""The four KPI cards at the top of the dashboard. Every number and mini chart follows the filters."""
from html import escape

import pandas as pd
import streamlit as st

BIN = 2.5  # minutes in one bar of the response time histogram
ALERT, GOOD, NEUTRAL = "#D62728", "#009E73", "#8A8F98"

CSS = """<style>
.kpi-wrap { container-type: inline-size; padding: 14px 0 4px; }
.kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
@container (max-width: 780px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@container (max-width: 400px) { .kpi-grid { grid-template-columns: minmax(0, 1fr); } }
.kpi { box-sizing: border-box; display: flex; flex-direction: column; padding: 20px; border-radius: 20px; background: #fff;
       border: 1px solid #E3E7EF; box-shadow: 0 1px 2px rgba(15,23,42,.05), 0 14px 32px -22px rgba(15,23,42,.28);
       transition: transform .18s, box-shadow .18s; }
.kpi:hover { transform: translateY(-3px); box-shadow: 0 20px 36px -20px rgba(15,23,42,.38); }
.kpi-label { display: flex; align-items: center; gap: 10px; min-height: 38px; font-size: 13.5px; font-weight: 600; line-height: 1.3; color: #46516E; }
.kpi-label .icon { display: grid; place-items: center; flex: none; width: 36px; height: 36px; border-radius: 11px; font-size: 20px;
                   color: var(--accent); background: color-mix(in srgb, var(--accent) 13%, white); }
.kpi-value { margin-top: 12px; font-size: 42px; font-weight: 700; letter-spacing: -.035em; line-height: 1.1; white-space: nowrap; }
.kpi-value small { letter-spacing: 0; font-size: 14px; font-weight: 500; opacity: .65; margin-left: 5px; }
.kpi-note { font-size: 12px; margin: 5px 0 12px; min-height: 18px; line-height: 1.5; }
.kpi-note b { color: var(--tone); }
.kpi-visual { margin-top: auto; height: 76px; font-size: 11.5px; line-height: 1.3; }
.kpi-stack { display: flex; gap: 2px; height: 14px; margin-bottom: 10px; }
.kpi-stack i { border-radius: 3px; }
.kpi-legend { display: grid; grid-template-columns: 1fr 1fr; gap: 5px 12px; }
.kpi-legend span { display: flex; align-items: center; gap: 6px; }
.kpi-legend b { margin-left: auto; }
.kpi-dot { width: 9px; height: 9px; border-radius: 50%; flex: none; }
.kpi-hist { position: relative; display: flex; align-items: flex-end; gap: 2px; height: 56px;
            border-bottom: 1px solid rgba(128,128,128,.45); }
.kpi-hist i { flex: 1; border-radius: 3px 3px 0 0; }
.kpi-limit { position: absolute; top: 0; bottom: 0; border-left: 2px dashed #D62728; }
.kpi-axis { position: relative; height: 16px; margin-top: 3px; }
.kpi-axis span { position: absolute; white-space: nowrap; }
.kpi-cells { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; text-align: center; }
.kpi-cells div { border-radius: 7px; padding: 5px 0 4px; background: rgba(128,128,128,.1); }
.kpi-cells div.on { background: rgba(214,39,40,.14); }
.kpi-cells b { display: block; font-size: 17px; line-height: 1.2; }
.kpi-foot { margin-top: 7px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-row { display: grid; grid-template-columns: 68px 1fr 22px; align-items: center; gap: 6px; height: 19px; }
.kpi-row i { display: block; height: 8px; border-radius: 0 4px 4px 0; }
.kpi-row b { text-align: right; }
.kpi-grid.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
@container (max-width: 560px) { .kpi-grid.two { grid-template-columns: minmax(0, 1fr); } }
.kpi-two .kpi-label { font-size: 15px; }
.kpi-checks { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 6px; text-align: center; }
.kpi-checks div { border-radius: 7px; padding: 5px 0 4px; }
.kpi-checks b { display: block; font-size: 17px; line-height: 1.2; }
@media (prefers-reduced-motion: reduce) { .kpi, .kpi:hover { transition: none; transform: none; } }
</style>"""


def card(icon: str, accent: str, label: str, value: str, unit: str, note: str, visual: str, tone: str = NEUTRAL) -> str:
    return (f'<div class="kpi" style="--accent:{accent};--tone:{tone}"><div class="kpi-label"><span class="icon">{icon}</span>{label}</div>'
            f'<div class="kpi-value">{value}<small>{unit}</small></div>'
            f'<div class="kpi-note">{note}</div><div class="kpi-visual">{visual}</div></div>')


def gap(view: pd.DataFrame, df: pd.DataFrame, column: str) -> tuple[str, float, str]:
    """Average of the calls in view, its gap from the average of all calls, and the gap as text."""
    if view.empty:
        return "N/A", 0, "No calls in view"
    now, overall = round(view[column].mean(), 1), round(df[column].mean(), 1)
    diff = round(now - overall, 1)
    if diff == 0:
        return f"{now:.1f}", 0, f"<b>=</b> Same as all calls ({overall:.1f})"
    return f"{now:.1f}", diff, f"<b>{'▲' if diff > 0 else '▼'} {abs(diff):.1f}</b> vs. all calls ({overall:.1f})"


def calls_card(view, df, colors):
    counts = {d: int((view["district"] == d).sum()) for d in colors}
    bar = "".join(f'<i style="flex:{n};background:{colors[d]}" title="{d}: {n} calls"></i>' for d, n in counts.items() if n)
    legend = "".join(f'<span><i class="kpi-dot" style="background:{colors[d]}"></i>{d}<b>{n}</b></span>' for d, n in counts.items())
    return card("call", "#0072B2", "Calls in view", str(len(view)), f"of {len(df)}", f"{len(view) / len(df):.0%} of all calls",
                f'<div class="kpi-stack">{bar}</div><div class="kpi-legend">{legend}</div>')


def response_card(view, df, sla_limit):
    value, diff, note = gap(view, df, "response_min")
    bins = int(-(-max(df["response_min"].max(), sla_limit + BIN) // BIN))
    # A bar covers (start, end], so a call of exactly the limit is not counted as over it.
    counts = pd.cut(view["response_min"], [i * BIN for i in range(bins + 1)]).value_counts(sort=False).tolist()
    top = max(counts) or 1
    bars = "".join(f'<i style="height:{n / top * 100:.0f}%;background:{ALERT if i * BIN >= sla_limit else "#56A3D0"}" '
                   f'title="{i * BIN:g}-{(i + 1) * BIN:g} min: {n} calls"></i>' for i, n in enumerate(counts))
    limit = sla_limit / (bins * BIN) * 100
    return card("timer", "#2E86B8", "Average response time (min)", value, "" if view.empty else "min", note,
                f'<div class="kpi-hist">{bars}<div class="kpi-limit" style="left:{limit:.1f}%"></div></div>'
                f'<div class="kpi-axis"><span style="left:0">0</span>'
                f'<span style="left:{limit:.1f}%;transform:translateX(-50%)">{sla_limit} min limit</span></div>',
                ALERT if diff > 0 else GOOD if diff < 0 else NEUTRAL)  # slower is bad, faster is good


def breaches_card(view, breaches, colors, sla_limit):
    urgent = int((view["priority"] <= 2).sum())
    if not urgent:
        note, tone = "No Priority 1-2 calls in view", NEUTRAL
    elif breaches.empty:
        note, tone = f"<b>✔ None</b> of {urgent} Priority 1-2 calls", GOOD
    else:
        note, tone = f"<b>⚠ {len(breaches) / urgent:.0%}</b> of Priority 1-2 calls", ALERT
    cells = ""
    for d in colors:
        n = int((breaches["district"] == d).sum())
        cells += f'<div class="{"on" if n else ""}" title="{d}: {n} breaches"><b>{n}</b>{d}</div>'
    foot = ""
    if len(breaches):
        worst = breaches.loc[breaches["response_min"].idxmax()]
        foot = f'Slowest: <b>{escape(worst["case_id"])}</b>, {worst["response_min"]:.1f} min'
    return card("warning", tone if urgent else NEUTRAL, f"Critical SLA breaches (over {sla_limit} min)", str(len(breaches)), "", note,
                f'<div class="kpi-cells">{cells}</div><div class="kpi-foot">{foot}</div>', tone)


def units_card(view, df):
    value, _, note = gap(view, df, "units_sent")
    means = view.groupby("call_type")["units_sent"].mean()
    top = df.groupby("call_type")["units_sent"].mean().max() * 1.25
    rows = ""
    for t in sorted(df["call_type"].unique()):
        m = means.get(t)
        width, text = (0, "–") if m is None else (min(m / top, 1) * 100, f"{m:.1f}")
        rows += (f'<div class="kpi-row" title="{escape(t)}: {text} units per call"><span>{escape(t)}</span>'
                 f'<span><i style="width:{width:.0f}%;background:#7A6FB0"></i></span><b>{text}</b></div>')
    return card("local_police", "#6D5FB5", "Average units per call", value, "" if view.empty else "units", note, rows)


def show(view: pd.DataFrame, df: pd.DataFrame, breaches: pd.DataFrame, colors: dict, sla_limit: int):
    cards = (calls_card(view, df, colors) + response_card(view, df, sla_limit)
             + breaches_card(view, breaches, colors, sla_limit) + units_card(view, df))
    st.html(f'{CSS}<div class="kpi-wrap"><div class="kpi-grid">{cards}</div></div>')


def show_eval(res: pd.DataFrame, colors: dict):
    """Evaluation Lab: one card per mode, with the result of every question."""
    cards = ""
    for mode, color in colors.items():
        rows = res[res["mode"] == mode]
        if rows.empty:
            continue
        passed, n = int(rows["passed"].sum()), len(rows)
        checks = "".join(
            f'<div style="background:{"rgba(0,158,115,.16)" if r.passed else "rgba(214,39,40,.14)"}" title="{escape(r.question)}">'
            f'<b>{"✔" if r.passed else "✘"}</b>{escape(r.id)}</div>' for r in rows.itertuples())
        tone = GOOD if passed == n else ALERT
        cards += card("smart_toy" if mode == "Single Agent" else "groups", color, mode, f"{passed / n:.0%}", "correct answers",
                      f'<b>{passed} of {n}</b> questions, {rows["seconds"].mean():.0f} seconds on average',
                      f'<div class="kpi-checks">{checks}</div><div class="kpi-foot">Point at a question to read it</div>', tone)
    st.html(f'{CSS}<div class="kpi-wrap kpi-two"><div class="kpi-grid two">{cards}</div></div>')
