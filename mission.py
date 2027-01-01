"""Mission Control tab: a response radar, a GO / NO-GO board and the smallest plan that removes every breach.
Everything here is plain arithmetic on police_calls.csv. No model is called."""
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

CENTER = {"North": 0, "East": 90, "South": 180, "West": 270}  # the districts are compass directions
RED, PLAN, STAR, INK, DIM = "#C62828", "#4F46E5", "#D55E00", "#0F172A", "#64748B"
DISTRICT = {"North": "#0072B2", "South": "#E69F00", "East": "#009E73", "West": "#CC79A7"}  # the same colors as the main chart
FONT = dict(family="Segoe UI Variable Text, Segoe UI, sans-serif", color=INK, size=13)
TIP = dict(bgcolor="white", bordercolor="#CBD5E1", font=dict(color=INK))

CSS = """<style>
.st-key-mission { padding: 28px 30px; border-radius: 24px; color: #0F172A; background: #fff; border: 1px solid #E6E9F2;
  box-shadow: 0 12px 32px -18px rgba(15,23,42,.25); }
.mc-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 14px 30px; }
.mc-kicker { font-size: 12px; font-weight: 700; letter-spacing: .18em; color: #4F46E5; }
.mc-top h2 { margin: 4px 0 0; padding: 0; font-size: 34px; font-weight: 700; letter-spacing: -.03em; line-height: 1.15; color: #0F172A; }
.mc-top p { margin: 0; max-width: 430px; font-size: 14.5px; line-height: 1.5; color: #475569; }
@media (max-width: 1250px) { .st-key-mission [data-testid="stHorizontalBlock"]:has(.st-key-mc_radar) { flex-wrap: wrap; }
  .st-key-mission [data-testid="stHorizontalBlock"]:has(.st-key-mc_radar) > [data-testid="stColumn"] { flex: 1 1 100%; min-width: 100%; } }
.mc-board { container-type: inline-size; }
.mc-poll { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
@container (max-width: 640px) { .mc-poll { grid-template-columns: repeat(2, 1fr); } }
.mc-poll div { padding: 14px 18px; border-radius: 16px; border: 1px solid; }
.mc-poll div.go { border-color: #BFE5D3; background: #F1FAF6; } .mc-poll div.no { border-color: #F3C6C6; background: #FDF3F3; }
.mc-poll small { display: block; font-size: 13px; color: #475569; }
.mc-poll b { display: block; font-size: 25px; letter-spacing: -.01em; line-height: 1.3; }
.go b { color: #046C4E; } .no b { color: #B42318; }
.mc-h { font-size: 17px; font-weight: 700; color: #0F172A; } .mc-s { font-size: 13px; line-height: 1.45; color: #475569; }
.mc-duel { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.mc-duel div { padding: 14px 16px; border-radius: 16px; background: #F8FAFC; border: 1px solid #E6E9F2; }
.mc-duel div.win { border-color: #C7C9F7; background: #F3F3FE; }
.mc-duel b { display: block; font-size: 29px; letter-spacing: -.03em; line-height: 1.25; } .win b { color: #4338CA; }
.mc-duel small { font-size: 12.5px; line-height: 1.4; color: #475569; display: block; }
</style>"""


def late_calls(df: pd.DataFrame, limit: float) -> pd.DataFrame:
    """Priority 1-2 calls over the limit, closest to the limit first. total = minutes needed to fix this call and all before it."""
    late = df[(df["priority"] <= 2) & (df["response_min"] > limit)].copy()
    late["excess"] = (late["response_min"] - limit).round(1)
    late = late.sort_values("excess")
    late["total"] = late["excess"].cumsum().round(1)
    return late


def radar(df: pd.DataFrame, left: pd.DataFrame, fixed: pd.DataFrame, limit: float) -> go.Figure:
    """Direction = district, distance from the center = response time. Play replays the calls in case order."""
    d = df.reset_index(drop=True).copy()
    nth = d.groupby("district").cumcount()
    size = d.groupby("district")["case_id"].transform("size")
    d["angle"] = d["district"].map(CENTER) + (nth + .5) / size * 76 - 38
    d["r"] = d["response_min"].where(~d["case_id"].isin(fixed["case_id"]), limit)
    d["tip"] = d["case_id"] + "<br>" + d["district"] + ", " + d["call_type"] + ", Priority " + d["priority"].astype(str) + "<br>" + d["response_min"].astype(str) + " min"

    def dots(now: int) -> list:
        seen = d.iloc[:now]
        normal = seen[~seen["case_id"].isin([*left["case_id"], *fixed["case_id"]])]
        out = []
        for name, color in DISTRICT.items():
            p = normal[normal["district"] == name]
            out.append(go.Scatterpolar(r=p["r"], theta=p["angle"], mode="markers", name=name, hovertext=p["tip"], hoverinfo="text",
                                       marker=dict(size=8, color=color, opacity=.85)))
        p = seen[seen["case_id"].isin(left["case_id"])]
        out.append(go.Scatterpolar(r=p["r"], theta=p["angle"], mode="markers+text", name="Breach", text=p["case_id"], textposition="top center",
                                   hovertext=p["tip"], hoverinfo="text", textfont=dict(color=INK, size=11),
                                   marker=dict(size=17, symbol="star", color=STAR, line=dict(width=1.5, color="black"))))
        p = seen[seen["case_id"].isin(fixed["case_id"])]
        out.append(go.Scatterpolar(r=p["r"], theta=p["angle"], mode="markers", name="Fixed in the plan", hovertext=p["tip"], hoverinfo="text",
                                   marker=dict(size=13, symbol="diamond", color=PLAN, line=dict(width=1.5, color="white"))))
        return out

    def counter(now: int) -> list:
        n = int(d.iloc[:now]["case_id"].isin(left["case_id"]).sum())
        return [dict(text=f"<b>{now}</b> of {len(d)} calls   <b>{n}</b> over the limit", x=1, y=1.1, xref="paper", yref="paper",
                     xanchor="right", showarrow=False, font=dict(size=14, color=INK))]

    ring = go.Scatterpolar(r=[limit] * 73, theta=[i * 5 for i in range(73)], mode="lines", name=f"{limit:g} min limit", hoverinfo="skip",
                           line=dict(color=RED, width=2.5, dash="dash"))
    fig = go.Figure([ring, *dots(len(d))])
    steps = [*range(2, len(d), 2), len(d)]
    fig.frames = [go.Frame(data=dots(now), traces=list(range(1, 7)),
                           layout=dict(annotations=counter(now)), name=str(now)) for now in steps]
    fig.update_layout(
        height=590, margin=dict(l=30, r=30, t=64, b=10), paper_bgcolor="rgba(0,0,0,0)", font=FONT, annotations=counter(len(d)),
        legend=dict(orientation="h", y=-.06, x=.5, xanchor="center"), hoverlabel=TIP,
        polar=dict(bgcolor="#FAFBFE",
                   radialaxis=dict(range=[0, 32], tickvals=[10, 20, 30], ticksuffix=" min", angle=45, tickangle=45, gridcolor="rgba(100,116,139,.25)",
                                   linecolor="rgba(0,0,0,0)", tickfont=dict(size=11, color=DIM)),
                   angularaxis=dict(rotation=90, direction="clockwise", tickvals=list(CENTER.values()), ticktext=[f"<b>{k}</b>" for k in CENTER],
                                    gridcolor="rgba(100,116,139,.15)", linecolor="rgba(100,116,139,.35)", tickfont=dict(size=14, color=INK))),
        updatemenus=[dict(type="buttons", x=0, y=1.13, xanchor="left", bgcolor="white", bordercolor="#C7C9F7", font=dict(color="#4338CA", size=13), showactive=False,
                          buttons=[dict(label="▶  Replay all calls", method="animate",
                                        args=[None, dict(frame=dict(duration=130, redraw=True), transition=dict(duration=0), fromcurrent=False, mode="immediate")])])])
    return fig


def effort_chart(late: pd.DataFrame, urgent: int, spent: float, fixed: int) -> go.Figure:
    """Breaches left after saving x minutes in total, for the two strategies."""
    n = len(late)
    left = [n - i for i in range(n + 1)]
    everyone = [0, *(late["excess"] * urgent)]
    end = everyone[-1] * 1.05
    fig = go.Figure()
    fig.add_scatter(x=[*everyone, end], y=[*left, 0], mode="lines", line=dict(shape="hv", color="#94A3B8", width=2.5), name="Speed up every urgent call")
    fig.add_scatter(x=[0, *late["total"], end], y=[*left, 0], mode="lines", line=dict(shape="hv", color=PLAN, width=3.5), name="Fix only the late calls")
    fig.add_scatter(x=[spent], y=[n - fixed], mode="markers", name="Your plan",
                    marker=dict(size=13, color="white", line=dict(width=3, color=INK)))
    fig.update_layout(height=320, margin=dict(l=46, r=8, t=78, b=50), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=FONT,
                      legend=dict(orientation="v", y=1.04, yanchor="bottom", x=0, font=dict(size=12)), hoverlabel=TIP)
    fig.update_xaxes(title="Total minutes saved", gridcolor="rgba(0,0,0,0)", zeroline=False)
    fig.update_yaxes(title="Breaches left", gridcolor="rgba(100,116,139,.2)", zeroline=False, rangemode="tozero", tickformat="d", nticks=6)
    return fig


def show(df: pd.DataFrame, policy_limit: int):
    with st.container(key="mission"):
        top, board = st.empty(), st.empty()  # filled after the sliders are read
        left_col, right_col = st.columns([3, 2], gap="large")
        with right_col:
            st.html('<div class="mc-h">What is the least we must fix?</div><div class="mc-s">Change the numbers. The radar and the board follow.</div>')
            # +/- inputs, not sliders: in a right-to-left browser Streamlit draws the slider handle on the wrong side
            one, two = st.columns(2)
            limit = one.number_input("Response limit (min)", 10, 30, policy_limit, key="mc_limit", help=f"The policy says {policy_limit} minutes.")
            late = late_calls(df, limit)
            need = float(late["total"].iloc[-1]) if len(late) else 0.0
            count = two.number_input("Late calls we fix", 0, len(late), 0, key=f"mc_fix_{limit}", disabled=late.empty,
                                     help="Closest to the limit first. A call counts as fixed when it reaches the limit.")
        fixed, left = late.iloc[:count], late.iloc[count:]
        spent = float(fixed["excess"].sum())
        urgent = int((df["priority"] <= 2).sum())

        ready = [d for d in CENTER if not (left["district"] == d).any()]
        title = "All districts are GO" if len(ready) == 4 else f"{4 - len(ready)} of 4 districts are NO-GO"
        text = (f"{len(late)} of {urgent} urgent calls took longer than {limit} minutes." if len(late) else f"No urgent call is over {limit} minutes.")
        if len(fixed):
            text += f" The plan saves {spent:.1f} minutes and leaves {len(left)}."
        top.html(f'{CSS}<div class="mc-top"><div><div class="mc-kicker">MISSION CONTROL</div><h2>{title}</h2></div>'
                 f'<p>{text} All {len(df)} calls are included here, whatever the sidebar filters say.</p></div>')
        tiles = ""
        for d in CENTER:
            n = int((left["district"] == d).sum())
            tiles += f'<div class="{"no" if n else "go"}"><small>{d}</small><b>{"✘ NO-GO" if n else "✔ GO"}</b><small>{n} {"breach" if n == 1 else "breaches"}</small></div>'
        board.html(f'<div class="mc-board"><div class="mc-poll">{tiles}</div></div>')

        with left_col:
            st.html('<div class="mc-h">Response radar</div><div class="mc-s">Direction is the district. Distance from the center is the response time.</div>')
            st.plotly_chart(radar(df, left, fixed, limit), width="stretch", theme=None, key="mc_radar", config={"displayModeBar": False})
        with right_col:
            if len(late):
                everyone = float(late["excess"].max()) * urgent
                st.html(f'<div class="mc-duel"><div class="win"><small>Fix only the late calls</small><b>{need:.1f} min</b><small>{len(late)} calls, zero breaches</small></div>'
                        f'<div><small>Speed up every urgent call</small><b>{everyone:.1f} min</b><small>{urgent} calls, {late["excess"].max():.1f} min each</small></div></div>')
                st.plotly_chart(effort_chart(late, urgent, spent, len(fixed)), width="stretch", theme=None, key="mc_effort", config={"displayModeBar": False})
                st.html(f'<div class="mc-s"><b style="color:#4338CA">{everyone / need:.0f} times less work</b> for the same result. This is arithmetic on the table: '
                        'it assumes a late call can be brought down to the limit, and it does not say how.</div>')
            else:
                st.html('<div class="mc-s">Nothing to fix at this limit.</div>')
