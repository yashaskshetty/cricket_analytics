"""Deterministic, pattern-based natural-language query router.

No LLM runs here. This module recognizes a fixed set of query
*patterns* (top scorers, player profile, compare two players/teams,
team record, win probability, form projection, team/venue rankings),
extracts the entities mentioned (player/team names, a year, a "top N"
count), and calls the corresponding real function in src/analytics or
src/intelligence directly. Every returned "answer" is a plain sentence
built from a number this codebase actually computed -- never a
model-generated guess. A query that doesn't match a recognized pattern
returns an honest "not understood" result with example queries it can
answer, rather than a fabricated best-effort response.

Architecture seam for a future real LLM: if CPIS_LLM_PROVIDER is set in
the environment, answer_query() attempts `_llm_answer()` first (a
not-implemented stub below) and only falls back to the deterministic
router if that returns None. Without a provider configured -- the
default, since this project ships no LLM client or API key -- the
router never pretends an LLM is running; it just answers with the
pattern-based path directly.
"""

from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd

from src.analytics import player_analytics as pa
from src.analytics import team_analytics as ta
from src.intelligence import prediction, rankings

LLM_PROVIDER = os.environ.get("CPIS_LLM_PROVIDER", "").strip()


def _llm_configured() -> bool:
    return bool(LLM_PROVIDER)


def _llm_answer(query: str, context: dict[str, Any]) -> dict[str, Any] | None:
    """Placeholder seam for a real LLM-backed answer.

    Not implemented: this codebase does not ship an LLM client or API
    key. If CPIS_LLM_PROVIDER is ever set to a supported value, this is
    where a grounded request would be built -- e.g. tool-calling against
    rankings.py / prediction.py so the model can only cite numbers this
    codebase actually computed, never free-floating generation. Always
    returns None today, so answer_query() falls back to the
    deterministic router, which is always available.
    """
    return None


YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
TOP_N_RE = re.compile(r"\btop\s+(\d+)\b")
STAT_KEYWORDS = ("average", "strike rate", "wicket", "economy", "scorer", " runs")

EXAMPLE_QUERIES = [
    "top run scorers in 2023",
    "best bowling economy for Mumbai Indians",
    "compare V Kohli and MS Dhoni",
    "profile of Jasprit Bumrah",
    "Chennai Super Kings record",
    "win probability Mumbai Indians vs Chennai Super Kings",
    "recent form of V Kohli",
    "best teams",
    "highest scoring venues",
]


def _find_entities(query_lower: str, names: list[str]) -> list[str]:
    """Longest-name-first substring match (so a full team name is matched
    whole rather than colliding with a shorter name it contains), then
    re-ordered by where each match actually appears in the query -- so
    "compare Alice and Yusuf" reliably returns ["Alice", "Yusuf"], not an
    order determined by set iteration.
    """
    remaining = query_lower
    positions: dict[str, int] = {}
    for name in sorted(set(names), key=len, reverse=True):
        needle = name.lower()
        if needle and needle in remaining:
            positions[name] = query_lower.find(needle)
            remaining = remaining.replace(needle, " ")
    return [name for name, _ in sorted(positions.items(), key=lambda item: item[1])]


def _year(query: str) -> int | None:
    m = YEAR_RE.search(query)
    return int(m.group()) if m else None


def _top_n(query: str, default: int = 5) -> int:
    m = TOP_N_RE.search(query.lower())
    return int(m.group(1)) if m else default


def _result(query_type: str, answer: str, data: Any = None, matched: bool = True) -> dict[str, Any]:
    return {
        "matched": matched,
        "query_type": query_type,
        "answer": answer,
        "data": data,
        "source": "pattern-router" if matched else None,
    }


def _scope(
    deliveries: pd.DataFrame, matches: pd.DataFrame, year: int | None, team: str | None, side: str
) -> tuple[pd.DataFrame, int]:
    """Narrow deliveries to a season and/or team, and return a qualification
    threshold appropriate to that narrower scope (the whole-tournament
    default min_balls would silently zero out a single-team/season view).
    """
    d, m = deliveries, matches
    scoped = False
    if year is not None and "season" in m.columns:
        m = m[m["season"] == year]
        d = d[d["match_id"].isin(m["match_id"])]
        scoped = True
    if team is not None:
        col = "batting_team" if side == "bat" else "bowling_team"
        d = d[d[col] == team]
        scoped = True
    min_balls = 30 if scoped else (200 if side == "bat" else 120)
    return d, min_balls


def _leaderboard_sentence(
    data: list[dict], name_key: str, value_key: str, label: str, year: int | None = None, team: str | None = None
) -> str:
    if not data:
        return f"No qualified data found for {label} under the current scope."
    top = data[0]
    scope = ""
    if team:
        scope += f" for {team}"
    if year:
        scope += f" in {year}"
    value = top[value_key]
    value_str = f"{value:.2f}" if isinstance(value, float) else str(value)
    return f"{top[name_key]} leads {label}{scope} with {value_str}, from {len(data)} qualified entries shown."


def answer_query(
    query: str,
    *,
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    players: list[str] | None = None,
    teams: list[str] | None = None,
    win_model: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Route a free-text cricket question to a real analytics function.

    Returns {"matched", "query_type", "answer", "data", "source"}.
    """
    if not query or not query.strip():
        return _result("empty", "Ask a question about players, teams, or matches.", matched=False)

    if _llm_configured():
        llm_result = _llm_answer(query, {"matches": matches, "deliveries": deliveries})
        if llm_result is not None:
            return llm_result

    q = query.strip()
    ql = q.lower()
    players = players if players is not None else pa.list_players(deliveries)
    teams = teams if teams is not None else sorted(set(matches["team1"].dropna()) | set(matches["team2"].dropna()))

    found_players = _find_entities(ql, players)
    found_teams = _find_entities(ql, teams)
    year = _year(q)
    n = _top_n(q)
    is_compare = bool(re.search(r"\bvs\b|\bversus\b|\bcompare\b", ql))

    if is_compare and len(found_players) >= 2:
        p1, p2 = found_players[0], found_players[1]
        b1, b2 = pa.batting_summary(deliveries, p1), pa.batting_summary(deliveries, p2)
        bo1, bo2 = pa.bowling_summary(deliveries, p1), pa.bowling_summary(deliveries, p2)
        answer = (
            f"{p1}: {b1['runs']} runs (avg {b1['average']}, SR {b1['strike_rate']}), "
            f"{bo1['wickets']} wickets (econ {bo1['economy']}). "
            f"{p2}: {b2['runs']} runs (avg {b2['average']}, SR {b2['strike_rate']}), "
            f"{bo2['wickets']} wickets (econ {bo2['economy']})."
        )
        return _result("compare_players", answer, {"players": [p1, p2], "batting": [b1, b2], "bowling": [bo1, bo2]})

    if len(found_teams) >= 2 and (is_compare or any(k in ql for k in ("win", "predict", "chance", "probability"))):
        t1, t2 = found_teams[0], found_teams[1]
        if any(k in ql for k in ("win", "predict", "chance", "probability")):
            if win_model and win_model.get("trained"):
                pred_result = prediction.predict_match_win_probability(win_model["weights"], matches, t1, t2)
                if pred_result:
                    answer = (
                        f"Model estimate: {t1} {pred_result['team1_win_probability']:.0%} vs "
                        f"{t2} {pred_result['team2_win_probability']:.0%} win probability "
                        f"(historical win rates {pred_result['team1_historical_win_rate']:.0%} / "
                        f"{pred_result['team2_historical_win_rate']:.0%}). Model-generated estimate "
                        f"(test accuracy {win_model.get('test_accuracy', 'n/a')}) -- not a certainty."
                    )
                    return _result("win_probability", answer, pred_result)
            r1, r2 = ta.team_record(matches, t1), ta.team_record(matches, t2)
            answer = (
                f"No trained win-probability model available for this view. Historical record -- "
                f"{t1}: {r1['win_pct']}% win rate ({r1['matches']} matches). "
                f"{t2}: {r2['win_pct']}% win rate ({r2['matches']} matches)."
            )
            return _result("win_probability_fallback", answer, {"team1": r1, "team2": r2})
        r1, r2 = ta.team_record(matches, t1), ta.team_record(matches, t2)
        answer = (
            f"{t1}: {r1['matches']} matches, {r1['win_pct']}% win rate. "
            f"{t2}: {r2['matches']} matches, {r2['win_pct']}% win rate."
        )
        return _result("compare_teams", answer, {"team1": r1, "team2": r2})

    if found_players and any(k in ql for k in ("form", "recent", "trend", "next innings")):
        player = found_players[0]
        projection = prediction.project_next_innings_runs(deliveries, matches, player)
        if projection:
            answer = (
                f"{player}'s last {projection['innings_used']} innings: {projection['recent_innings']}. "
                f"Projected next-innings runs: {projection['projected_runs']} "
                f"(career average {projection['career_average_runs']}). Model-generated projection, "
                f"not a guarantee."
            )
            return _result("form_projection", answer, projection)
        return _result("form_projection", f"Not enough innings history for {player} to project form yet.", matched=False)

    if found_players:
        player = found_players[0]
        profile = pa.player_profile(deliveries, player)
        b, bo = profile["batting"], profile["bowling"]
        answer = (
            f"{player} ({profile['role']}, {profile['primary_team'] or 'team unknown'}): "
            f"{b['runs']} runs in {b['matches']} matches (avg {b['average']}, SR {b['strike_rate']}); "
            f"{bo['wickets']} wickets (econ {bo['economy']})."
        )
        return _result("player_profile", answer, profile)

    has_stat_keyword = any(k in f" {ql} " for k in STAT_KEYWORDS)

    if found_teams and not has_stat_keyword and not any(k in ql for k in ("rank", "standing", "best team")):
        team = found_teams[0]
        record = ta.team_record(matches, team)
        answer = (
            f"{team}: {record['matches']} matches, {record['wins']} wins, {record['losses']} losses, "
            f"{record['win_pct']}% win rate."
        )
        return _result("team_record", answer, record)

    scope_team = found_teams[0] if found_teams else None

    if "scorer" in ql or (" runs" in f" {ql}" and "wicket" not in ql):
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat")
        data = rankings.top_run_scorers(d, n=n, min_balls=min_balls)
        return _result("top_run_scorers", _leaderboard_sentence(data, "player", "runs", "runs", year, scope_team), data)

    if "average" in ql and "bowl" not in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat")
        data = rankings.best_batting_averages(d, n=n, min_balls=min_balls)
        return _result(
            "best_batting_averages",
            _leaderboard_sentence(data, "player", "average", "batting average", year, scope_team),
            data,
        )

    if "strike rate" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bat")
        data = rankings.best_strike_rates(d, n=n, min_balls=min_balls)
        return _result(
            "best_strike_rates", _leaderboard_sentence(data, "player", "strike_rate", "strike rate", year, scope_team), data
        )

    if "economy" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl")
        data = rankings.best_bowling_economy(d, n=n, min_balls=min_balls)
        return _result(
            "best_bowling_economy", _leaderboard_sentence(data, "player", "economy", "economy", year, scope_team), data
        )

    if "wicket" in ql:
        d, min_balls = _scope(deliveries, matches, year, scope_team, "bowl")
        data = rankings.top_wicket_takers(d, n=n, min_balls=min_balls)
        return _result(
            "top_wicket_takers", _leaderboard_sentence(data, "player", "wickets", "wickets", year, scope_team), data
        )

    if "venue" in ql:
        data = rankings.venue_rankings(matches, deliveries)[:n]
        return _result(
            "venue_rankings", _leaderboard_sentence(data, "venue", "average_score", "average innings score"), data
        )

    if "team" in ql or any(k in ql for k in ("rank", "standing", "best team")):
        data = rankings.team_win_rankings(matches)[:n]
        return _result("team_rankings", _leaderboard_sentence(data, "team", "win_pct", "win rate"), data)

    return _result(
        "unrecognized",
        "I couldn't match that to a supported query. Try one of: " + "; ".join(EXAMPLE_QUERIES[:4]) + ".",
        {"examples": EXAMPLE_QUERIES},
        matched=False,
    )
