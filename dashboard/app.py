"""
====================================================
CPIS — Cricket Performance Intelligence System
Home
====================================================
Run:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from utils.data_loader import load_data
from utils.metrics import dashboard_metrics, league_records, league_statistics

from src.intelligence.insights import generate_league_insights

from src.visualizations.theme import inject_css, TEXT_MUTED, BORDER
from src.visualizations.cards import metric_card, insight_card, hero_banner, nav_card, stat_strip, badge
from src.visualizations.layouts import sidebar_masthead, section_header, page_footer, spacer
from src.visualizations.charts import (
    runs_trend_area_chart,
    matches_per_season_chart,
    team_wins_chart,
    toss_decision_chart,
    toss_win_correlation_chart,
)
from src.visualizations.tables import format_number

st.set_page_config(
    page_title="CPIS | Cricket Performance Intelligence System",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
    sidebar_masthead("Home")

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; "
        f"text-transform:uppercase; letter-spacing:0.1em; font-weight:700; "
        f"margin:0 0 10px 0;'>Scope</p>",
        unsafe_allow_html=True,
    )

    raw_seasons = matches_raw["season"].dropna().unique()
    season_list = sorted([int(s) for s in raw_seasons])
    season_range_label = f"{season_list[0]}–{season_list[-1]}" if season_list else "N/A"
    selected_season = st.selectbox("Season", ["All"] + season_list, key="home_season")

    team_list = sorted(set(matches_raw["team1"].dropna()).union(matches_raw["team2"].dropna()))
    selected_team = st.selectbox("Team", ["All Teams"] + team_list, key="home_team")

    st.divider()

    raw_metrics = dashboard_metrics(matches_raw, deliveries_raw)
    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; "
        f"text-transform:uppercase; letter-spacing:0.1em; font-weight:700; "
        f"margin:0 0 12px 0;'>Dataset</p>",
        unsafe_allow_html=True,
    )
    st.metric("Seasons", season_range_label)
    st.metric("Matches", format_number(raw_metrics["matches"]))
    st.metric("Players", format_number(raw_metrics["players"]))

# ──────────────────────────────────────────────────────────────
# Apply Filters
# ──────────────────────────────────────────────────────────────

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()

if selected_season != "All":
    target_season = int(selected_season)
    matches = matches[matches["season"] == target_season]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_team != "All Teams":
    matches = matches[(matches["team1"] == selected_team) | (matches["team2"] == selected_team)]
    deliveries = deliveries[deliveries["batting_team"] == selected_team]

metrics = dashboard_metrics(matches, deliveries)
records = league_records(matches, deliveries)
statistics = league_statistics(matches, deliveries)
league_insights = generate_league_insights(matches, deliveries)

filter_label = str(selected_season) if selected_season != "All" else season_range_label

# ──────────────────────────────────────────────────────────────
# Identity Hero — what CPIS is, not a KPI strip
# ──────────────────────────────────────────────────────────────

hero_banner(
    eyebrow="CPIS · Cricket Performance Intelligence System",
    title="Ball-by-ball intelligence for every player, team, and match in IPL history.",
    subtitle=(
        "Every delivery from Cricsheet, parsed, cleaned, and modeled into a queryable "
        "cricket intelligence layer — player profiles, phase-by-phase breakdowns, team "
        "strength, venue behaviour, and evaluated prediction models. Not a stats dump."
    ),
    tag=filter_label,
)

# ──────────────────────────────────────────────────────────────
# Live Data Readout — one instrument, not five cards
# ──────────────────────────────────────────────────────────────

stat_strip([
    {"label": "Matches", "value": f"{metrics['matches']:,}"},
    {"label": "Deliveries", "value": f"{metrics['deliveries']:,}"},
    {"label": "Players", "value": f"{metrics['players']:,}"},
    {"label": "Teams", "value": f"{metrics['teams']:,}"},
    {"label": "Venues", "value": f"{metrics['venues']:,}"},
    {"label": "Seasons", "value": season_range_label},
])

# ──────────────────────────────────────────────────────────────
# Intelligence Feed — real, data-derived statements (insights.py),
# plus a teaser for the model-generated layer (Intelligence page).
# ──────────────────────────────────────────────────────────────

section_header("Intelligence Feed", subtitle="Data-derived, not decorative", icon="◆")

_insight_icons = {
    "Highest Scoring Season": "🔥",
    "Highest Run-Rate Season": "⚡",
    "Best Bowling Season": "🎯",
    "Most Successful Team": "🏆",
    "Most Active Venue": "🏟️",
}

if league_insights:
    cols = st.columns(2)
    for idx, item in enumerate(league_insights):
        with cols[idx % 2]:
            insight_card(
                title=item["title"],
                body=item["statement"],
                icon=_insight_icons.get(item["title"], "◆"),
                variant="info",
            )
else:
    st.info("Not enough data under the current filters to generate insights.")

insight_card(
    title=f"{badge('Model-Generated', 'model')}&ensp;Predictions Available in the Intelligence Layer",
    body=(
        "Win-probability estimates and player form projections — trained on real match "
        "history, evaluated with honestly-reported accuracy metrics, never a guess dressed "
        "up as a fact. Open the Intelligence Layer module to explore rankings, predictions, "
        "and natural-language queries over this same dataset."
    ),
    icon="🤖",
    variant="success",
)

spacer(32)

# ──────────────────────────────────────────────────────────────
# League Trend
# ──────────────────────────────────────────────────────────────

section_header("League Run Trend", subtitle="Aggregated scoring volume by season", icon="📈")
st.plotly_chart(runs_trend_area_chart(matches, deliveries), use_container_width=True)

spacer(32)

# ──────────────────────────────────────────────────────────────
# Platform Modules — what's explorable, described by capability
# ──────────────────────────────────────────────────────────────

section_header("Explore the Platform", subtitle="Nine modules, one dataset", icon="🧭")

_nav_items = [
    ("👤", "Player Intelligence", "Career profile, phase splits, venue & opposition breakdown, percentile strengths/weaknesses"),
    ("🏏", "Batting Analytics", "Strike rate, boundary %, dot-ball control, phase-by-phase scoring intelligence"),
    ("🎯", "Bowling Analytics", "Economy, strike rate, phase heatmaps, wicket-taking patterns"),
    ("🏆", "Team Intelligence", "Batting/bowling strength profile, phase & chase performance, season trajectory"),
    ("🏟️", "Venue Analytics", "Par scores, pitch behaviour, phase economy by ground"),
    ("📅", "Match Explorer", "Scorecards, worm & Manhattan charts, partnerships, fall of wickets"),
    ("⚖️", "Comparison", "Visual head-to-head — player vs player, team vs team"),
    ("🤖", "Intelligence Layer", "Rankings, win-probability model, form projections, natural-language query"),
]

cols = st.columns(4)
for idx, (icon, title, desc) in enumerate(_nav_items):
    with cols[idx % 4]:
        nav_card(icon, title, desc)

spacer(32)

# ──────────────────────────────────────────────────────────────
# Team & Match Intelligence
# ──────────────────────────────────────────────────────────────

section_header("Team & Match Intelligence", subtitle="Win distribution & toss tactics", icon="🏆")

col_left, col_right = st.columns([3, 2])
with col_left:
    st.plotly_chart(team_wins_chart(matches), use_container_width=True)
with col_right:
    st.plotly_chart(toss_decision_chart(matches), use_container_width=True)

spacer(32)

section_header("Toss Impact", subtitle="Conversion rate — % of toss winners who won the match", icon="🎲")
st.plotly_chart(toss_win_correlation_chart(matches), use_container_width=True)

spacer(32)

# ──────────────────────────────────────────────────────────────
# Scoring Benchmarks
# ──────────────────────────────────────────────────────────────

section_header("Scoring Benchmarks", subtitle="Innings & match summaries", icon="📊")

s1, s2, s3, s4, s5 = st.columns(5)
with s1:
    metric_card("1st Innings Avg", format_number(statistics["first_innings_avg"], 2), icon="🏏", subtitle="Average team score")
with s2:
    metric_card("2nd Innings Avg", format_number(statistics["second_innings_avg"], 2), icon="🎯", subtitle="Average chase score")
with s3:
    metric_card("Runs / Match", format_number(statistics["average_runs_per_match"], 2), icon="🔥", subtitle="Combined average")
with s4:
    metric_card("Wickets / Match", format_number(statistics["average_wickets_per_match"], 2), icon="🎳", subtitle="Avg wickets fallen")
with s5:
    metric_card("Run Rate", format_number(statistics["average_run_rate"], 2), icon="⚡", subtitle="League avg run rate")

spacer(32)

section_header("Season Distribution", subtitle="Total matches played per edition", icon="📅")
st.plotly_chart(matches_per_season_chart(matches), use_container_width=True)

# ──────────────────────────────────────────────────────────────
# Footer
# ──────────────────────────────────────────────────────────────

page_footer("CPIS · Cricket Performance Intelligence System · IPL 2008–2026 · Powered by Cricsheet")
