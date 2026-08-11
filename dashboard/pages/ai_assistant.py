"""
====================================================
CPIS — AI Insights
====================================================
Deterministic, data-derived insights -- there is no language model
behind this page. Every number here is computed from the real dataset
via src/intelligence/{insights,rankings}.py, which are themselves thin
wrappers around src/analytics/*.py. The architecture is deliberately
seamed so a future RAG/LLM layer could consume the same structured
outputs (see those modules' docstrings) -- but until that layer exists,
this page must not claim to be AI-generated.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.data_loader import load_data
from src.intelligence import insights as ins
from src.intelligence import rankings as rk
from src.visualizations.theme import inject_css, apply_chart_theme, PRIMARY, TEXT_MUTED, BORDER
from src.visualizations.cards import hero_banner, metric_card, insight_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer
from src.visualizations.tables import format_number, format_percent

st.set_page_config(page_title="CPIS | AI Insights", page_icon="🤖",
                    layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Insights data is unavailable. Check that the processed datasets exist.")
    st.stop()

with st.sidebar:
    st.markdown(
        f"""
        <div style="text-align:center; padding: 10px 0 20px 0; border-bottom: 1px solid {BORDER}; margin-bottom: 18px;">
            <p style="font-size:20px; font-weight:800; color:#FFFFFF; margin:0;
            background: linear-gradient(90deg, #FFFFFF 0%, {PRIMARY} 100%);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
            🤖 AI Insights</p>
            <p style="font-size:10px; color:{TEXT_MUTED}; margin:4px 0 0 0;
            letter-spacing:0.1em; text-transform:uppercase; font-weight:600;">
            Data-Driven Intelligence</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    category = st.selectbox(
        "Insight Category",
        ["All Insights", "Batting Records", "Bowling Records", "Team Intelligence",
         "Venue Intelligence", "Season Analysis"],
        key="insights_category",
    )
    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Season Filter", season_list, key="insights_season")

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()
if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

hero_banner("Cricket Intelligence Insights", "Deterministic Analytics · Not an AI Model (Yet)", "AI Insights")

with st.expander("ℹ️ About this Insights Engine"):
    st.write(
        "Every statistic on this page is computed directly from ball-by-ball IPL data using "
        "rules-based aggregation (src/intelligence/insights.py and rankings.py) -- there is no "
        "language model generating these numbers. The architecture is structured so a future "
        "RAG/LLM layer could answer free-form natural-language questions using this same "
        "underlying analytics; until that layer is built, this page will not claim to be AI-generated."
    )

show_all = category == "All Insights"

# ──────────────────────────────────────────────────────────────
# League Records
# ──────────────────────────────────────────────────────────────

if show_all or category in ("Batting Records", "Bowling Records"):
    section_header("League Records", f"Season View: {selected_season}", "🏆")

    top_scorers = rk.top_run_scorers(deliveries, n=1)
    best_avgs = rk.best_batting_averages(deliveries, n=1)
    top_wkts = rk.top_wicket_takers(deliveries, n=1)
    best_econ = rk.best_bowling_economy(deliveries, n=1)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        if top_scorers:
            r = top_scorers[0]
            metric_card("Top Run Scorer", r["player"], "🏏", f"{format_number(r['runs'])} runs")
        else:
            metric_card("Top Run Scorer", "N/A", "🏏", "No qualifying data")
    with c2:
        if top_wkts:
            r = top_wkts[0]
            metric_card("Leading Wicket Taker", r["player"], "🎯", f"{format_number(r['wickets'])} wickets")
        else:
            metric_card("Leading Wicket Taker", "N/A", "🎯", "No qualifying data")
    with c3:
        if best_avgs:
            r = best_avgs[0]
            metric_card("Best Average (Min 200 balls)", r["player"], "📈", format_number(r["average"], 2))
        else:
            metric_card("Best Average (Min 200 balls)", "N/A", "📈", "No qualifying data")
    with c4:
        if best_econ:
            r = best_econ[0]
            metric_card("Best Economy (Min 20 overs)", r["player"], "📉", format_number(r["economy"], 2))
        else:
            metric_card("Best Economy (Min 20 overs)", "N/A", "📉", "No qualifying data")

    spacer()
    top_sr = rk.best_strike_rates(deliveries, n=1)
    c1, c2 = st.columns(2)
    with c1:
        if top_sr:
            r = top_sr[0]
            metric_card("Best Strike Rate (Min 200 balls)", r["player"], "⚡", format_number(r["strike_rate"], 2))
        else:
            metric_card("Best Strike Rate (Min 200 balls)", "N/A", "⚡", "No qualifying data")
    with c2:
        top_scorer_list = rk.top_run_scorers(deliveries, n=1, min_balls=0)
        if top_scorer_list:
            r = top_scorer_list[0]
            metric_card("Most Runs (Unqualified)", r["player"], "🔥", f"{format_number(r['runs'])} runs")
        else:
            metric_card("Most Runs (Unqualified)", "N/A", "🔥", "No data")

    spacer()

# ──────────────────────────────────────────────────────────────
# Team Intelligence
# ──────────────────────────────────────────────────────────────

if show_all or category == "Team Intelligence":
    section_header("Team Intelligence", f"Season View: {selected_season}", "🏢")
    team_ranks = rk.team_win_rankings(matches, min_matches=1)
    if not team_ranks:
        empty_state("No team data available.")
    else:
        most_wins = max(team_ranks, key=lambda r: r["wins"])
        qualified = [r for r in team_ranks if r["matches"] >= 20] or team_ranks
        best_pct = max((r for r in qualified if r["win_pct"] is not None), key=lambda r: r["win_pct"], default=None)
        most_nr = max(team_ranks, key=lambda r: r["no_results"])

        c1, c2, c3 = st.columns(3)
        with c1:
            insight_card("Most Successful Team",
                         f"{most_wins['team']} leads with {most_wins['wins']} victories "
                         f"in {most_wins['matches']} matches.", icon="🏆", variant="success")
        with c2:
            if best_pct:
                insight_card("Highest Win Rate (Min 20)",
                             f"{best_pct['team']} has a win percentage of {format_percent(best_pct['win_pct'])}.",
                             icon="📈", variant="info")
            else:
                insight_card("Highest Win Rate (Min 20)", "No qualifying team under this filter.", icon="📈")
        with c3:
            insight_card("Most No Results",
                         f"{most_nr['team']} has experienced {most_nr['no_results']} matches without a result.",
                         icon="🌧️", variant="warning")

        rank_df = pd.DataFrame(team_ranks)
        fig = px.bar(
            rank_df.dropna(subset=["win_pct"]).sort_values("win_pct"),
            x="win_pct", y="team", orientation="h", title="Team Win Percentages",
            labels={"win_pct": "Win Percentage (%)", "team": "Team"}, color_discrete_sequence=[PRIMARY],
        )
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()

# ──────────────────────────────────────────────────────────────
# Season Analysis
# ──────────────────────────────────────────────────────────────

if show_all or category == "Season Analysis":
    section_header("Season Analysis", "League-wide Trends", "📈")
    generated = ins.generate_league_insights(matches, deliveries)
    if not generated:
        empty_state("Not enough data under the current filters to generate season insights.")
    else:
        cols = st.columns(len(generated))
        for col, item in zip(cols, generated):
            with col:
                insight_card(item["title"], item["statement"], icon="💡", variant="info")

    spacer()

# ──────────────────────────────────────────────────────────────
# Venue Intelligence
# ──────────────────────────────────────────────────────────────

if show_all or category == "Venue Intelligence":
    section_header("Venue Intelligence", f"Season View: {selected_season}", "🏟️")
    venue_ranks = rk.venue_rankings(matches, deliveries, min_matches=1)
    if not venue_ranks:
        empty_state("No venue data available.")
    else:
        qualified = [v for v in venue_ranks if v["average_score"] is not None]
        c1, c2, c3 = st.columns(3)
        with c1:
            if qualified:
                best = max(qualified, key=lambda v: v["average_score"])
                metric_card("Best Batting Venue", best["venue"], "🏏", f"{format_number(best['average_score'], 1)} avg")
            else:
                metric_card("Best Batting Venue", "N/A", "🏏", "No data")
        with c2:
            if qualified:
                lowest = min(qualified, key=lambda v: v["average_score"])
                metric_card("Best Bowling Venue", lowest["venue"], "🎯", f"{format_number(lowest['average_score'], 1)} avg")
            else:
                metric_card("Best Bowling Venue", "N/A", "🎯", "No data")
        with c3:
            most_hosted = max(venue_ranks, key=lambda v: v["matches_played"])
            metric_card("Most Matches Hosted", most_hosted["venue"], "🏟️", f"{most_hosted['matches_played']} matches")

        venue_df = pd.DataFrame(venue_ranks).dropna(subset=["average_score"]).sort_values("average_score", ascending=False).head(20)
        if not venue_df.empty:
            fig = px.bar(
                venue_df, x="venue", y="average_score", title="Top 20 Venues by Average Score",
                labels={"venue": "Venue", "average_score": "Avg Score"}, color_discrete_sequence=[PRIMARY],
            )
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()

# ──────────────────────────────────────────────────────────────
# Player Spotlights
# ──────────────────────────────────────────────────────────────

if show_all:
    section_header("Player Spotlights", "Top 5 Performers Under Current Filters", "🌟")
    t1, t2 = st.tabs(["Top Batters", "Top Bowlers"])

    with t1:
        top5_bat = rk.top_run_scorers(deliveries, n=5, min_balls=0)
        if not top5_bat:
            empty_state("No batting data available.")
        else:
            cols = st.columns(len(top5_bat))
            for col, r in zip(cols, top5_bat):
                with col:
                    insight_card(
                        r["player"],
                        f"Runs: {format_number(r['runs'])}<br>Avg: {format_number(r['average'], 2)}<br>"
                        f"SR: {format_number(r['strike_rate'], 1)}",
                        icon="🏏", variant="info",
                    )

    with t2:
        top5_bowl = rk.top_wicket_takers(deliveries, n=5, min_balls=0)
        if not top5_bowl:
            empty_state("No bowling data available.")
        else:
            cols = st.columns(len(top5_bowl))
            for col, r in zip(cols, top5_bowl):
                with col:
                    insight_card(
                        r["player"],
                        f"Wkts: {format_number(r['wickets'])}<br>Econ: {format_number(r['economy'], 2)}<br>"
                        f"Avg: {format_number(r['bowling_average'], 2)}",
                        icon="🎯", variant="info",
                    )

spacer()
insight_card(
    "Data Source",
    f"This system is built on IPL ball-by-ball data from Cricsheet, covering "
    f"{format_number(matches['season'].nunique())} seasons, {format_number(len(matches))} matches, and "
    f"{format_number(len(deliveries))} deliveries in the current view.",
    icon="📊", variant="info",
)

page_footer("CPIS &nbsp;·&nbsp; AI Insights &nbsp;·&nbsp; Deterministic Analytics Engine")
