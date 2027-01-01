import importlib
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import mcp_client, team

importlib.reload(mcp_client)
importlib.reload(team)

st.set_page_config(page_title="Smart Police Dispatch Analytics", layout="wide")
st.markdown("""<style>
[data-testid="stMainBlockContainer"] { padding-top: 2.5rem; }
[data-testid="stMain"] h1 { font-size: 2rem; padding: 0 0 0.75rem; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { white-space: normal !important; overflow: visible !important; }
</style>""", unsafe_allow_html=True)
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
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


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
    st.header("Filters")
    st.multiselect("District", ALL_DISTRICTS, key="districts")
    st.multiselect("Priority", ALL_PRIORITIES, key="priorities")
    st.header("Chart")
    st.selectbox("Chart type", ["scatter", "bar"], key="chart_type", format_func=str.title)
    st.selectbox("X axis", list(df.columns), key="x_col", format_func=COLUMN.get)
    st.selectbox("Y axis", list(df.columns), key="y_col", format_func=COLUMN.get)
    st.button("Reset View & Chat", on_click=st.session_state.clear, width="stretch")

view = df[df["district"].isin(st.session_state.districts) & df["priority"].isin(st.session_state.priorities)]
breaches = view[(view["priority"] <= 2) & (view["response_min"] > SLA_LIMIT)]

# ---------- Martini stem: KPIs and quick insights ----------
st.title("Smart Police Dispatch Analytics")
# Dynamic KPI cards: every value follows the filters, the small line compares it with all the calls.
def compare(column: str) -> tuple[str, str]:
    """Average of the calls in view, and its gap from the average of all calls."""
    if view.empty:
        return "N/A", "No calls in view"
    now, overall = round(view[column].mean(), 1), round(df[column].mean(), 1)
    return f"{now:.1f}", f"{now - overall + 0.0:+.1f}"


urgent = view[view["priority"] <= 2]
breach_note = f"{len(breaches) / len(urgent):.0%} of Priority 1-2 calls" if len(urgent) else "No Priority 1-2 calls in view"
avg_time, time_gap = compare("response_min")
avg_units, units_gap = compare("units_sent")
gap_note = None if view.empty else "vs. all calls"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Calls in view", len(view), f"{len(view) / len(df):.0%} of all calls",
          delta_color="off", delta_arrow="off", border=True, height="stretch")
k2.metric("Average response time (min)", avg_time, time_gap, delta_description=gap_note,
          delta_color="off" if view.empty else "inverse",  # a longer response time is bad, so it is red
          delta_arrow="off" if view.empty else "auto", border=True, height="stretch")
k3.metric(f"Critical SLA breaches (over {SLA_LIMIT} min)", len(breaches), breach_note,
          delta_color="inverse" if len(breaches) else "off", delta_arrow="off", border=True, height="stretch")
k4.metric("Average units per call", avg_units, units_gap, delta_description=gap_note,
          delta_color="off", delta_arrow="off" if view.empty else "auto", border=True, height="stretch")

# The insight that is on screen now gets the red (primary) button.
ss = st.session_state
crit = df[(df["priority"] <= 2) & (df["response_min"] > SLA_LIMIT)]
insight1_on = ss.chart_type == "scatter" and ss.highlighted == crit["case_id"].tolist()
insight2_on = (ss.chart_type, ss.x_col, ss.y_col) == ("bar", "district", "response_min")
b1, b2 = st.columns(2)
if b1.button("Insight 1: Critical SLA breaches (Priority 1-2)", key="insight1", type="primary" if insight1_on else "secondary", width="stretch"):
    queue([
        {"ui_action": "set_filters", "districts": ALL_DISTRICTS, "priorities": [1, 2]},
        {"ui_action": "set_chart", "chart_type": "scatter", "x": "case_id", "y": "response_min"},
        {"ui_action": "draw_threshold_line", "value": SLA_LIMIT, "label": f"SLA limit: {SLA_LIMIT} min"},
        {"ui_action": "highlight_rows", "names": crit["case_id"].tolist()},
    ])
    st.rerun()
if b2.button("Insight 2: Average response time by district", key="insight2", type="primary" if insight2_on else "secondary", width="stretch"):
    queue([
        {"ui_action": "set_filters", "districts": ALL_DISTRICTS, "priorities": ALL_PRIORITIES},
        {"ui_action": "set_chart", "chart_type": "bar", "x": "district", "y": "response_min"},
        {"ui_action": "highlight_rows", "names": []},
    ])
    st.session_state.threshold_y = None
    st.rerun()

# ---------- Martini glass: chart and agent chat ----------
chart_col, chat_col = st.columns([3, 2])

with chart_col:
    x, y = st.session_state.x_col, st.session_state.y_col
    colors = dict(zip(ALL_DISTRICTS, PALETTE))
    shown = view
    if view.empty:
        st.info("No calls match the filters.")
    else:
        if st.session_state.chart_type == "bar":
            numeric = pd.api.types.is_numeric_dtype(shown[y])
            data = shown.assign(_y=shown[y]).groupby(x, as_index=False).agg(value=("_y", "mean" if numeric else "count"))
            data[x] = data[x].astype(str)
            fig = px.bar(data, x=x, y="value", text_auto=".1f",
                         labels={**COLUMN, "value": f"Average {COLUMN[y][0].lower()}{COLUMN[y][1:]}" if numeric else "Number of calls"},
                         color=x if x == "district" else None,
                         color_discrete_map=colors if x == "district" else None,
                         category_orders={"district": ALL_DISTRICTS},
                         color_discrete_sequence=PALETTE)
            fig.update_yaxes(rangemode="tozero")
            fig.update_layout(showlegend=False)
            fig.update_xaxes(type="category")
        else:
            fig = px.scatter(shown, x=x, y=y, color="district", color_discrete_map=colors, labels=COLUMN,
                             category_orders={"district": ALL_DISTRICTS}, hover_data=list(df.columns))
            fig.update_traces(marker=dict(size=8, opacity=0.75))
            stars = shown[shown["case_id"].isin(st.session_state.highlighted)]
            if len(stars):
                fig.add_trace(go.Scatter(
                    x=stars[x], y=stars[y], mode="markers+text", name="Agent highlight",
                    text=stars["case_id"], textposition="top center",
                    marker=dict(symbol="star", size=16, color=STAR_COLOR, line=dict(width=2, color="black")),
                ))
            if x == "case_id":
                fig.update_xaxes(categoryorder="array", categoryarray=shown["case_id"].tolist(), nticks=12)
            fig.update_layout(legend=dict(orientation="h", y=-0.32, title=None))
        if st.session_state.threshold_y is not None and y == "response_min":
            fig.add_hline(y=st.session_state.threshold_y, line_dash="dash", line_color="#D62728",
                          annotation_text=st.session_state.threshold_label, annotation_position="top left")
        fig.update_layout(height=460, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
    hidden = [c for c in st.session_state.highlighted if c not in set(view["case_id"])]
    if hidden:
        st.caption(f"Highlighted but hidden by the filters: {', '.join(hidden)}")

with chat_col:
    st.subheader("Ask the agents")
    box = st.container(height=380)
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
            with st.status("Policy → Data → UI: the team is working, about a minute...", expanded=True):
                try:
                    result = team.run_team(question)
                    reply = {"role": "assistant", "content": result["answer"], "trace": result["trace"]}
                    queue(result["ui_actions"])
                except Exception as e:
                    reply = {"role": "assistant", "content": f"The team could not answer: {e}\n\nCheck that Ollama is running and `{mcp_client.MODEL}` is installed."}
        st.session_state.messages.append({"id": n + 1, **reply})
        st.rerun()
