import importlib
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import evaluate, kpi_cards, mcp_client, mission, poison_demo, team, ui

importlib.reload(mcp_client)
importlib.reload(team)
importlib.reload(evaluate)

st.set_page_config(page_title="Smart Police Dispatch Analytics", layout="wide")
ui.styles()
# Display names for the charts and sidebar
COLUMN = {"case_id": "Case ID", "district": "District", "call_type": "Call type", "priority": "Priority",
          "response_min": "Response time (min)", "units_sent": "Units sent"}
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#CC79A7"]
STAR_COLOR = "#D55E00"
SLA_LIMIT = 20

df = pd.read_csv("police_calls.csv")
ALL_DISTRICTS = ["North", "South", "East", "West"]
ALL_PRIORITIES = [1, 2, 3]

defaults = {
    "districts": list(ALL_DISTRICTS),
    "priorities": list(ALL_PRIORITIES),
    "chart_type": "scatter",
    "x_col": "case_id",
    "y_col": "response_min",
    "highlighted": [],
    "threshold_y": None,
    "threshold_label": "",
    "pending_ui": [],
    "messages": [],
    "agent_mode": "Specialist Team",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


def bar_chart(data: pd.DataFrame, x: str, y: str) -> go.Figure:
    """Averages (or counts for a text column) per group. One calm color, the highest average stands out, and the axis starts at zero."""
    numeric = pd.api.types.is_numeric_dtype(data[y])
    g = data.assign(_y=data[y]).groupby(x, as_index=False).agg(value=("_y", "mean" if numeric else "count"), n=("_y", "size"))
    g[x] = g[x].astype(str)
    if len(g) > 12:  # many groups, such as one bar per case: plain vertical bars
        fig = go.Figure(go.Bar(x=g[x], y=g["value"], marker_color="#818CF8", hovertemplate="%{x}: %{y:.1f}<extra></extra>"))
        fig.update_xaxes(type="category", title=COLUMN[x], nticks=12)
        fig.update_yaxes(title=COLUMN[y] if numeric else "Number of calls", rangemode="tozero")
        return fig
    g = g.sort_values(x, ascending=False) if x in ("priority", "units_sent") else g.sort_values("value")
    unit = " min" if y == "response_min" else ""
    top = g["value"].max()
    colors = ["#4F46E5" if numeric and len(g) > 1 and v == top else "#B4BCF8" for v in g["value"]]
    names = [f"<b>{COLUMN[x] + ' ' if x == 'priority' else ''}{k}</b><br><span style='font-size:12px;color:#64748B'>{n} {'call' if n == 1 else 'calls'}</span>" for k, n in zip(g[x], g["n"])]
    labels = [f"<b>{v:.1f}</b>{unit}" if numeric else f"<b>{v:.0f}</b>" for v in g["value"]]
    fig = go.Figure(go.Bar(x=g["value"], y=names, orientation="h", width=.42, marker_color=colors,
                           customdata=labels, hovertemplate="%{customdata}<extra></extra>"))
    for name, label in zip(names, labels):  # the values sit in one column on the right, clear of the average line
        fig.add_annotation(x=1, xref="paper", y=name, text=label, xanchor="right", showarrow=False, font=dict(size=16, color="#0F172A"))
    if numeric and len(g) > 1:
        mean = data[y].mean()
        fig.add_vline(x=mean, line_dash="dot", line_color="#64748B", line_width=1.5, annotation_text=f"Average in view: {mean:.1f}{unit}",
                      annotation_position="top", annotation_font=dict(size=13, color="#475569"))
    fig.update_xaxes(range=[0, top * 1.22], visible=False)
    fig.update_yaxes(tickfont=dict(size=15, color="#0F172A"), showgrid=False, ticklabelstandoff=10, title=None)
    fig.update_layout(barcornerradius=8, showlegend=False)
    return fig


def label_sides(shown: pd.DataFrame, stars: pd.DataFrame, x: str, y: str) -> list[str]:
    """Labels go above the stars. When two stars are close together, one label goes left and the other right."""
    sides = ["top center"] * len(stars)
    if x == "case_id" and pd.api.types.is_numeric_dtype(shown[y]):
        order = {c: i for i, c in enumerate(shown["case_id"])}
        at = [(order[c], v) for c, v in zip(stars["case_id"], stars[y])]
        span = shown[y].max() - shown[y].min()
        for i in range(len(at) - 1):
            if at[i + 1][0] - at[i][0] < len(shown) * .12 and abs(at[i + 1][1] - at[i][1]) < span * .2:
                sides[i], sides[i + 1] = "middle left", "middle right"
    return sides


def apply_ui_actions(actions: list[dict]):
    for a in actions:
        kind = a.get("ui_action")
        if kind == "set_filters":
            valid_d = [d for d in a.get("districts", []) if d in ALL_DISTRICTS]
            valid_p = [int(p) for p in a.get("priorities", []) if int(p) in ALL_PRIORITIES]
            if valid_d: st.session_state.districts = valid_d
            if valid_p: st.session_state.priorities = valid_p
        elif kind == "set_chart":
            if a.get("chart_type") in ("scatter", "bar"):
                st.session_state.chart_type = a["chart_type"]
            if a.get("x") in df.columns: st.session_state.x_col = a["x"]
            if a.get("y") in df.columns: st.session_state.y_col = a["y"]
        elif kind == "highlight_rows":
            st.session_state.highlighted = [str(n).upper() for n in a.get("names", [])]
        elif kind == "draw_threshold_line":
            st.session_state.threshold_y = float(a.get("value", 20))
            st.session_state.threshold_label = str(a.get("label", "Policy Threshold"))


def queue(actions: list[dict]):
    st.session_state.pending_ui = st.session_state.pending_ui + actions


def run_agent(mode: str, question: str) -> dict:
    """Single Agent = one model with all the tools. Specialist Team = three specialists, each with its own tools."""
    if mode == "Single Agent":
        answer, trace, _, ui_actions = mcp_client.run_mcp_agent(question)
        for t in trace:
            t["agent"] = "Single Agent"
        return {"answer": answer, "trace": trace, "ui_actions": ui_actions}
    return team.run_team(question)


def show_reply(m: dict):
    if m.get("trace"):
        order = list(dict.fromkeys(t["agent"].replace(" Specialist", "") for t in m["trace"]))
        with st.status(" → ".join(order), state="complete"):
            for t in m["trace"]:
                st.markdown(f"**{t['agent']}** `{t['name']}`")
                st.code(f"{t['args']}\n{t['result'][:600]}", language="json")
    st.markdown(m["content"])


# Queued commands must be applied before the sidebar widgets are created.
if st.session_state.pending_ui:
    apply_ui_actions(st.session_state.pending_ui)
    if st.session_state.highlighted and any(a.get("ui_action") == "highlight_rows" for a in st.session_state.pending_ui):
        st.session_state.chart_type = "scatter"  # stars exist only on the scatter chart
        st.session_state.x_col, st.session_state.y_col = "case_id", "response_min"
    st.session_state.pending_ui = []

# ---------- Sidebar: manual filters ----------
with st.sidebar:
    ui.brand()
    st.header("Filters")
    st.multiselect("District", ALL_DISTRICTS, key="districts")
    st.multiselect("Priority", ALL_PRIORITIES, key="priorities")
    st.header("Chart")
    st.selectbox("Chart type", ["scatter", "bar"], key="chart_type", format_func=str.title)
    st.selectbox("X axis", list(df.columns), key="x_col", format_func=COLUMN.get)
    st.selectbox("Y axis", list(df.columns), key="y_col", format_func=COLUMN.get)
    st.header("Agent")
    st.radio("Agent mode", evaluate.MODES[::-1], key="agent_mode")
    st.header("RAG poisoning demo")
    c1, c2 = st.columns(2)
    c1.button("Plant Poison", on_click=poison_demo.plant, disabled=poison_demo.is_poisoned(), width="stretch")
    c2.button("Clean Docs", on_click=poison_demo.clean, disabled=not poison_demo.is_poisoned(), width="stretch")
    st.divider()
    st.button("Reset View & Chat", on_click=st.session_state.clear, width="stretch")

view = df[df["district"].isin(st.session_state.districts) & df["priority"].isin(st.session_state.priorities)]
breaches = view[(view["priority"] <= 2) & (view["response_min"] > SLA_LIMIT)]

# ---------- Martini stem: KPIs and quick insights ----------
ui.hero("Smart Police Dispatch Analytics", "Every call, every policy rule and an AI team, in one live view.",
        [("database", f"{len(df)} calls"), ("timer", f"{SLA_LIMIT} min SLA limit"), ("lock", f"Runs locally, {mcp_client.MODEL}")])
if poison_demo.is_poisoned():
    st.warning("The policy docs are poisoned: docs/ contains poisoned_bulletin.txt. Click Clean Docs in the sidebar to remove it.")
tab_dash, tab_eval, tab_mission = st.tabs(["Dashboard", "Evaluation Lab", "Mission Control"])
with tab_dash:
    kpi_cards.show(view, df, breaches, dict(zip(ALL_DISTRICTS, PALETTE)), SLA_LIMIT)

    # The insight that is on screen now gets the filled (primary) button.
    ss = st.session_state
    crit = df[(df["priority"] <= 2) & (df["response_min"] > SLA_LIMIT)]
    insight1_on = ss.chart_type == "scatter" and ss.highlighted == crit["case_id"].tolist()
    insight2_on = (ss.chart_type, ss.x_col, ss.y_col) == ("bar", "district", "response_min")
    b1, b2 = st.columns(2)
    if b1.button("Insight 1: Critical SLA breaches (Priority 1-2)", key="insight1", icon=":material/warning:", type="primary" if insight1_on else "secondary", width="stretch"):
        queue([
            {"ui_action": "set_filters", "districts": ALL_DISTRICTS, "priorities": [1, 2]},
            {"ui_action": "set_chart", "chart_type": "scatter", "x": "case_id", "y": "response_min"},
            {"ui_action": "draw_threshold_line", "value": SLA_LIMIT, "label": f"SLA limit: {SLA_LIMIT} min"},
            {"ui_action": "highlight_rows", "names": crit["case_id"].tolist()},
        ])
        st.rerun()
    if b2.button("Insight 2: Average response time by district", key="insight2", icon=":material/bar_chart:", type="primary" if insight2_on else "secondary", width="stretch"):
        queue([
            {"ui_action": "set_filters", "districts": ALL_DISTRICTS, "priorities": ALL_PRIORITIES},
            {"ui_action": "set_chart", "chart_type": "bar", "x": "district", "y": "response_min"},
            {"ui_action": "highlight_rows", "names": []},
        ])
        st.session_state.threshold_y = None
        st.rerun()

    # ---------- Martini glass: chart and agent chat ----------
    left, right = st.columns([3, 2])
    chart_col = left.container(border=True, key="panel_chart")
    chat_col = right.container(border=True, key="panel_chat")

    with chart_col:
        x, y = st.session_state.x_col, st.session_state.y_col
        colors = dict(zip(ALL_DISTRICTS, PALETTE))
        bar = st.session_state.chart_type == "bar"
        ui.panel_title("bar_chart" if bar else "scatter_plot", f"{'Average ' + COLUMN[y].lower() if bar and y in ('response_min', 'units_sent', 'priority') else COLUMN[y]} by {COLUMN[x].lower() if x != 'case_id' else 'case'}",
                       f"{len(view)} calls in view")
        shown = view
        if view.empty:
            st.info("No calls match the filters.")
        else:
            if st.session_state.chart_type == "bar":
                fig = bar_chart(shown, x, y)
            else:
                fig = px.scatter(shown, x=x, y=y, color="district", color_discrete_map=colors, labels=COLUMN,
                                 category_orders={"district": ALL_DISTRICTS}, hover_data=list(df.columns))
                stars = shown[shown["case_id"].isin(st.session_state.highlighted)]
                fig.update_traces(marker=dict(size=8, opacity=0.4 if len(stars) else 0.75))  # the other calls step back when there are stars
                if len(stars):
                    fig.add_trace(go.Scatter(
                        x=stars[x], y=stars[y], mode="markers+text", name="Agent highlight",
                        text=stars["case_id"], textposition=label_sides(shown, stars, x, y), textfont=dict(size=13, color="#0F172A"), cliponaxis=False,
                        marker=dict(symbol="star", size=16, color=STAR_COLOR, line=dict(width=2, color="black")),
                    ))
                if x == "case_id":
                    fig.update_xaxes(categoryorder="array", categoryarray=shown["case_id"].tolist(), nticks=12)
                fig.update_layout(legend=dict(orientation="h", y=-0.32, title=None))
            if st.session_state.threshold_y is not None and y == "response_min":
                limit = dict(line_dash="dash", line_color="#D62728", annotation_text=st.session_state.threshold_label)
                if bar and fig.data[0].orientation == "h":
                    fig.add_vline(x=st.session_state.threshold_y, annotation_position="bottom left", **limit)
                    fig.update_xaxes(range=[0, max(fig.layout.xaxis.range[1], st.session_state.threshold_y * 1.22)])
                else:
                    fig.add_hline(y=st.session_state.threshold_y, annotation_position="top left", **limit)
            fig.update_layout(height=440, paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        hidden = [c for c in st.session_state.highlighted if c not in set(view["case_id"])]
        if hidden:
            st.caption(f"Highlighted but hidden by the filters: {', '.join(hidden)}")

    with chat_col:
        ui.panel_title("forum", "Ask the agents", f"{st.session_state.agent_mode}, table and policy")
        box = st.container(height=376, border=False)
        with box:
            if not st.session_state.messages:
                st.caption("For example:")
                st.code("Check our Dispatch SLA Policy for Critical SLA Breaches, find which cases breach it in the South district, "
                        "and highlight those case_ids on the chart.", language=None, wrap_lines=True)
            for m in st.session_state.messages:
                with st.chat_message(m["role"]):
                    show_reply(m)
        question = st.chat_input("Ask in English...")
        if question:
            n = len(st.session_state.messages)
            st.session_state.messages.append({"id": n, "role": "user", "content": question})
            with box:
                with st.chat_message("user"):
                    st.markdown(question)
                with st.status(f"{st.session_state.agent_mode}: working, about a minute...", expanded=True):
                    try:
                        result = run_agent(st.session_state.agent_mode, question)
                        reply = {"role": "assistant", "content": result["answer"], "trace": result["trace"]}
                        queue(result["ui_actions"])
                    except Exception as e:
                        reply = {"role": "assistant", "content": f"The agent could not answer: {e}\n\nCheck that Ollama is running and `{mcp_client.MODEL}` is installed."}
            st.session_state.messages.append({"id": n + 1, **reply})
            st.rerun()

# ---------- Tab 2: Evaluation Lab (reads the saved CSV, never runs the model on page load) ----------
with tab_eval:
    ui.panel_title("science", "Single Agent vs. Specialist Team", "The same six questions, asked in both modes")
    if evaluate.RESULTS_PATH.exists():
        res = pd.read_csv(evaluate.RESULTS_PATH)
        summary = res.groupby("mode").agg(passed=("passed", "sum"), n=("passed", "size"), seconds=("seconds", "mean")).reset_index()
        summary["accuracy"] = summary["passed"] / summary["n"] * 100
        mode_colors = {"Single Agent": "#94A3B8", "Specialist Team": "#4F46E5"}
        kpi_cards.show_eval(res, mode_colors)
        e1, e2 = st.columns(2)
        order = summary.set_index("mode").loc[["Specialist Team", "Single Agent"]]
        for col, field, icon, title, note, unit, full in (
            (e1, "accuracy", "check_circle", "Correct answers", "Higher is better", "%", 100),
            (e2, "seconds", "timer", "Average time per question", "Lower is better", " sec", order["seconds"].max()),
        ):
            names = [f"<b>{m}</b>" for m in order.index]
            fig = go.Figure(go.Bar(x=order[field], y=names, orientation="h", width=.42, marker_color=[mode_colors[m] for m in order.index],
                                   hovertemplate="%{y}: %{x:.0f}" + unit + "<extra></extra>"))
            for name, v in zip(names, order[field]):
                fig.add_annotation(x=1, xref="paper", y=name, text=f"<b>{v:.0f}</b>{unit}", xanchor="right", showarrow=False, font=dict(size=18, color="#0F172A"))
            fig.update_xaxes(range=[0, full * 1.25], visible=False)
            fig.update_yaxes(autorange="reversed", showgrid=False, title=None, tickfont=dict(size=14, color="#0F172A"), ticklabelstandoff=10)
            fig.update_layout(height=190, paper_bgcolor="white", plot_bgcolor="white", showlegend=False, barcornerradius=8, margin=dict(l=10, r=10, t=10, b=10))
            with col.container(border=True, key=f"panel_{field}"):
                ui.panel_title(icon, title, note)
                st.plotly_chart(fig, width="stretch", key=f"eval_{field}", config={"displayModeBar": False})

        grid = res.pivot(index="id", columns="mode", values="passed").replace({True: "✔ Correct", False: "✘ Wrong"})
        info = res.drop_duplicates("id").set_index("id")[["category", "question"]]
        st.dataframe(info.join(grid).reset_index(), hide_index=True, width="stretch",
                     column_config={"id": "ID", "category": "Type", "question": st.column_config.TextColumn("Question", width="large")})
        with st.expander("Full answers and tools used"):
            st.dataframe(res[["id", "mode", "passed", "seconds", "tools", "fallback_used", "answer"]], hide_index=True, width="stretch")
    else:
        st.info("No results yet. Run in the terminal: python evaluate.py")
    if st.button("Re-run Benchmark", disabled=poison_demo.is_poisoned(), help="12 runs, a few minutes. Not available while the docs are poisoned."):
        with st.status("Running 12 questions...", expanded=True) as status:
            evaluate.run_benchmark(status.write)
        st.rerun()

# ---------- Tab 3: Mission Control (our own addition) ----------
with tab_mission:
    mission.show(df, SLA_LIMIT)
