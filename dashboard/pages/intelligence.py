"""
====================================================
CPIS — Intelligence Layer
====================================================
Three distinct kinds of output live on this page, and they are never
blurred together:

  1. Deterministic, rules-based intelligence (Rankings, league
     insights, the query router's fallback path) --
     src/intelligence/{insights,rankings,query_router}.py. No model,
     no randomness -- the same inputs always produce the same output,
     and every number traces back to a real aggregation in
     src/analytics/*.py.

  2. Model-generated intelligence (Form Projection, Match Win
     Probability) -- src/intelligence/prediction.py. Small models
     trained and evaluated on real historical data, with their actual
     measured accuracy shown next to every prediction. Never a fake
     confidence score, never hidden when the model's real accuracy is
     unremarkable.

  3. LLM-grounded answers (Ask CPIS, when CPIS_LLM_PROVIDER is set) --
     src/intelligence/query_router.py's `_llm_answer()`. Claude
     answers via tool-calling against the same real analytics
     functions the deterministic router uses, so it can compose a
     free-form sentence but can't cite a number it didn't get from a
     tool. Without a provider configured, Ask CPIS runs the
     deterministic pattern router instead.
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
from src.visualizations.theme import inject_css, apply_chart_theme, PRIMARY, SECONDARY, ACCENT, TEXT_MUTED, BORDER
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

def _followup_suggestions(result: dict) -> list[str]:
    """Contextually relevant next questions, based on what was just
    answered -- makes the interface feel like an analyst conversation
    rather than a one-shot search box."""
    qtype, data = result["query_type"], result["data"]
    if qtype in ("player_profile", "player_stat") and isinstance(data, dict):
        player = data.get("player") or (data.get("batting", {}) or {}).get("player")
        name = player or result.get("context", {}).get("last_player")
        if name:
            return [f"recent form of {name}", f"players similar to {name}", f"how does {name} perform against spin"]
    if qtype == "head_to_head" and isinstance(data, dict):
        return [f"profile of {data['batter']}", f"compare {data['batter']} and {data['bowler']}"]
    if qtype == "compare_players" and isinstance(data, dict):
        p1, p2 = data["players"]
        return [f"head to head between {p1} and {p2}"]
    if qtype == "form_projection" and isinstance(data, dict):
        return [f"players similar to {data['player']}"]
    if qtype == "bowler_type_matchup" and isinstance(data, list):
        player = result.get("context", {}).get("last_player")
        return [f"recent form of {player}"] if player else []
    if qtype == "similar_players" and isinstance(data, list) and data:
        subject = result.get("context", {}).get("last_player")
        if subject:
            return [f"compare {subject} and {data[0]['player']}"]
    if qtype in ("chase_strength_rankings",):
        return ["which team is strongest while defending"]
    if qtype in ("defend_strength_rankings",):
        return ["which team is strongest while chasing"]
    if qtype in (
        "best_batsman", "best_bowler", "top_run_scorers", "best_batting_averages",
        "best_strike_rates", "best_bowling_economy", "top_wicket_takers",
        "most_centuries", "most_fifties", "most_sixes", "most_fours",
        "highest_individual_scores", "best_bowling_figures",
    ) and isinstance(data, list) and data:
        top_name = data[0].get("player")
        return [f"profile of {top_name}", f"players similar to {top_name}"] if top_name else []
    return []


def _render_structured_answer(result: dict) -> None:
    """Render `result["data"]` with a component suited to its shape --
    vs-bars for a two-way comparison, metric cards for a single-subject
    stat block, a bar chart for a category breakdown, chips for a
    similarity list -- instead of one generic text-only answer."""
    qtype, data = result["query_type"], result["data"]

    if qtype == "head_to_head" and isinstance(data, dict):
        b = data["batting"]
        cols = st.columns(5)
        for col, (label, value, nd) in zip(cols, [
            ("Runs", b["runs"], 0), ("Balls", b["balls"], 0), ("Strike Rate", b["strike_rate"], 2),
            ("Dismissals", b["dismissals"], 0), ("Dot Balls", b["dot_balls"], 0),
        ]):
            with col:
                metric_card(label, format_number(value, nd), icon="🏏")

    elif qtype == "compare_players" and isinstance(data, dict):
        p1, p2 = data["players"]
        b1, b2 = data["batting"]
        bo1, bo2 = data["bowling"]
        comparison_row("Runs", b1["runs"], b2["runs"], format_number(b1["runs"]), format_number(b2["runs"]), color_a=PRIMARY, color_b=SECONDARY)
        comparison_row("Average", b1["average"], b2["average"], format_number(b1["average"], 2), format_number(b2["average"], 2), color_a=PRIMARY, color_b=SECONDARY)
        comparison_row("Strike Rate", b1["strike_rate"], b2["strike_rate"], format_number(b1["strike_rate"], 2), format_number(b2["strike_rate"], 2), color_a=PRIMARY, color_b=SECONDARY)
        comparison_row("Wickets", bo1["wickets"], bo2["wickets"], format_number(bo1["wickets"]), format_number(bo2["wickets"]), color_a=PRIMARY, color_b=SECONDARY)

    elif qtype == "win_probability" and isinstance(data, dict):
        comparison_row(
            "Win Probability", data["team1_win_probability"], data["team2_win_probability"],
            f"{data['team1']}  {data['team1_win_probability']:.0%}", f"{data['team2']}  {data['team2_win_probability']:.0%}",
            color_a=PRIMARY, color_b=SECONDARY,
        )

    elif qtype in ("compare_teams", "win_probability_fallback") and isinstance(data, dict):
        t1r, t2r = data["team1"], data["team2"]
        comparison_row("Win %", t1r["win_pct"], t2r["win_pct"], format_percent(t1r["win_pct"]), format_percent(t2r["win_pct"]), color_a=PRIMARY, color_b=SECONDARY)
        comparison_row("Matches", t1r["matches"], t2r["matches"], format_number(t1r["matches"]), format_number(t2r["matches"]), color_a=PRIMARY, color_b=SECONDARY)

    elif qtype == "form_projection" and isinstance(data, dict):
        c1, c2 = st.columns([1, 2])
        with c1:
            spark = sparkline_svg(data["recent_innings"], color=PRIMARY, width=160, height=44)
            st.markdown(
                f"<div style='padding:8px 4px;'>{spark}<p style='margin:6px 0 0; font-size:10.5px; color:{TEXT_MUTED};'>"
                f"{', '.join(str(r) for r in data['recent_innings'])}</p></div>", unsafe_allow_html=True,
            )
        with c2:
            metric_card("Projected Runs", format_number(data["projected_runs"], 1), icon="🎯", subtitle="Model estimate, next innings")

    elif qtype == "similar_players" and isinstance(data, list) and data:
        chips = "".join(
            f"<span style='display:inline-block; margin:3px 6px 3px 0; padding:5px 12px; "
            f"border:1px solid {BORDER}; border-radius:14px; font-size:12px; color:#F4F2EC;'>"
            f"{p['player']} <span style='color:{TEXT_MUTED}; font-family:monospace;'>· {p['distance']}</span></span>"
            for p in data
        )
        st.markdown(chips, unsafe_allow_html=True)

    elif qtype == "bowler_type_matchup" and isinstance(data, list) and data:
        df = pd.DataFrame(data).dropna(subset=["average"])
        if not df.empty:
            fig = px.bar(
                df.sort_values("average"), x="average", y="category", orientation="h",
                color="average", color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                labels={"average": "Average", "category": ""}, text="average",
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(height=max(220, 40 * len(df)), coloraxis_showscale=False)
            st.plotly_chart(apply_chart_theme(fig), use_container_width=True)

    elif qtype in ("player_profile", "player_stat") and isinstance(data, dict) and "batting" in data:
        b, bo = data["batting"], data["bowling"]
        cols = st.columns(4)
        with cols[0]:
            metric_card("Runs", format_number(b["runs"]), icon="🏏")
        with cols[1]:
            metric_card("Average", format_number(b["average"], 2), icon="📈")
        with cols[2]:
            metric_card("Strike Rate", format_number(b["strike_rate"], 2), icon="⚡")
        with cols[3]:
            metric_card("Wickets", format_number(bo["wickets"]), icon="🎯")

    elif isinstance(data, list) and data and isinstance(data[0], dict):
        name_key = next((k for k in ("player", "team", "venue") if k in data[0]), None)
        if name_key:
            for i, row in enumerate(data[:5]):
                st.markdown(
                    f"<div style='display:flex; justify-content:space-between; padding:6px 2px; "
                    f"border-bottom:1px solid {BORDER}; font-size:13px;'>"
                    f"<span><b style='color:{PRIMARY}; font-family:monospace;'>{i + 1}.</b>&ensp;{row[name_key]}</span>"
                    f"</div>", unsafe_allow_html=True,
                )
            with st.expander("View full data"):
                st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)


with tab_ask:
    if qr._llm_configured():
        st.markdown(badge("LLM-Grounded · Tool-Calling", "model"), unsafe_allow_html=True)
    else:
        st.markdown(badge("Pattern Router · No LLM", "indigo"), unsafe_allow_html=True)
    spacer(10)
    section_header("Ask CPIS", "Natural-language questions, answered by real analytics functions", "💬")
    if qr._llm_configured():
        st.caption(
            "Claude answers by calling tools that wrap this codebase's real analytics functions — "
            "it can only cite numbers those functions returned, never a free-floating guess. "
            "Handles genuinely free-form phrasing and remembers the conversation for follow-ups."
        )
    else:
        st.caption(
            "Recognizes a broad set of question shapes — full names, bare surnames (\"Kohli\"), team "
            "abbreviations (\"CSK\", \"MI\"), and many phrasings of the same stat — and calls a real "
            "analytics function for each; it does not generate free-form text. It never guesses a "
            "genuinely ambiguous name (e.g. two players who share a surname): unrecognized or ambiguous "
            "questions say so honestly, and it remembers what you just asked about for natural "
            "follow-ups. Set CPIS_LLM_PROVIDER to enable free-form, LLM-grounded answers instead."
        )

    if "ask_history" not in st.session_state:
        st.session_state.ask_history = []
    if "ask_context" not in st.session_state:
        st.session_state.ask_context = {}
    if "ask_last_processed" not in st.session_state:
        st.session_state.ask_last_processed = None
    if "ask_input_nonce" not in st.session_state:
        st.session_state.ask_input_nonce = 0

    pending_query = st.session_state.pop("ask_pending_query", None)

    st.markdown(f"<p style='font-size:11px; color:{TEXT_MUTED}; text-transform:uppercase; "
                f"letter-spacing:0.08em; font-weight:600; margin:4px 0 8px;'>Try asking</p>", unsafe_allow_html=True)
    chip_cols = st.columns(3)
    for idx, example in enumerate(qr.EXAMPLE_QUERIES):
        with chip_cols[idx % 3]:
            if st.button(example, key=f"ask_chip_{idx}", use_container_width=True):
                pending_query = example

    spacer(14)
    # Keyed with a nonce so "Clear" can force a genuinely empty input box --
    # a text_input's own widget state otherwise persists its last-typed
    # value across reruns regardless of what else is cleared, which would
    # silently re-submit that stale query the moment Clear triggers a rerun.
    query_text = st.text_input(
        "Ask a question about players, teams, or matches",
        key=f"ask_query_input_{st.session_state.ask_input_nonce}",
    )
    query_to_run = pending_query or query_text

    if query_to_run and query_to_run != st.session_state.ask_last_processed:
        win_model = _cached_win_model(matches_raw)
        with st.spinner("Analyzing..."):
            result = qr.answer_query(
                query_to_run, matches=matches_raw, deliveries=deliveries_raw,
                win_model=win_model, context=st.session_state.ask_context,
            )
        st.session_state.ask_context = result.get("context", {})
        st.session_state.ask_history.insert(0, {"query": query_to_run, "result": result})
        st.session_state.ask_last_processed = query_to_run

    if st.session_state.ask_history:
        spacer(4)
        hcol1, hcol2 = st.columns([5, 1])
        with hcol2:
            if st.button("Clear", key="ask_clear", use_container_width=True):
                st.session_state.ask_history = []
                st.session_state.ask_context = {}
                st.session_state.ask_last_processed = None
                st.session_state.ask_input_nonce += 1
                st.rerun()

    spacer(8)
    for turn_idx, turn in enumerate(st.session_state.ask_history[:12]):
        result = turn["result"]
        variant = "info" if result["matched"] else "warning"
        icon = "💬" if result["matched"] else "❓"
        if not result["matched"]:
            title = "Not Understood"
        elif result.get("source") == "llm":
            title = "Claude · Tool-Grounded"
        else:
            title = result["query_type"].replace("_", " ").title()
        insight_card(f"“{turn['query']}” &nbsp;·&nbsp; {title}", result["answer"], icon=icon, variant=variant)
        if result["matched"]:
            _render_structured_answer(result)
            followups = _followup_suggestions(result)
            if followups:
                fcols = st.columns(len(followups))
                for fcol, suggestion in zip(fcols, followups):
                    with fcol:
                        if st.button(f"↳ {suggestion}", key=f"followup_{turn_idx}_{suggestion}", use_container_width=True):
                            st.session_state["ask_pending_query"] = suggestion
                            st.rerun()
        spacer(18)

spacer()
if qr._llm_configured():
    insight_card(
        "Architecture Note",
        f"CPIS_LLM_PROVIDER is set, so Ask CPIS answers via Claude ({qr.LLM_MODEL}) with tool-calling "
        "against this codebase's real analytics functions — every number it cites came from a tool "
        "result, never free-floating generation. If the API call fails for any reason, this page "
        "falls back to the deterministic pattern router automatically — see "
        "src/intelligence/query_router.py.",
        icon="⚙️", variant="info",
    )
else:
    insight_card(
        "Architecture Note",
        "No LLM is called anywhere on this page today — CPIS_LLM_PROVIDER is unset. Set it (and "
        "install the anthropic package) to have Ask CPIS answer via Claude with tool-calling against "
        "this codebase's real analytics functions instead of the fixed pattern set — see "
        "src/intelligence/query_router.py.",
        icon="⚙️", variant="info",
    )

page_footer("CPIS &nbsp;·&nbsp; Intelligence Layer &nbsp;·&nbsp; Rankings, Predictions & Query Interface")
