"""
====================================================
CPIS — Cricket Performance Intelligence System
Home Dashboard Version 2
====================================================
Run:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

# Ensure project root is on the Python path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

# ── Data Layer ─────────────────────────────────────────────
from utils.data_loader import load_data
from utils.metrics import dashboard_metrics, league_records, league_statistics

# ── Visualization Layer ────────────────────────────────────
from src.visualizations.theme import (
    inject_css,
    PRIMARY,
    SECONDARY,
    ACCENT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
    BORDER,
    CARD,
)
from src.visualizations.cards import metric_card, insight_card, hero_banner, nav_card
from src.visualizations.charts import (
    runs_trend_area_chart,
    matches_per_season_chart,
    team_wins_chart,
    toss_decision_chart,
    toss_win_correlation_chart,
)
from src.visualizations.tables import format_number

# ──────────────────────────────────────────────────────────────
# Page Configuration
# ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="CPIS | Cricket Performance Intelligence System",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Inject global CSS ──────────────────────────────────────
st.markdown(inject_css(), unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Data Loading
# ──────────────────────────────────────────────────────────────

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

# ──────────────────────────────────────────────────────────────
# Sidebar — Navigation & Filters
# ──────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        textwrap.dedent(
            f"""
            <div style="text-align:center; padding: 12px 0 24px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 20px;">
                <p style="
                    font-size: 22px;
                    font-weight: 800;
                    color: #FFFFFF;
                    margin: 0;
                    letter-spacing: -0.01em;
                    background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                ">🏏 CPIS</p>
                <p style="
                    font-size: 10px;
                    color: {TEXT_MUTED};
                    margin: 4px 0 0 0;
                    letter-spacing: 0.12em;
                    text-transform: uppercase;
                    font-weight: 600;
                ">Cricket Intelligence Platform</p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; "
        f"text-transform:uppercase; letter-spacing:0.1em; font-weight:700; "
        f"margin:0 0 10px 0;'>Dashboard Filters</p>",
        unsafe_allow_html=True,
    )

    raw_seasons = matches_raw["season"].dropna().unique()
    season_list = sorted([int(s) for s in raw_seasons])
    season_range_label = (
        f"{season_list[0]} – {season_list[-1]}" if season_list else "N/A"
    )
    selected_season = st.selectbox(
        "Season",
        ["All"] + season_list,
        key="home_season",
    )

    team_list = sorted(
        set(matches_raw["team1"].dropna()).union(matches_raw["team2"].dropna())
    )
    selected_team = st.selectbox(
        "Team",
        ["All Teams"] + team_list,
        key="home_team",
    )

    st.divider()

    # Sidebar summary metrics (raw counts, unfiltered)
    raw_metrics = dashboard_metrics(matches_raw, deliveries_raw)
    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; "
        f"text-transform:uppercase; letter-spacing:0.1em; font-weight:700; "
        f"margin:0 0 12px 0;'>Dataset Metrics</p>",
        unsafe_allow_html=True,
    )
    st.metric("Seasons", season_range_label)
    st.metric("Matches", format_number(raw_metrics['matches']))
    st.metric("Players", format_number(raw_metrics['players']))

# ──────────────────────────────────────────────────────────────
# Apply Filters
# ──────────────────────────────────────────────────────────────

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()

if selected_season != "All":
    target_season = int(selected_season)
    matches = matches[matches["season"] == target_season]
    season_ids = matches["match_id"]
    deliveries = deliveries[deliveries["match_id"].isin(season_ids)]

if selected_team != "All Teams":
    matches = matches[
        (matches["team1"] == selected_team)
        | (matches["team2"] == selected_team)
    ]
    deliveries = deliveries[deliveries["batting_team"] == selected_team]

# ──────────────────────────────────────────────────────────────
# Compute Metrics
# ──────────────────────────────────────────────────────────────

metrics = dashboard_metrics(matches, deliveries)
records = league_records(matches, deliveries)
statistics = league_statistics(matches, deliveries)

# ──────────────────────────────────────────────────────────────
# Flagship Hero Header
# ──────────────────────────────────────────────────────────────

filter_label = (
    str(selected_season)
    if selected_season != "All"
    else season_range_label
)

hero_banner(
    title="Cricket Performance Intelligence System",
    subtitle="IPL Commercial Analytics Platform · Ball-by-Ball Intelligence",
    tag=filter_label,
)

# ──────────────────────────────────────────────────────────────
# Primary KPI Strip
# ──────────────────────────────────────────────────────────────

c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    metric_card(
        "Matches",
        f"{metrics['matches']:,}",
        icon="🏏",
        subtitle="IPL Matches Played",
    )
with c2:
    metric_card(
        "Deliveries",
        f"{metrics['deliveries']:,}",
        icon="🎯",
        subtitle="Balls Bowled",
    )
with c3:
    metric_card(
        "Players",
        f"{metrics['players']:,}",
        icon="👤",
        subtitle="Unique Batters",
    )
with c4:
    metric_card(
        "Teams",
        f"{metrics['teams']:,}",
        icon="🏆",
        subtitle="Franchises",
    )
with c5:
    metric_card(
        "Venues",
        f"{metrics['venues']:,}",
        icon="🏟️",
        subtitle="Stadiums",
    )

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Hero Visualization — Runs Per Season Area Chart
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📈 League Run Trend</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Aggregated Scoring Volume</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

st.plotly_chart(
    runs_trend_area_chart(matches, deliveries),
    use_container_width=True,
)

# ──────────────────────────────────────────────────────────────
# Insight Callout Card
# ──────────────────────────────────────────────────────────────

_season_text = (
    f"The highest scoring season in this view was <b>{records['highest_scoring_season']}</b>. "
    if records["highest_scoring_season"] is not None
    else ""
)
_team_text = (
    f"<b>{records['best_team']}</b> leads the win leaderboard in this view. "
    if records["best_team"] is not None
    else ""
)
_venue_text = (
    f"<b>{records['most_used_venue']}</b> is the most frequently used venue in this view."
    if records["most_used_venue"] is not None
    else ""
)
_insight_body = (_season_text + _team_text + _venue_text) or (
    "Not enough data under the current filters to generate insights."
)

insight_card(
    title="League Intelligence Insights",
    body=_insight_body,
    icon="💡",
    variant="info",
)

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Secondary Charts — Team Wins & Toss Decision
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🏆 Team & Match Intelligence</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Win Distribution & Toss Tactics</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

col_left, col_right = st.columns([3, 2])

with col_left:
    st.plotly_chart(
        team_wins_chart(matches),
        use_container_width=True,
    )

with col_right:
    st.plotly_chart(
        toss_decision_chart(matches),
        use_container_width=True,
    )

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Toss → Win Correlation
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🎲 Toss Impact Analysis</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Conversion Rate (% Toss Winners winning Match)</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

st.plotly_chart(
    toss_win_correlation_chart(matches),
    use_container_width=True,
)

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# League Statistics Strip
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📊 Scoring Benchmarks</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Innings & Match Summaries</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

s1, s2, s3, s4, s5 = st.columns(5)

with s1:
    metric_card(
        "1st Innings Avg",
        format_number(statistics["first_innings_avg"], 2),
        icon="🏏",
        subtitle="Average Team Score",
    )
with s2:
    metric_card(
        "2nd Innings Avg",
        format_number(statistics["second_innings_avg"], 2),
        icon="🎯",
        subtitle="Average Chase Score",
    )
with s3:
    metric_card(
        "Runs / Match",
        format_number(statistics["average_runs_per_match"], 2),
        icon="🔥",
        subtitle="Combined Avg",
    )
with s4:
    metric_card(
        "Wickets / Match",
        format_number(statistics["average_wickets_per_match"], 2),
        icon="🎳",
        subtitle="Avg Wickets Fallen",
    )
with s5:
    metric_card(
        "Run Rate",
        format_number(statistics["average_run_rate"], 2),
        icon="⚡",
        subtitle="League Avg Run Rate",
    )

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Matches Per Season Chart
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">📅 Season Distribution</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Total Matches Played Per Edition</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

st.plotly_chart(
    matches_per_season_chart(matches),
    use_container_width=True,
)

st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────
# Navigation Grid — Quick Access Modules
# ──────────────────────────────────────────────────────────────

st.markdown(
    textwrap.dedent(
        """
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px;">
            <h3 style="margin: 0; font-size: 18px; font-weight: 700; color: #FFFFFF;">🔍 Platform Analytics Modules</h3>
            <span style="font-size: 12px; color: #64748B; font-weight: 500;">Direct Module Navigation</span>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

_nav_items = [
    ("👤", "Player Analytics", "In-depth player profiles, career stats & match logs"),
    ("🏏", "Batting Analytics", "Strike rates, boundary %, phase breakdown"),
    ("🎯", "Bowling Analytics", "Economy, dot ball %, wicket-taking patterns"),
    ("🏆", "Team Analytics", "Win rates, toss impact, head-to-head"),
    ("🏟️", "Venue Analytics", "Par scores, pitch behaviour, scoring patterns"),
    ("📅", "Match Analytics", "Ball-by-ball worm, Manhattan, scorecards"),
    ("⚖️", "Comparison", "Head-to-head player & team comparisons"),
    ("🤖", "AI Insights", "Automated scouting reports & recommendations"),
]

cols = st.columns(4)
for idx, (icon, title, desc) in enumerate(_nav_items):
    with cols[idx % 4]:
        nav_card(icon, title, desc)

# ──────────────────────────────────────────────────────────────
# Footer
# ──────────────────────────────────────────────────────────────

st.markdown(
    f"<div style='height:1px; background:{BORDER}; margin: 32px 0 20px 0;'></div>",
    unsafe_allow_html=True,
)

st.markdown(
    textwrap.dedent(
        f"""
        <p style="
            text-align: center;
            font-size: 12px;
            color: {TEXT_MUTED};
            letter-spacing: 0.04em;
            font-weight: 500;
        ">
            CPIS &nbsp;·&nbsp; Cricket Performance Intelligence System &nbsp;·&nbsp;
            IPL 2008 – 2026 &nbsp;·&nbsp; Powered by Cricsheet Engine
        </p>
        """
    ),
    unsafe_allow_html=True,
)


