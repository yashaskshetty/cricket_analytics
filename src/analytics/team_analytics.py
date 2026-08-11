"""On-demand team analytics for the CPIS dashboard.

Mirrors src/analytics/player_analytics.py: pure functions over an
already-loaded (and possibly already filtered) matches/deliveries
DataFrame, with no Streamlit dependency, so dashboard pages don't
reimplement win/loss/head-to-head math inline.

"No result" matches are excluded from the win-percentage denominator
(a match with no result is neither a win nor a loss).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

NO_RESULT_VALUES = {"no result", "abandoned"}


def _safe_div(numerator: float, denominator: float, ndigits: int = 2) -> float | None:
    if denominator in (0, None) or pd.isna(denominator):
        return None
    if numerator is None or pd.isna(numerator):
        return None
    return round(float(numerator) / float(denominator), ndigits)


def _is_no_result(matches: pd.DataFrame) -> pd.Series:
    if "result" not in matches.columns:
        return pd.Series(False, index=matches.index)
    return matches["result"].astype(str).str.lower().isin(NO_RESULT_VALUES)


def team_matches(matches: pd.DataFrame, team: str) -> pd.DataFrame:
    """All matches involving `team`, with an `opponent` column added."""
    played = matches[(matches["team1"] == team) | (matches["team2"] == team)].copy()
    played["opponent"] = np.where(played["team1"] == team, played["team2"], played["team1"])
    return played


def team_record(matches: pd.DataFrame, team: str) -> dict[str, Any]:
    """Overall win/loss record for one team over the given (already filtered) matches.

    Returns
    -------
    dict
        matches, wins, losses, no_results, win_pct (None if no decided
        matches), seasons_played.
    """
    played = team_matches(matches, team)
    if played.empty:
        return {
            "matches": 0, "wins": 0, "losses": 0, "no_results": 0,
            "win_pct": None, "seasons_played": 0,
        }

    no_result_mask = _is_no_result(played)
    no_results = int(no_result_mask.sum())
    wins = int((played["winner"] == team).sum())
    decided = len(played) - no_results
    losses = decided - wins
    seasons_played = int(played["season"].nunique()) if "season" in played.columns else 0

    return {
        "matches": len(played),
        "wins": wins,
        "losses": losses,
        "no_results": no_results,
        "win_pct": _safe_div(wins * 100, decided),
        "seasons_played": seasons_played,
    }


def team_season_record(matches: pd.DataFrame, team: str) -> pd.DataFrame:
    """Matches/wins/win_pct per season for one team."""
    played = team_matches(matches, team)
    if played.empty or "season" not in played.columns:
        return pd.DataFrame(columns=["season", "matches", "wins", "no_results", "win_pct"])

    no_result_mask = _is_no_result(played)
    grouped = (
        played.assign(_no_result=no_result_mask, _win=played["winner"] == team)
        .groupby("season", as_index=False)
        .agg(matches=("match_id", "count"), wins=("_win", "sum"), no_results=("_no_result", "sum"))
    )
    grouped["decided"] = grouped["matches"] - grouped["no_results"]
    grouped["win_pct"] = grouped.apply(lambda r: _safe_div(r["wins"] * 100, r["decided"]), axis=1)
    grouped["season"] = grouped["season"].astype(int)
    return grouped.sort_values("season").drop(columns=["decided"]).reset_index(drop=True)


def team_toss_impact(matches: pd.DataFrame, team: str) -> dict[str, Any]:
    """How often winning vs losing the toss correlated with match wins."""
    played = team_matches(matches, team)
    if played.empty or "toss_winner" not in played.columns:
        return {"toss_won_matches": 0, "toss_won_wins": 0, "toss_lost_matches": 0, "toss_lost_wins": 0}

    toss_won = played[played["toss_winner"] == team]
    toss_lost = played[played["toss_winner"] != team]
    return {
        "toss_won_matches": len(toss_won),
        "toss_won_wins": int((toss_won["winner"] == team).sum()),
        "toss_lost_matches": len(toss_lost),
        "toss_lost_wins": int((toss_lost["winner"] == team).sum()),
    }


def head_to_head(matches: pd.DataFrame, team: str) -> pd.DataFrame:
    """Per-opponent record for one team, sorted by win % descending."""
    played = team_matches(matches, team)
    if played.empty:
        return pd.DataFrame(columns=["opponent", "matches", "wins", "losses", "no_results", "win_pct"])

    no_result_mask = _is_no_result(played)
    grouped = (
        played.assign(_no_result=no_result_mask, _win=played["winner"] == team)
        .groupby("opponent", as_index=False)
        .agg(matches=("match_id", "count"), wins=("_win", "sum"), no_results=("_no_result", "sum"))
    )
    grouped["decided"] = grouped["matches"] - grouped["no_results"]
    grouped["losses"] = grouped["decided"] - grouped["wins"]
    grouped["win_pct"] = grouped.apply(lambda r: _safe_div(r["wins"] * 100, r["decided"]), axis=1)
    return (
        grouped.drop(columns=["decided"])
        .sort_values("win_pct", ascending=False, na_position="last")
        .reset_index(drop=True)
    )


def team_batting_by_season(deliveries: pd.DataFrame, matches: pd.DataFrame, team: str) -> pd.DataFrame:
    """Runs and strike rate for one team's batting innings, by season."""
    bat = deliveries[deliveries["batting_team"] == team]
    if bat.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "runs", "balls", "strike_rate"])

    merged = bat.merge(matches[["match_id", "season"]], on="match_id", how="left").dropna(subset=["season"])
    grouped = merged.groupby("season", as_index=False).agg(
        runs=("batter_runs", "sum"), balls=("is_legal_delivery", "sum"),
    )
    grouped["strike_rate"] = grouped.apply(lambda r: _safe_div(r["runs"] * 100, r["balls"]), axis=1)
    grouped["season"] = grouped["season"].astype(int)
    return grouped.sort_values("season").reset_index(drop=True)


def team_bowling_by_season(deliveries: pd.DataFrame, matches: pd.DataFrame, team: str) -> pd.DataFrame:
    """Wickets and economy for one team's bowling innings, by season."""
    from src.analytics.player_analytics import bowler_wickets_mask

    bowl = deliveries[deliveries["bowling_team"] == team]
    if bowl.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "wickets", "balls", "economy"])

    bowl = bowl.assign(
        _wicket=bowler_wickets_mask(bowl).astype(int),
        _runs_conceded=bowl["total_runs"] - bowl["byes"] - bowl["legbyes"],
    )
    merged = bowl.merge(matches[["match_id", "season"]], on="match_id", how="left").dropna(subset=["season"])
    grouped = merged.groupby("season", as_index=False).agg(
        wickets=("_wicket", "sum"), balls=("is_legal_delivery", "sum"),
        runs_conceded=("_runs_conceded", "sum"),
    )
    grouped["economy"] = grouped.apply(lambda r: _safe_div(r["runs_conceded"] * 6, r["balls"]), axis=1)
    grouped["season"] = grouped["season"].astype(int)
    return grouped.sort_values("season").reset_index(drop=True)


def team_match_log(matches: pd.DataFrame, team: str, limit: int = 20) -> pd.DataFrame:
    """Most recent matches for one team, with a Result column (Won/Lost/No Result)."""
    played = team_matches(matches, team)
    if played.empty:
        return pd.DataFrame(
            columns=["date", "opponent", "venue", "result_label", "result_margin",
                     "toss_winner", "toss_decision", "player_of_match"]
        )

    no_result_mask = _is_no_result(played)
    result_label = np.where(no_result_mask, "No Result", np.where(played["winner"] == team, "Won", "Lost"))
    played = played.assign(result_label=result_label)

    sort_col = "date" if "date" in played.columns else "match_id"
    played = played.sort_values(sort_col, ascending=False)

    cols = [c for c in ("date", "opponent", "venue", "result_label", "result_margin",
                         "toss_winner", "toss_decision", "player_of_match") if c in played.columns]
    return played[cols].head(limit).reset_index(drop=True)
