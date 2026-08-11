"""
====================================================
CPIS — Venue Analytics
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/venue_analytics.py and src/analytics/player_analytics.py
(see TASK.md: "Business logic must never be inside Streamlit pages.").
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import load_data
from src.analytics import venue_analytics as va
from src.analytics import player_analytics as pa
from src.visualizations.theme import (
    inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT, TEXT_MUTED,
    BORDER, PALETTE,
)
from src.visualizations.cards import hero_banner, metric_card, insight_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent, render_table

st.set_page_config(page_title="CPIS | Venue Analytics", page_icon="🏟️",
                    layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty:
    st.error("Venue data is unavailable. Check that the processed datasets exist.")
    st.stop()

with st.sidebar:
    st.markdown(
        f"""
        <div style="text-align:center; padding: 10px 0 20px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 18px;">
            <p style="font-size:20px; font-weight:800; color:#FFFFFF; margin:0;
            background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
            🏟️ Venue Analytics</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            Venue Intelligence Suite</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    venue_list = sorted(matches_raw["venue"].dropna().unique())
    selected_venue = st.selectbox("Select Venue", venue_list, key="venue_select")

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Select Season", season_list, key="venue_season")

matches = matches_raw[matches_raw["venue"] == selected_venue].copy()
if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]

deliveries = deliveries_raw[deliveries_raw["match_id"].isin(matches["match_id"])].copy()

summary = va.venue_summary(matches, deliveries)

hero_banner(selected_venue, "Venue Intelligence · Pitch Analytics", "Venue Profile")

if summary["matches_played"] == 0:
    st.warning(f"No matches found at **{selected_venue}** under the current filters.")
    st.stop()

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Matches Played", format_number(summary["matches_played"]), icon="🏟️")
with k2:
    metric_card("Avg Score", format_number(summary["average_score"], 1), icon="📈")
with k3:
    metric_card("Highest Score", format_number(summary["highest_score"]), icon="🔥")
with k4:
    metric_card("Lowest Score", format_number(summary["lowest_score"]), icon="📉")
with k5:
    metric_card("Dot Ball %", format_percent(summary["dot_ball_pct"]), icon="🎯")
with k6:
    metric_card("Boundary %", format_percent(summary["boundary_pct"]), icon="⚔️")

spacer()

# ──────────────────────────────────────────────────────────────
# Bat First vs Chase
# ──────────────────────────────────────────────────────────────

section_header("Bat First vs Chase Analysis", "Toss Decision Outcomes", "🎲")
total_decided = summary["bat_first_wins"] + summary["chase_wins"]
col1, col2, col3 = st.columns([1, 1, 2])
with col1:
    metric_card("Batting First Wins", format_number(summary["bat_first_wins"]), icon="🏏",
                subtitle=f"{format_percent(summary['bat_first_win_pct'])} Win Rate")
with col2:
    metric_card("Chasing Wins", format_number(summary["chase_wins"]), icon="🏃",
                subtitle=f"{format_percent(summary['chase_win_pct'])} Win Rate")
with col3:
    if total_decided == 0:
        empty_state("Not enough decided-match data for a win split.")
    else:
        fig = go.Figure(data=[go.Pie(
            labels=["Batting First", "Chasing"],
            values=[summary["bat_first_wins"], summary["chase_wins"]],
            hole=0.6, marker_colors=[PRIMARY, ACCENT], textinfo="label+percent",
        )])
        fig.update_layout(margin=dict(t=20, b=20, l=20, r=20), showlegend=False, height=220)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Scoring Profile
# ──────────────────────────────────────────────────────────────

section_header("Scoring Profile", "Innings-Total Distribution", "📊")
col1, col2 = st.columns(2)
with col1:
    if summary["average_score"] is None:
        insight_card("Average Score Context", "No scoring data available for this selection.", icon="📊")
    else:
        insight_card(
            "Average Score Context",
            f"The average innings score at <b>{selected_venue}</b> is "
            f"<b>{format_number(summary['average_score'], 1)}</b> runs.",
            icon="📊", variant="info",
        )
    innings_totals = va.venue_innings_totals(deliveries)
    if innings_totals.empty:
        empty_state("No innings-total data available.")
    else:
        fig = px.histogram(
            innings_totals, x="total_runs", nbins=15, title="Distribution of Innings Totals",
            color_discrete_sequence=[PRIMARY], labels={"total_runs": "Innings Total"},
        )
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

with col2:
    fours = int((deliveries["is_four"] == 1).sum()) if "is_four" in deliveries.columns else 0
    sixes = int((deliveries["is_six"] == 1).sum()) if "is_six" in deliveries.columns else 0
    if fours == 0 and sixes == 0:
        empty_state("Boundary data not available.")
    else:
        fig = go.Figure(data=[go.Pie(
            labels=["Fours", "Sixes"], values=[fours, sixes], hole=0.4,
            marker_colors=[ACCENT, SECONDARY], textinfo="label+percent",
        )])
        fig.update_layout(title="Boundary Distribution", margin=dict(t=40, b=20, l=20, r=20))
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Seasonal Distribution
# ──────────────────────────────────────────────────────────────

section_header("Seasonal Distribution", "Matches Played per Season", "📅")
season_dist = va.venue_season_distribution(matches)
if season_dist.empty:
    empty_state("No season data available.")
else:
    fig = px.bar(
        season_dist, x="season", y="matches", title="Matches Played per Season",
        color_discrete_sequence=[PRIMARY], labels={"season": "Season", "matches": "Matches"},
    )
    fig.update_layout(xaxis=dict(type="category"))
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Top Performers at Venue
# ──────────────────────────────────────────────────────────────

section_header("Top Performers at Venue", "Leading Run Scorers and Wicket Takers", "🌟")
col1, col2 = st.columns(2)
with col1:
    st.markdown("**Top Scorers**")
    top_batters = pa.batting_leaderboard(deliveries, min_balls=0).nlargest(10, "runs")
    if top_batters.empty:
        empty_state("No batter data available.")
    else:
        fig = px.bar(
            top_batters.sort_values("runs"), x="runs", y="player", orientation="h",
            color_discrete_sequence=[SECONDARY], labels={"player": "", "runs": "Runs"},
        )
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

with col2:
    st.markdown("**Top Wicket Takers**")
    top_bowlers = pa.bowling_leaderboard(deliveries, min_balls=0).nlargest(10, "wickets")
    if top_bowlers.empty:
        empty_state("No bowler data available.")
    else:
        fig = px.bar(
            top_bowlers.sort_values("wickets"), x="wickets", y="player", orientation="h",
            color_discrete_sequence=[ACCENT], labels={"player": "", "wickets": "Wickets"},
        )
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Economy by Phase
# ──────────────────────────────────────────────────────────────

section_header("Economy at Venue by Phase", "Run Rate Across Match Phases", "⚡")
phase_econ = va.venue_phase_economy(deliveries)
if phase_econ.empty:
    empty_state("Phase data not available.")
else:
    fig = px.bar(
        phase_econ, x="phase", y="economy", text=phase_econ["economy"].apply(lambda x: f"{x:.1f}" if x is not None else ""),
        color="phase", color_discrete_sequence=PALETTE, labels={"phase": "", "economy": "Economy"},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(showlegend=False)
    st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

spacer()

# ──────────────────────────────────────────────────────────────
# Match History
# ──────────────────────────────────────────────────────────────

section_header("Recent Match History", "Most Recent 20 Matches", "📋")
match_log = va.venue_match_log(matches, limit=20)
render_table(match_log, filename=f"{selected_venue.replace(' ', '_')}_match_log.csv", key="venue_log_download")

page_footer("CPIS &nbsp;·&nbsp; Venue Intelligence Suite &nbsp;·&nbsp; Powered by Cricsheet Engine")
