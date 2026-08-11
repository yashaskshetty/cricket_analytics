"""On-demand venue analytics for the CPIS dashboard.

Mirrors src/analytics/player_analytics.py: pure functions over an
already-loaded (and possibly already filtered) matches/deliveries
DataFrame, with no Streamlit dependency.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

PHASE_ORDER = ["Powerplay", "Middle Overs", "Death Overs"]


def _safe_div(numerator: float, denominator: float, ndigits: int = 2) -> float | None:
    if denominator in (0, None) or pd.isna(denominator):
        return None
    if numerator is None or pd.isna(numerator):
        return None
    return round(float(numerator) / float(denominator), ndigits)


def venue_innings_totals(deliveries: pd.DataFrame) -> pd.DataFrame:
    """One row per (match_id, inning) with the total runs scored in that innings."""
    if deliveries.empty or "inning" not in deliveries.columns:
        return pd.DataFrame(columns=["match_id", "inning", "total_runs"])
    return (
        deliveries.groupby(["match_id", "inning"], as_index=False)["total_runs"]
        .sum()
    )


def venue_summary(matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, Any]:
    """Scoring and toss-decision summary for one venue's already-filtered matches/deliveries.

    Returns
    -------
    dict
        matches_played, average_score, highest_score, lowest_score,
        dot_ball_pct, boundary_pct, bat_first_wins, chase_wins,
        bat_first_win_pct, chase_win_pct. Undefined ratios are None.
    """
    matches_played = int(matches["match_id"].nunique()) if "match_id" in matches.columns else len(matches)

    innings_totals = venue_innings_totals(deliveries)
    average_score = None
    highest_score = None
    lowest_score = None
    if not innings_totals.empty:
        average_score = round(float(innings_totals["total_runs"].mean()), 2)
        highest_score = int(innings_totals["total_runs"].max())
        lowest_score = int(innings_totals["total_runs"].min())

    dot_ball_pct = None
    boundary_pct = None
    if not deliveries.empty and "is_legal_delivery" in deliveries.columns:
        balls = int(deliveries["is_legal_delivery"].sum())
        dot_balls = int((deliveries["is_dot_ball"] == 1).sum())
        boundaries = int((deliveries["is_four"] == 1).sum() + (deliveries["is_six"] == 1).sum())
        dot_ball_pct = _safe_div(dot_balls * 100, balls)
        boundary_pct = _safe_div(boundaries * 100, balls)

    bat_first_wins = 0
    chase_wins = 0
    if {"win_by_runs", "win_by_wickets"}.issubset(matches.columns):
        bat_first_wins = int((matches["win_by_runs"] > 0).sum())
        chase_wins = int((matches["win_by_wickets"] > 0).sum())
    total_decided = bat_first_wins + chase_wins

    return {
        "matches_played": matches_played,
        "average_score": average_score,
        "highest_score": highest_score,
        "lowest_score": lowest_score,
        "dot_ball_pct": dot_ball_pct,
        "boundary_pct": boundary_pct,
        "bat_first_wins": bat_first_wins,
        "chase_wins": chase_wins,
        "bat_first_win_pct": _safe_div(bat_first_wins * 100, total_decided),
        "chase_win_pct": _safe_div(chase_wins * 100, total_decided),
    }


def venue_season_distribution(matches: pd.DataFrame) -> pd.DataFrame:
    """Matches played per season at this venue (already filtered to one venue)."""
    if matches.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "matches"])
    counts = matches["season"].value_counts().reset_index()
    counts.columns = ["season", "matches"]
    counts["season"] = counts["season"].astype(int)
    return counts.sort_values("season").reset_index(drop=True)


def venue_phase_economy(deliveries: pd.DataFrame) -> pd.DataFrame:
    """League run rate by match phase at this venue (already filtered to one venue)."""
    if deliveries.empty or "phase" not in deliveries.columns:
        return pd.DataFrame(columns=["phase", "runs", "balls", "economy"])

    grouped = (
        deliveries.dropna(subset=["phase"])
        .groupby("phase", as_index=False)
        .agg(runs=("total_runs", "sum"), balls=("is_legal_delivery", "sum"))
    )
    grouped = grouped[grouped["balls"] > 0]
    grouped["economy"] = grouped.apply(lambda r: _safe_div(r["runs"] * 6, r["balls"]), axis=1)
    grouped["phase"] = pd.Categorical(grouped["phase"], categories=PHASE_ORDER, ordered=True)
    return grouped.sort_values("phase").reset_index(drop=True)


def venue_match_log(matches: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    """Most recent matches at this venue (already filtered to one venue)."""
    if matches.empty:
        return pd.DataFrame(
            columns=["date", "team1", "team2", "toss_decision", "winner", "result_margin", "player_of_match"]
        )
    sort_col = "date" if "date" in matches.columns else "match_id"
    ordered = matches.sort_values(sort_col, ascending=False)
    cols = [c for c in ("date", "team1", "team2", "toss_decision", "winner",
                         "result_margin", "player_of_match") if c in ordered.columns]
    return ordered[cols].head(limit).reset_index(drop=True)
