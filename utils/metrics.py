"""League-wide dashboard metrics for the CPIS Home page.

Ratios and averages with an undefined denominator (e.g. no deliveries
loaded, or a filtered slice with zero legal balls) return None -- never a
fabricated placeholder number -- so the UI layer can render "N/A" instead
of silently showing fake data. Counting metrics (matches, deliveries,
teams, venues) return 0 when the true count is genuinely zero; that is a
real value, not a missing one.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.analytics.player_analytics import batting_leaderboard, bowling_leaderboard


def _safe_div(numerator: Any, denominator: Any, ndigits: int = 2) -> float | None:
    if denominator in (0, None) or pd.isna(denominator):
        return None
    if numerator is None or pd.isna(numerator):
        return None
    return round(float(numerator) / float(denominator), ndigits)


def _clean(value: Any, ndigits: int = 2) -> float | None:
    if value is None or pd.isna(value):
        return None
    return round(float(value), ndigits)


def dashboard_metrics(matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, int]:
    """
    Computes the primary dashboard KPI metrics.

    Parameters
    ----------
    matches : pandas.DataFrame
        Match-level dataset.

    deliveries : pandas.DataFrame
        Ball-by-ball dataset.

    Returns
    -------
    dict
        Dictionary containing dashboard KPI values.
    """

    player_col = "batter" if "batter" in deliveries.columns else ("batsman" if "batsman" in deliveries.columns else None)
    players_count = deliveries[player_col].nunique() if player_col else 0

    return {
        "matches": matches["match_id"].nunique() if "match_id" in matches.columns else len(matches),
        "deliveries": len(deliveries),
        "players": players_count,
        "teams": len(
            pd.unique(
                pd.concat(
                    [matches["team1"], matches["team2"]],
                    ignore_index=True
                )
            )
        ) if "team1" in matches.columns and "team2" in matches.columns else 0,
        "venues": matches["venue"].nunique() if "venue" in matches.columns else 0,
    }


def league_records(matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, Any]:
    """
    Computes key league records for the dashboard.

    Parameters
    ----------
    matches : pandas.DataFrame
        Match-level dataset.

    deliveries : pandas.DataFrame
        Ball-by-ball dataset.

    Returns
    -------
    dict
        Dictionary containing league records. Any record that cannot be
        computed from the current data (e.g. no matches under the active
        filters) is None, not a fabricated placeholder.
    """

    highest_scoring_season = None
    has_required_columns = (
        not deliveries.empty
        and {"match_id", "total_runs"}.issubset(deliveries.columns)
        and "match_id" in matches.columns
        and "season" in matches.columns
    )
    if has_required_columns:
        season_runs = (
            deliveries.groupby("match_id")["total_runs"]
            .sum()
            .reset_index()
            .merge(matches[["match_id", "season"]], on="match_id", how="left")
        )
        season_totals = season_runs.dropna(subset=["season"]).groupby("season")["total_runs"].sum()
        if not season_totals.empty:
            highest_scoring_season = season_totals.idxmax()

    best_team = None
    if "winner" in matches.columns and matches["winner"].notna().any():
        best_team = matches["winner"].value_counts().idxmax()

    most_used_venue = None
    if "venue" in matches.columns and matches["venue"].notna().any():
        most_used_venue = matches["venue"].value_counts().idxmax()

    return {
        "highest_scoring_season": highest_scoring_season,
        "best_team": best_team,
        "most_used_venue": most_used_venue,
    }


def league_statistics(matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, float | None]:
    """
    Computes league-wide statistical metrics.

    Parameters
    ----------
    matches : pandas.DataFrame
        Match-level dataset.

    deliveries : pandas.DataFrame
        Ball-by-ball dataset.

    Returns
    -------
    dict
        Dictionary containing league statistics. Every value is None when
        it cannot be computed from the current data -- never a fabricated
        placeholder number.
    """

    required = {"inning", "match_id", "total_runs", "is_wicket", "is_legal_delivery"}
    if deliveries.empty or not required.issubset(deliveries.columns):
        return {
            "first_innings_avg": None,
            "second_innings_avg": None,
            "average_runs_per_match": None,
            "average_wickets_per_match": None,
            "average_run_rate": None,
        }

    first_innings_avg = (
        deliveries[deliveries["inning"] == 1].groupby("match_id")["total_runs"].sum().mean()
    )
    second_innings_avg = (
        deliveries[deliveries["inning"] == 2].groupby("match_id")["total_runs"].sum().mean()
    )
    average_runs_per_match = deliveries.groupby("match_id")["total_runs"].sum().mean()
    average_wickets_per_match = deliveries.groupby("match_id")["is_wicket"].sum().mean()

    total_runs = deliveries["total_runs"].sum()
    legal_balls = deliveries["is_legal_delivery"].sum()
    average_run_rate = _safe_div(total_runs * 6, legal_balls)

    return {
        "first_innings_avg": _clean(first_innings_avg),
        "second_innings_avg": _clean(second_innings_avg),
        "average_runs_per_match": _clean(average_runs_per_match),
        "average_wickets_per_match": _clean(average_wickets_per_match),
        "average_run_rate": average_run_rate,
    }


def batting_records(deliveries: pd.DataFrame, min_balls: int = 200) -> dict[str, Any]:
    """
    Computes league-wide batting records from the ball-by-ball dataset.

    Delegates aggregation to src.analytics.player_analytics.batting_leaderboard
    to avoid re-implementing batting statistics in a second place. Rate-based
    records (best strike rate) are qualified by ``min_balls`` so a player
    who faced a handful of balls can't top the leaderboard by chance.

    Returns
    -------
    dict
        top_run_scorer, most_fours, most_sixes, best_strike_rate (all None
        when there is no data), and the full batting_summary DataFrame.
    """
    if deliveries.empty:
        return {
            "top_run_scorer": None,
            "most_fours": None,
            "most_sixes": None,
            "best_strike_rate": None,
            "batting_summary": pd.DataFrame(),
        }

    all_batters = batting_leaderboard(deliveries, min_balls=0)
    qualified = batting_leaderboard(deliveries, min_balls=min_balls)

    def _leader(df: pd.DataFrame, column: str) -> str | None:
        if df.empty or df[column].isna().all():
            return None
        return df.loc[df[column].idxmax(), "player"]

    best_strike_rate = None
    if not qualified.empty and qualified["strike_rate"].notna().any():
        best_strike_rate = qualified.sort_values("strike_rate", ascending=False).iloc[0]["player"]

    return {
        "top_run_scorer": _leader(all_batters, "runs"),
        "most_fours": _leader(all_batters, "fours"),
        "most_sixes": _leader(all_batters, "sixes"),
        "best_strike_rate": best_strike_rate,
        "batting_summary": all_batters,
    }


def bowling_records(deliveries: pd.DataFrame, min_overs: int = 20) -> dict[str, Any]:
    """
    Computes league-wide bowling records from the ball-by-ball dataset.

    Delegates aggregation to src.analytics.player_analytics.bowling_leaderboard.
    Economy is qualified by ``min_overs`` so a bowler with a handful of
    deliveries can't top the leaderboard by chance.

    Returns
    -------
    dict
        most_wickets, best_economy (None when there is no data), and the
        full bowling_summary DataFrame.
    """
    if deliveries.empty:
        return {
            "most_wickets": None,
            "best_economy": None,
            "bowling_summary": pd.DataFrame(),
        }

    all_bowlers = bowling_leaderboard(deliveries, min_balls=0)
    qualified = bowling_leaderboard(deliveries, min_balls=min_overs * 6)

    most_wickets = None
    if not all_bowlers.empty and all_bowlers["wickets"].notna().any():
        most_wickets = all_bowlers.loc[all_bowlers["wickets"].idxmax(), "player"]

    best_economy = None
    if not qualified.empty and qualified["economy"].notna().any():
        best_economy = qualified.sort_values("economy").iloc[0]["player"]

    return {
        "most_wickets": most_wickets,
        "best_economy": best_economy,
        "bowling_summary": all_bowlers,
    }
