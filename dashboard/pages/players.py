"""
====================================================
CPIS — Player Intelligence
====================================================
Presentation only: every statistic on this page is computed by
src/analytics/player_analytics.py or src/intelligence/prediction.py.
This file owns layout and filtering, not cricket math.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import plotly.express as px
import streamlit as st

from utils.data_loader import load_data
from src.analytics import player_analytics as pa
from src.intelligence import prediction as pred
from src.visualizations.theme import (
    inject_css,
    apply_chart_theme,
    PRIMARY,
    SECONDARY,
    ACCENT,
    TEXT_MUTED,
    TEXT_SECONDARY,
    SURFACE,
    PALETTE,
)
from src.visualizations.cards import metric_card, hero_banner, badge, percentile_bar, sparkline_svg, insight_card
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer, sidebar_masthead
from src.visualizations.tables import format_number, format_percent, render_table

st.set_page_config(
    page_title="CPIS | Player Intelligence",
    page_icon="👤",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Player data is unavailable. Check that the processed datasets exist.")
    st.stop()


@st.cache_data(ttl="1h", show_spinner=False)
def _cached_form_evaluation(_matches, _deliveries):
    return pred.evaluate_form_projection(_deliveries, _matches)


# ──────────────────────────────────────────────────────────────
# Sidebar Filters
# ──────────────────────────────────────────────────────────────

with st.sidebar:
    sidebar_masthead("Player Intelligence")

    all_players = pa.list_players(deliveries_raw)
    default_idx = all_players.index("V Kohli") if "V Kohli" in all_players else 0
    selected_player = st.selectbox("Select Player", all_players, index=default_idx, key="player_select")

    st.markdown(
        f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; "
        f"letter-spacing:0.1em; font-weight:700; margin:14px 0 8px 0;'>Performance Filters</p>",
        unsafe_allow_html=True,
    )

    raw_seasons = matches_raw["season"].dropna().unique()
    season_list = ["All Seasons"] + sorted(int(s) for s in raw_seasons)
    selected_season = st.selectbox("Season", season_list, key="player_season")

    teams_list = ["All Teams"] + sorted(set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna()))
    selected_opponent = st.selectbox("Vs Opponent", teams_list, key="player_opponent")

    venues_list = ["All Venues"] + sorted(matches_raw["venue"].dropna().unique())
    selected_venue = st.selectbox("Venue", venues_list, key="player_venue")

    phase_list = ["All Phases", "Powerplay", "Middle Overs", "Death Overs"]
    selected_phase = st.selectbox("Match Phase", phase_list, key="player_phase")

# ──────────────────────────────────────────────────────────────
# Apply Filters
# ──────────────────────────────────────────────────────────────

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()

if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_venue != "All Venues":
    matches = matches[matches["venue"] == selected_venue]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

if selected_opponent != "All Teams":
    deliveries = deliveries[deliveries["bowling_team"] == selected_opponent]

if selected_phase != "All Phases" and "phase" in deliveries.columns:
    deliveries = deliveries[deliveries["phase"] == selected_phase]

any_filter_active = (
    selected_season != "All Seasons"
    or selected_venue != "All Venues"
    or selected_opponent != "All Teams"
    or selected_phase != "All Phases"
)

# ──────────────────────────────────────────────────────────────
# Centralized Analytics
# ──────────────────────────────────────────────────────────────

profile = pa.player_profile(deliveries, selected_player)
batting = profile["batting"]
bowling = profile["bowling"]

if profile["matches"] == 0:
    st.warning(
        f"No data available for **{selected_player}** under the current filters. "
        "Try widening the season, venue, or opponent filter."
    )
    st.stop()

# Percentile ranking is always computed career-wide (unfiltered) -- ranking a
# player against peers using a narrow filtered slice would be statistically
# noisy and wouldn't answer "how good is this player," only "how did this
# narrow slice go."
bat_pct = pa.batting_percentiles(deliveries_raw, selected_player)
bowl_pct = pa.bowling_percentiles(deliveries_raw, selected_player)
bat_strengths, bat_weaknesses = ([], [])
bowl_strengths, bowl_weaknesses = ([], [])
if bat_pct:
    bat_strengths, bat_weaknesses = pa.strengths_and_weaknesses(bat_pct, pa.BATTING_PERCENTILE_METRICS)
if bowl_pct:
    bowl_strengths, bowl_weaknesses = pa.strengths_and_weaknesses(bowl_pct, pa.BOWLING_PERCENTILE_METRICS)

# Form projection also runs on full career history, independent of filters --
# "what's likely next" is a property of the player's real chronology, not of
# whatever slice happens to be selected.
form = pred.project_next_innings_runs(deliveries_raw, matches_raw, selected_player)

filter_summary = selected_season if selected_season != "All Seasons" else "2008 – 2026"

# ──────────────────────────────────────────────────────────────
# Hero + Career Snapshot
# ──────────────────────────────────────────────────────────────

hero_banner(
    eyebrow="Player Intelligence Profile",
    title=selected_player,
    subtitle=f"{profile['role']} · {profile['primary_team'] or 'Team unknown'} · View: {filter_summary}",
    tag=profile["role"],
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    metric_card("Matches", format_number(profile["matches"]), icon="🏏", subtitle="Matches involved")
with k2:
    hs_suffix = "*" if batting["highest_score_not_out"] else ""
    metric_card("Runs", format_number(batting["runs"]), icon="🔥", subtitle=f"HS: {batting['highest_score']}{hs_suffix}")
with k3:
    metric_card("Batting Avg", format_number(batting["average"], 2), icon="📈",
                subtitle=f"Strike Rate: {format_number(batting['strike_rate'], 2)}")
with k4:
    metric_card("Wickets", format_number(bowling["wickets"]), icon="🎳", subtitle=f"Best: {bowling['best_figures']}")
with k5:
    metric_card("Economy", format_number(bowling["economy"], 2), icon="🎯",
                subtitle=f"Overs: {format_number(bowling['overs'], 1)}")
with k6:
    metric_card("Impact Index", format_number(profile["impact_score"], 1), icon="⚡",
                subtitle=f"Consistency: {format_number(profile['consistency_score'], 1)}")

st.caption(
    "Impact Index and Consistency Score are custom composite indices computed from this "
    "dataset, not official cricket statistics — see src/analytics/player_analytics.py."
)

spacer()

# ──────────────────────────────────────────────────────────────
# Tabbed Intelligence Profile
# ──────────────────────────────────────────────────────────────

tab_overview, tab_batting, tab_bowling, tab_form = st.tabs(
    ["🧭 Overview", "🏏 Batting Intelligence", "🎳 Bowling Intelligence", "📈 Form & Ranking"]
)

with tab_overview:
    section_header("Scouting Summary", "Strengths & weaknesses, ranked against qualified peers career-wide", "🔎")

    def _chip_row(strengths, weaknesses, domain):
        if not strengths and not weaknesses:
            st.caption(f"Not enough career-wide {domain.lower()} volume to rank strengths/weaknesses yet.")
            return
        parts = []
        for s in strengths:
            parts.append(badge(f"▲ {s}", "green"))
        for w in weaknesses:
            parts.append(badge(f"▼ {w}", "danger"))
        st.markdown(
            f"<p style='margin:0 0 4px; font-size:11.5px; color:{TEXT_SECONDARY}; font-weight:600; "
            f"text-transform:uppercase; letter-spacing:0.06em;'>{domain}</p>"
            f"<div style='display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px;'>{''.join(parts)}</div>",
            unsafe_allow_html=True,
        )

    _chip_row(bat_strengths, bat_weaknesses, "Batting")
    _chip_row(bowl_strengths, bowl_weaknesses, "Bowling")

    if bat_strengths or bat_weaknesses or bowl_strengths or bowl_weaknesses:
        summary_parts = []
        if bat_strengths:
            summary_parts.append(f"ranks in the top quartile of qualified batters for {', '.join(bat_strengths).lower()}")
        if bat_weaknesses:
            summary_parts.append(f"sits in the bottom quartile for {', '.join(bat_weaknesses).lower()}")
        if bowl_strengths:
            summary_parts.append(f"ranks in the top quartile of qualified bowlers for {', '.join(bowl_strengths).lower()}")
        if bowl_weaknesses:
            summary_parts.append(f"sits in the bottom quartile for {', '.join(bowl_weaknesses).lower()}")
        if summary_parts:
            insight_card(
                title="Data-Derived Summary",
                body=f"{selected_player} {'; '.join(summary_parts)}, compared to peers meeting the qualification threshold.",
                icon="◆",
                variant="info",
            )

    spacer()
    section_header("Recent Form", "Last 5 innings, career-wide", "📉")
    if form:
        fc1, fc2 = st.columns([1, 2])
        with fc1:
            spark = sparkline_svg(form["recent_innings"], color=PRIMARY, width=160, height=44)
            st.markdown(
                f"<div style='background:{SURFACE}; border-radius:10px; padding:14px 18px; margin-bottom:10px;'>"
                f"{spark}<p style='margin:8px 0 0; font-size:11px; color:{TEXT_MUTED};'>"
                f"Last {form['innings_used']} innings: {', '.join(str(r) for r in form['recent_innings'])}</p></div>",
                unsafe_allow_html=True,
            )
        with fc2:
            insight_card(
                title=f"{badge('Model-Generated', 'model')}&ensp;Next-Innings Projection",
                body=(
                    f"Projected runs: <b>{form['projected_runs']}</b> "
                    f"(recent-form average {form['recent_form_average']}, career average {form['career_average_runs']}). "
                    f"A blended estimate, not a guarantee — single T20 innings scores carry high variance, so treat this "
                    f"as a directional form signal rather than a precise forecast."
                ),
                icon="🤖",
                variant="success",
            )
    else:
        empty_state("Not enough career innings history to project form for this player.")

with tab_batting:
    if batting["balls"] == 0:
        empty_state(f"{selected_player} has no recorded batting deliveries under the current filters.")
    else:
        section_header("Batting Performance & Trends", "Seasonal scoring & boundary dynamics", "📊")
        col_b1, col_b2 = st.columns(2)

        with col_b1:
            season_trend = pa.batting_season_trend(deliveries, matches, selected_player)
            if season_trend.empty:
                empty_state("No season-by-season batting data available.")
            else:
                fig = px.bar(
                    season_trend, x="season", y="runs", text="runs", color="strike_rate",
                    color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                    title=f"Runs & Strike Rate per Season — {selected_player}",
                    labels={"season": "Season", "runs": "Runs", "strike_rate": "Strike Rate"},
                )
                fig.update_traces(textposition="outside", textfont_size=10)
                fig.update_layout(height=380, xaxis=dict(type="category", title=""))
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_b2:
            dist_df = {
                "Shot Outcome": ["Dot Balls", "Singles/Doubles/Triples", "Fours", "Sixes"],
                "Count": [
                    batting["dot_balls"],
                    max(batting["balls"] - batting["dot_balls"] - batting["fours"] - batting["sixes"], 0),
                    batting["fours"],
                    batting["sixes"],
                ],
            }
            fig = px.pie(
                dist_df, names="Shot Outcome", values="Count", hole=0.55,
                color_discrete_sequence=[SURFACE, SECONDARY, PRIMARY, ACCENT],
                title="Shot Breakdown",
            )
            fig.update_traces(textinfo="percent+label", textfont_size=11)
            fig.update_layout(height=380)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Phase, Venue & Opposition", "Where the runs come from", "⚡")
        col_s1, col_s2, col_s3 = st.columns(3)

        with col_s1:
            phase_df = pa.batting_phase_split(deliveries, selected_player)
            if phase_df.empty:
                empty_state("Match phase data unavailable.")
            else:
                fig = px.bar(
                    phase_df, x="phase", y="runs", color="strike_rate", text="runs",
                    color_continuous_scale=[[0, SECONDARY], [1, ACCENT]],
                    title="Runs by Phase",
                    labels={"phase": "", "runs": "Runs", "strike_rate": "Strike Rate"},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=340)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_s2:
            venue_runs = (
                deliveries[deliveries["batter"] == selected_player]
                .merge(matches[["match_id", "venue"]], on="match_id", how="left")
                .groupby("venue")["batter_runs"].sum()
                .reset_index(name="Runs").sort_values("Runs", ascending=False).head(8)
                .sort_values("Runs", ascending=True)
            )
            if venue_runs.empty:
                empty_state("Venue data unavailable.")
            else:
                fig = px.bar(
                    venue_runs, x="Runs", y="venue", orientation="h", text="Runs",
                    color="Runs", color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                    title="Top Venues by Runs", labels={"venue": ""},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=340, coloraxis_showscale=False)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_s3:
            opp_runs = (
                deliveries[deliveries["batter"] == selected_player]
                .groupby("bowling_team")["batter_runs"].sum()
                .reset_index(name="Runs").sort_values("Runs", ascending=False).head(8)
                .sort_values("Runs", ascending=True)
            )
            if opp_runs.empty:
                empty_state("Opponent data unavailable.")
            else:
                fig = px.bar(
                    opp_runs, x="Runs", y="bowling_team", orientation="h", text="Runs",
                    color="Runs", color_continuous_scale=[[0, ACCENT], [1, PRIMARY]],
                    title="Runs vs Each Franchise", labels={"bowling_team": ""},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=340, coloraxis_showscale=False)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Advanced Batting Ratios", "Boundary & rotation efficiency", "📐")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            metric_card("Boundary Run %", format_percent(batting["boundary_run_pct"]), icon="🎯", subtitle="Runs from 4s & 6s")
        with a2:
            metric_card("Dot Ball %", format_percent(batting["dot_ball_pct"]), icon="🛑", subtitle="Balls faced with no run")
        with a3:
            metric_card("Balls / Boundary", format_number(batting["balls_per_boundary"], 1), icon="⚡", subtitle="Boundary frequency")
        with a4:
            metric_card("50s / 100s", f"{batting['fifties']} / {batting['hundreds']}", icon="💯", subtitle="Milestone innings")

        spacer()
        section_header("Match-by-Match Log", "Detailed batting breakdown", "📋")
        match_log = pa.batting_match_log(deliveries, matches, selected_player)
        render_table(match_log, filename=f"{selected_player.replace(' ', '_')}_batting_log.csv", key="batting_log_download")

with tab_bowling:
    if bowling["balls"] == 0:
        empty_state(f"{selected_player} has no recorded bowling deliveries under the current filters.")
    else:
        section_header("Bowling Performance & Economy Trends", "Wicket-taking & economy profile", "🎳")
        col_bw1, col_bw2 = st.columns(2)

        with col_bw1:
            bowl_trend = pa.bowling_season_trend(deliveries, matches, selected_player)
            if bowl_trend.empty:
                empty_state("No season-by-season bowling data available.")
            else:
                fig = px.bar(
                    bowl_trend, x="season", y="wickets", color="economy", text="wickets",
                    color_continuous_scale=[[0, PRIMARY], [1, ACCENT]],
                    title=f"Wickets & Economy per Season — {selected_player}",
                    labels={"season": "Season", "wickets": "Wickets", "economy": "Economy"},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=360, xaxis=dict(type="category", title=""))
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_bw2:
            wicket_rows = deliveries[
                (deliveries["bowler"] == selected_player)
                & (deliveries["is_wicket"] == 1)
                & (~deliveries["dismissal_kind"].astype(str).str.lower().isin(pa.NON_BOWLER_DISMISSALS))
            ]
            if wicket_rows.empty:
                empty_state("No wicket dismissal breakdown available.")
            else:
                d_type = wicket_rows["dismissal_kind"].value_counts().reset_index()
                d_type.columns = ["Dismissal Type", "Count"]
                fig = px.pie(
                    d_type, names="Dismissal Type", values="Count", hole=0.55,
                    color_discrete_sequence=PALETTE, title="Wicket Dismissal Breakdown",
                )
                fig.update_traces(textinfo="percent+label")
                fig.update_layout(height=360)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Phase & Venue", "Where the wickets come from", "⚡")
        col_p1, col_p2 = st.columns(2)

        with col_p1:
            phase_bowl = pa.bowling_phase_split(deliveries, selected_player)
            if phase_bowl.empty:
                empty_state("Match phase data unavailable.")
            else:
                fig = px.bar(
                    phase_bowl, x="phase", y="wickets", color="economy", text="wickets",
                    color_continuous_scale=[[0, PRIMARY], [1, ACCENT]],
                    title="Wickets by Phase", labels={"phase": "", "wickets": "Wickets", "economy": "Economy"},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=340)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        with col_p2:
            venue_wkts = (
                wicket_rows.merge(matches[["match_id", "venue"]], on="match_id", how="left")
                .groupby("venue").size().reset_index(name="Wickets")
                .sort_values("Wickets", ascending=False).head(8).sort_values("Wickets", ascending=True)
            ) if not wicket_rows.empty else wicket_rows
            if venue_wkts is None or len(venue_wkts) == 0:
                empty_state("Venue wicket data unavailable.")
            else:
                fig = px.bar(
                    venue_wkts, x="Wickets", y="venue", orientation="h", text="Wickets",
                    color="Wickets", color_continuous_scale=[[0, SECONDARY], [1, ACCENT]],
                    title="Top Venues by Wickets", labels={"venue": ""},
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(height=340, coloraxis_showscale=False)
                st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

        spacer()
        section_header("Advanced Bowling Ratios", "Control & strike efficiency", "📐")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            metric_card("Bowling Average", format_number(bowling["bowling_average"], 2), icon="📉", subtitle="Runs per wicket")
        with a2:
            metric_card("Bowling Strike Rate", format_number(bowling["bowling_strike_rate"], 2), icon="⚡", subtitle="Balls per wicket")
        with a3:
            metric_card("Dot Ball %", format_percent(bowling["dot_ball_pct"]), icon="🛑", subtitle="Bowler dot percentage")
        with a4:
            metric_card("Best Figures", bowling["best_figures"], icon="🏆", subtitle="Best single-innings return")

        spacer()
        section_header("Match-by-Match Log", "Detailed bowling breakdown", "📋")
        bowl_log = pa.bowling_match_log(deliveries, matches, selected_player)
        render_table(bowl_log, filename=f"{selected_player.replace(' ', '_')}_bowling_log.csv", key="bowling_log_download")

with tab_form:
    section_header("Percentile Ranking", "Career-wide, against qualified peers (min. balls threshold)", "📊")

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        st.markdown(f"<p style='font-size:12.5px; font-weight:700; color:{TEXT_SECONDARY}; margin-bottom:10px;'>BATTING</p>", unsafe_allow_html=True)
        if bat_pct:
            for key, label in pa.BATTING_PERCENTILE_METRICS.items():
                value = bat_pct.get(key)
                if value is not None:
                    percentile_bar(label, value, f"{value:.0f}th pct")
        else:
            empty_state(f"{selected_player} hasn't faced enough balls career-wide to rank against qualified peers.")

    with col_r2:
        st.markdown(f"<p style='font-size:12.5px; font-weight:700; color:{TEXT_SECONDARY}; margin-bottom:10px;'>BOWLING</p>", unsafe_allow_html=True)
        if bowl_pct:
            for key, label in pa.BOWLING_PERCENTILE_METRICS.items():
                value = bowl_pct.get(key)
                if value is not None:
                    percentile_bar(label, value, f"{value:.0f}th pct")
        else:
            empty_state(f"{selected_player} hasn't bowled enough balls career-wide to rank against qualified peers.")

    spacer()
    section_header("Model Evaluation", "How the form-projection model actually performs", "🧪")
    evaluation = _cached_form_evaluation(matches_raw, deliveries_raw)
    if evaluation.get("evaluated"):
        improvement = evaluation["improvement_pct"]
        verdict = (
            f"beats a simple career-average baseline by {improvement:.1f}%"
            if improvement is not None and improvement > 2
            else "performs comparably to a simple career-average baseline — real T20 batting scores are close to noise around a player's true ability, so this projection should be read as a form signal, not a precise forecast"
        )
        insight_card(
            title="Backtested Against Real Career Histories",
            body=(
                f"Tested on {evaluation['predictions_tested']:,} real next-innings predictions across "
                f"{evaluation['players_used']} qualified players: model MAE {evaluation['model_mae']}, "
                f"baseline MAE {evaluation['baseline_mae']}. This model {verdict}."
            ),
            icon="🧪",
            variant="info",
        )
    else:
        st.caption("Not enough qualified players to run a backtest evaluation.")

if any_filter_active:
    st.caption(
        "Career snapshot and match logs reflect the current filters. Percentile ranking and "
        "form projection always use full career history for statistical stability."
    )

spacer()
page_footer(
    f"CPIS &nbsp;·&nbsp; Player Intelligence &nbsp;·&nbsp; "
    f"{selected_player} &nbsp;·&nbsp; Powered by Cricsheet Engine"
)
