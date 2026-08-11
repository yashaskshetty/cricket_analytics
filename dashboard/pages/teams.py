"""
====================================================
CPIS — Team Analytics
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/team_analytics.py (see TASK.md: "Business logic must
never be inside Streamlit pages.").
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from utils.data_loader import load_data
from src.analytics import team_analytics as ta
from src.visualizations.theme import (
    inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT, SUCCESS,
    WARNING, TEXT_MUTED, TEXT_SECONDARY, BORDER,
)
from src.visualizations.cards import hero_banner, metric_card, insight_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer, sidebar_masthead
from src.visualizations.tables import format_number, format_percent, render_table

st.set_page_config(page_title="CPIS | Team Analytics", page_icon="🏆",
                    layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty:
    st.error("Team data is unavailable. Check that the processed datasets exist.")
    st.stop()

with st.sidebar:
    sidebar_masthead("Team Intelligence")

    teams_list = sorted(set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna()))
    selected_team = st.selectbox("Select Team", teams_list, key="team_select")

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Select Season", season_list, key="team_season")

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()
if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

record = ta.team_record(matches, selected_team)

hero_banner(
    eyebrow="Team Intelligence Profile",
    title=selected_team,
    subtitle="Win/loss record, strength profile, and season-by-season trajectory.",
    tag="Team Profile",
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Matches Played", format_number(record["matches"]), icon="🏏")
with k2:
    metric_card("Wins", format_number(record["wins"]), icon="🏆")
with k3:
    metric_card("Losses", format_number(record["losses"]), icon="📉")
with k4:
    metric_card("Win %", format_percent(record["win_pct"]), icon="⚡")
with k5:
    metric_card("No Results", format_number(record["no_results"]), icon="➖")
with k6:
    metric_card("Seasons Played", format_number(record["seasons_played"]), icon="📅")

spacer()

if record["matches"] == 0:
    st.warning(f"No matches found for **{selected_team}** under the current filters.")
    st.stop()

# ──────────────────────────────────────────────────────────────
# Strength Profile — radar, not another bar chart
# ──────────────────────────────────────────────────────────────

section_header("Strength Profile", "Percentile rank vs. every other qualified team in this view", "🧭")
strength = ta.team_strength_profile(deliveries, matches, selected_team)
if strength is None:
    empty_state("Not enough matches for this team (or its peers) in the current view to build a strength profile.")
else:
    axes = list(ta.STRENGTH_AXES)
    values = [strength[axis] if strength[axis] is not None else 0 for axis in axes]
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values + [values[0]], theta=list(axes) + [axes[0]],
        fill="toself", fillcolor="rgba(227, 166, 47, 0.18)",
        line=dict(color=PRIMARY, width=2), marker=dict(size=5, color=PRIMARY),
        name=selected_team,
    ))
    fig.update_layout(
        height=460,
        polar=dict(radialaxis=dict(range=[0, 100], showticklabels=True, ticksuffix="th")),
        showlegend=False,
    )
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
    st.caption(
        f"Each axis is a percentile rank against the {strength['qualified_teams']} teams meeting the "
        f"minimum-matches threshold in this view — 50th is average, 90th+ is elite. Chase/Defend reflect "
        f"win rate when batting second/first (derived from toss outcome, not a fabricated score)."
    )

spacer()

# ──────────────────────────────────────────────────────────────
# Season Performance
# ──────────────────────────────────────────────────────────────

section_header("Season Performance", "Wins and Win % per Season", "📅")
season_record = ta.team_season_record(matches, selected_team)
if season_record.empty:
    empty_state("No season-by-season data available.")
else:
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(
            season_record, x="season", y="wins", title="Wins Per Season",
            color="wins", color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
            labels={"season": "Season", "wins": "Wins"},
        )
        fig.update_layout(xaxis=dict(type="category"), coloraxis_showscale=False)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)
    with col2:
        fig = px.line(
            season_record.dropna(subset=["win_pct"]), x="season", y="win_pct", markers=True,
            title="Win % Trend by Season", labels={"season": "Season", "win_pct": "Win %"},
        )
        fig.update_traces(line_color=PRIMARY)
        fig.update_layout(xaxis=dict(type="category"))
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Toss Impact
# ──────────────────────────────────────────────────────────────

section_header("Toss Impact", "Match Outcomes When Winning vs Losing the Toss", "🎲")
toss = ta.team_toss_impact(matches, selected_team)
if toss["toss_won_matches"] + toss["toss_lost_matches"] == 0:
    empty_state("No toss data available.")
else:
    toss_df = pd.DataFrame({
        "Scenario": ["Won Toss", "Lost Toss"],
        "Total Matches": [toss["toss_won_matches"], toss["toss_lost_matches"]],
        "Wins": [toss["toss_won_wins"], toss["toss_lost_wins"]],
    })
    fig = go.Figure(data=[
        go.Bar(name="Total Matches", x=toss_df["Scenario"], y=toss_df["Total Matches"], marker_color=TEXT_MUTED),
        go.Bar(name="Wins", x=toss_df["Scenario"], y=toss_df["Wins"], marker_color=SUCCESS),
    ])
    fig.update_layout(barmode="group", height=380)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Head-to-Head
# ──────────────────────────────────────────────────────────────

section_header("Head-to-Head Record", "Performance Against Every Opponent", "⚔️")
h2h = ta.head_to_head(matches, selected_team)
if h2h.empty:
    empty_state("No head-to-head data available.")
else:
    col1, col2 = st.columns([1, 1])
    with col1:
        display = h2h.rename(columns={
            "opponent": "Opponent", "matches": "Matches", "wins": "Wins",
            "losses": "Losses", "win_pct": "Win %",
        })
        st.dataframe(display[["Opponent", "Matches", "Wins", "Losses", "Win %"]],
                     use_container_width=True, hide_index=True)
    with col2:
        fig = px.bar(
            h2h.dropna(subset=["win_pct"]), y="opponent", x="win_pct", orientation="h",
            color="win_pct", color_continuous_scale=[[0, SECONDARY], [0.5, PRIMARY], [1, ACCENT]],
            labels={"opponent": "", "win_pct": "Win %"},
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Batting / Bowling by Season
# ──────────────────────────────────────────────────────────────

section_header("Batting Performance by Season", "Runs and Strike Rate", "🏏")
bat_season = ta.team_batting_by_season(deliveries, matches, selected_team)
if bat_season.empty:
    empty_state("No batting data available.")
else:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=bat_season["season"], y=bat_season["runs"], name="Total Runs", marker_color=PRIMARY), secondary_y=False)
    fig.add_trace(go.Scatter(x=bat_season["season"], y=bat_season["strike_rate"], name="Strike Rate",
                              mode="lines+markers", line=dict(color=ACCENT)), secondary_y=True)
    fig.update_layout(yaxis_title="Total Runs", yaxis2_title="Strike Rate", xaxis=dict(type="category"))
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

section_header("Bowling Performance by Season", "Wickets and Economy", "🎳")
bowl_season = ta.team_bowling_by_season(deliveries, matches, selected_team)
if bowl_season.empty:
    empty_state("No bowling data available.")
else:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=bowl_season["season"], y=bowl_season["wickets"], name="Wickets", marker_color=SECONDARY), secondary_y=False)
    fig.add_trace(go.Scatter(x=bowl_season["season"], y=bowl_season["economy"], name="Economy",
                              mode="lines+markers", line=dict(color=WARNING)), secondary_y=True)
    fig.update_layout(yaxis_title="Wickets", yaxis2_title="Economy", xaxis=dict(type="category"))
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Match Log
# ──────────────────────────────────────────────────────────────

section_header("Recent Match Log", "Most Recent 20 Matches", "📋")
match_log = ta.team_match_log(matches, selected_team, limit=20)
render_table(match_log, filename=f"{selected_team.replace(' ', '_')}_match_log.csv", key="team_log_download")

spacer()
insight_card(
    "Team Assessment",
    f"<b>{selected_team}</b> has an overall win rate of <b>{format_percent(record['win_pct'])}</b> "
    "in the selected timeframe. Review the head-to-head and seasonal trends above to derive "
    "actionable team strategies.",
    icon="💡", variant="info",
)

page_footer("CPIS &nbsp;·&nbsp; Team Intelligence Suite &nbsp;·&nbsp; Powered by Cricsheet Engine")
