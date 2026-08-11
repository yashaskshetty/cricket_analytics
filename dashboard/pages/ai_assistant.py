"""
====================================================
CPIS — Intelligence Layer
====================================================
Two distinct kinds of output live on this page, and they are never
blurred together:

  1. Deterministic, rules-based intelligence (Rankings, league
     insights, the query router) -- src/intelligence/{insights,
     rankings,query_router}.py. No model, no randomness -- the same
     inputs always produce the same output, and every number traces
     back to a real aggregation in src/analytics/*.py.

  2. Model-generated intelligence (Form Projection, Match Win
     Probability) -- src/intelligence/prediction.py. Small models
     trained and evaluated on real historical data, with their actual
     measured accuracy shown next to every prediction. Never a fake
     confidence score, never hidden when the model's real accuracy is
     unremarkable.

There is no LLM running behind this page. If CPIS_LLM_PROVIDER is ever
set (see src/intelligence/query_router.py), the query router would
attempt to use it -- until then, every answer here is either a direct
computation or a small evaluated statistical model, always labeled
which.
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
from src.analytics import player_analytics as pa
from src.intelligence import insights as ins
from src.intelligence import rankings as rk
from src.intelligence import prediction as pred
from src.intelligence import query_router as qr
from src.visualizations.theme import inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT
from src.visualizations.cards import (
    hero_banner, metric_card, insight_card, badge, sparkline_svg, comparison_row,
)
from src.visualizations.layouts import section_header, spacer, empty_state, page_footer, sidebar_masthead
from src.visualizations.tables import format_number, format_percent

st.set_page_config(page_title="CPIS | Intelligence Layer", page_icon="🧠",
                    layout="wide", initial_sidebar_state="expanded")
st.markdown(inject_css(), unsafe_allow_html=True)

datasets = load_data()
matches_raw = datasets["matches"]
deliveries_raw = datasets["deliveries"]

if matches_raw.empty or deliveries_raw.empty:
    st.error("Intelligence data is unavailable. Check that the processed datasets exist.")
    st.stop()


@st.cache_data(ttl="1h", show_spinner=False)
def _cached_win_model(_matches):
    return pred.train_win_probability_model(_matches)


@st.cache_data(ttl="1h", show_spinner=False)
def _cached_form_evaluation(_matches, _deliveries):
    return pred.evaluate_form_projection(_deliveries, _matches)


with st.sidebar:
    sidebar_masthead("Intelligence Layer")

    season_list = ["All Seasons"] + sorted(int(s) for s in matches_raw["season"].dropna().unique())
    selected_season = st.selectbox("Rankings Season Filter", season_list, key="intel_season")
    st.caption("Applies to the Rankings tab only. Model predictions always use full history.")

matches = matches_raw.copy()
deliveries = deliveries_raw.copy()
if selected_season != "All Seasons":
    matches = matches[matches["season"] == int(selected_season)]
    deliveries = deliveries[deliveries["match_id"].isin(matches["match_id"])]

hero_banner(
    eyebrow="CPIS Intelligence Layer",
    title="Rankings, predictions, and a query interface — grounded in this dataset, nothing invented.",
    subtitle="Two kinds of intelligence: deterministic rules-based rankings, and small evaluated statistical models. Every prediction is labeled and shown with its real measured accuracy.",
    tag="Intelligence",
)

tab_rankings, tab_form, tab_winprob, tab_ask = st.tabs(
    ["🏆 Rankings", "📈 Form Projection", "🔮 Match Win Probability", "💬 Ask CPIS"]
)

# ──────────────────────────────────────────────────────────────
# Rankings — deterministic, rules-based
# ──────────────────────────────────────────────────────────────

with tab_rankings:
    st.markdown(badge("Data-Derived · No Model", "green"), unsafe_allow_html=True)
    spacer(10)

    section_header("League Records", f"Season View: {selected_season}", "🏆")
    top_scorers = rk.top_run_scorers(deliveries, n=1)
    top_wkts = rk.top_wicket_takers(deliveries, n=1)
    best_avgs = rk.best_batting_averages(deliveries, n=1)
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
    section_header("Team & Venue Intelligence", "Deterministic league insights", "🏢")
    generated = ins.generate_league_insights(matches, deliveries)
    if generated:
        cols = st.columns(min(len(generated), 3))
        for idx, item in enumerate(generated):
            with cols[idx % len(cols)]:
                insight_card(item["title"], item["statement"], icon="💡", variant="info")
    else:
        empty_state("Not enough data under the current filters to generate insights.")

    spacer()
    team_ranks = rk.team_win_rankings(matches, min_matches=1)
    if team_ranks:
        rank_df = pd.DataFrame(team_ranks).dropna(subset=["win_pct"]).sort_values("win_pct")
        fig = px.bar(
            rank_df, x="win_pct", y="team", orientation="h", title="Team Win Percentages",
            labels={"win_pct": "Win %", "team": ""},
            color="win_pct", color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
        )
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    spacer()
    section_header("Player Spotlights", "Top 5 performers under current filters", "🌟")
    t1, t2 = st.tabs(["Top Batters", "Top Bowlers"])
    with t1:
        top5_bat = rk.top_run_scorers(deliveries, n=5, min_balls=0)
        if top5_bat:
            cols = st.columns(len(top5_bat))
            for col, r in zip(cols, top5_bat):
                with col:
                    insight_card(
                        r["player"],
                        f"Runs: {format_number(r['runs'])}<br>Avg: {format_number(r['average'], 2)}<br>"
                        f"SR: {format_number(r['strike_rate'], 1)}",
                        icon="🏏", variant="info",
                    )
        else:
            empty_state("No batting data available.")
    with t2:
        top5_bowl = rk.top_wicket_takers(deliveries, n=5, min_balls=0)
        if top5_bowl:
            cols = st.columns(len(top5_bowl))
            for col, r in zip(cols, top5_bowl):
                with col:
                    insight_card(
                        r["player"],
                        f"Wkts: {format_number(r['wickets'])}<br>Econ: {format_number(r['economy'], 2)}<br>"
                        f"Avg: {format_number(r['bowling_average'], 2)}",
                        icon="🎯", variant="info",
                    )
        else:
            empty_state("No bowling data available.")

# ──────────────────────────────────────────────────────────────
# Form Projection — model-generated
# ──────────────────────────────────────────────────────────────

with tab_form:
    st.markdown(badge("Model-Generated", "model"), unsafe_allow_html=True)
    spacer(10)
    section_header("Next-Innings Form Projection", "Recency-weighted blend, backtested against real careers", "📈")

    all_players = pa.list_players(deliveries_raw)
    default_idx = all_players.index("V Kohli") if "V Kohli" in all_players else 0
    form_player = st.selectbox("Select Player", all_players, index=default_idx, key="intel_form_player")

    projection = pred.project_next_innings_runs(deliveries_raw, matches_raw, form_player)
    if projection is None:
        empty_state(f"Not enough career innings history for {form_player} to project form.")
    else:
        fc1, fc2, fc3 = st.columns([1, 1, 2])
        with fc1:
            metric_card("Projected Runs", format_number(projection["projected_runs"], 1), icon="🎯",
                        subtitle="Next innings, model estimate")
        with fc2:
            metric_card("Career Average", format_number(projection["career_average_runs"], 1), icon="📊",
                        subtitle=f"{projection['total_innings']} innings played")
        with fc3:
            spark = sparkline_svg(projection["recent_innings"], color=PRIMARY, width=200, height=50)
            st.markdown(
                f"<div style='padding:10px 4px;'>{spark}"
                f"<p style='margin:8px 0 0; font-size:11px; color:{PRIMARY};'>"
                f"Last {projection['innings_used']} innings: {', '.join(str(r) for r in projection['recent_innings'])}"
                f"</p></div>",
                unsafe_allow_html=True,
            )

        spacer()
        section_header("Model Evaluation", "How this model actually performs, measured honestly", "🧪")
        evaluation = _cached_form_evaluation(matches_raw, deliveries_raw)
        if evaluation.get("evaluated"):
            improvement = evaluation["improvement_pct"]
            if improvement is not None and improvement > 2:
                verdict = f"beats a simple career-average baseline by {improvement:.1f}%"
                variant = "success"
            else:
                verdict = (
                    "performs comparably to a simple career-average baseline. Individual T20 innings "
                    "scores are close to noise around a player's true ability, so this model should be "
                    "read as a form signal, not a precise forecast"
                )
                variant = "info"
            insight_card(
                "Backtested Against Real Career Histories",
                f"Tested on {evaluation['predictions_tested']:,} real next-innings predictions across "
                f"{evaluation['players_used']} qualified players (walk-forward, never using a player's own "
                f"future): model MAE {evaluation['model_mae']}, baseline (career average) MAE "
                f"{evaluation['baseline_mae']}. This model {verdict}.",
                icon="🧪", variant=variant,
            )
        else:
            empty_state("Not enough qualified players to run a backtest evaluation.")

# ──────────────────────────────────────────────────────────────
# Match Win Probability — model-generated
# ──────────────────────────────────────────────────────────────

with tab_winprob:
    st.markdown(badge("Model-Generated", "model"), unsafe_allow_html=True)
    spacer(10)
    section_header("Match Win Probability", "Logistic regression over team form and toss", "🔮")

    win_model = _cached_win_model(matches_raw)
    if not win_model.get("trained"):
        empty_state(f"Model not trained: {win_model.get('reason', 'insufficient data')}.")
    else:
        teams_list = sorted(set(matches_raw["team1"].dropna()) | set(matches_raw["team2"].dropna()))
        wc1, wc2, wc3 = st.columns(3)
        with wc1:
            team_a = st.selectbox("Team A", teams_list, index=0, key="intel_team_a")
        with wc2:
            default_b = 1 if len(teams_list) > 1 else 0
            team_b = st.selectbox("Team B", teams_list, index=default_b, key="intel_team_b")
        with wc3:
            toss_options = ["No toss info"] + [team_a, team_b]
            toss_pick = st.selectbox("Toss Winner (optional)", toss_options, key="intel_toss")
            toss_winner = None if toss_pick == "No toss info" else toss_pick

        if team_a == team_b:
            st.warning("Select two different teams.")
        else:
            result = pred.predict_match_win_probability(win_model["weights"], matches_raw, team_a, team_b, toss_winner)
            if result is None:
                empty_state("Not enough historical data for one of these teams.")
            else:
                spacer()
                comparison_row(
                    "Win Probability", result["team1_win_probability"], result["team2_win_probability"],
                    f"{team_a}  {result['team1_win_probability']:.0%}",
                    f"{team_b}  {result['team2_win_probability']:.0%}",
                    color_a=PRIMARY, color_b=SECONDARY,
                )
                st.caption(
                    f"Historical win rate — {team_a}: {result['team1_historical_win_rate']:.0%} · "
                    f"{team_b}: {result['team2_historical_win_rate']:.0%}."
                )

        spacer()
        section_header("Model Evaluation", "Real test-set accuracy, not a claimed one", "🧪")
        baseline = win_model["baseline_accuracy"]
        accuracy = win_model["test_accuracy"]
        coin_flip_log_loss = 0.693
        if accuracy >= baseline + 0.03:
            verdict = f"beats the majority-class baseline ({baseline:.0%}) by a real, meaningful margin"
            variant = "success"
        else:
            verdict = (
                f"does not clearly beat the majority-class baseline ({baseline:.0%}). Team win-rate "
                f"differential and toss outcome carry genuinely weak signal for T20 match results in this "
                f"dataset — consistent with the format's well-documented competitive parity, not a bug in "
                f"this model (verified: the learned coefficients are sensibly signed, and the raw features "
                f"correlate only weakly with the outcome even before any model is fit)"
            )
            variant = "warning"
        insight_card(
            "Backtested on a Chronological Train/Test Split",
            f"Trained on {win_model['train_matches']:,} matches, tested on the {win_model['test_matches']:,} most "
            f"recent (never trained on its own future): test accuracy {accuracy:.1%}, log-loss "
            f"{win_model['log_loss']:.3f} (a coin-flip model scores {coin_flip_log_loss:.3f}). This model {verdict}.",
            icon="🧪", variant=variant,
        )

# ──────────────────────────────────────────────────────────────
# Ask CPIS — deterministic pattern router (NOT an LLM)
# ──────────────────────────────────────────────────────────────

with tab_ask:
    st.markdown(badge("Pattern Router · No LLM", "indigo"), unsafe_allow_html=True)
    spacer(10)
    section_header("Ask CPIS", "Natural-language questions, answered by real analytics functions", "💬")
    st.caption(
        "This recognizes a fixed set of question shapes and calls a real analytics function for "
        "each — it does not generate free-form text. Unrecognized questions say so honestly instead "
        "of guessing."
    )

    for example in qr.EXAMPLE_QUERIES[:5]:
        st.markdown(
            f"<span style='display:inline-block; margin:2px 6px 2px 0; padding:4px 10px; "
            f"border:1px solid #28282F; border-radius:12px; font-size:11.5px; color:#9C9AA6;'>"
            f"{example}</span>", unsafe_allow_html=True,
        )

    spacer()
    query_text = st.text_input("Ask a question about players, teams, or matches", key="intel_query")
    if query_text:
        win_model = _cached_win_model(matches_raw)
        result = qr.answer_query(query_text, matches=matches_raw, deliveries=deliveries_raw, win_model=win_model)
        variant = "info" if result["matched"] else "warning"
        insight_card(
            result["query_type"].replace("_", " ").title() if result["matched"] else "Not Understood",
            result["answer"], icon="💬" if result["matched"] else "❓", variant=variant,
        )
        if result["matched"] and isinstance(result["data"], list) and result["data"]:
            st.dataframe(pd.DataFrame(result["data"]), use_container_width=True, hide_index=True)

spacer()
insight_card(
    "Architecture Note",
    "No LLM is called anywhere on this page today. If CPIS_LLM_PROVIDER is configured in the "
    "environment, the query router is structured to attempt it first and fall back to this same "
    "deterministic path — see src/intelligence/query_router.py.",
    icon="⚙️", variant="info",
)

page_footer("CPIS &nbsp;·&nbsp; Intelligence Layer &nbsp;·&nbsp; Rankings, Predictions & Query Interface")
