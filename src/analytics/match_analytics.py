"""On-demand single-match analytics for the CPIS Match Explorer page.

Only the correctness-sensitive scorecard math lives here (innings
score/run-rate); chart-shaping (worm/Manhattan grouping) stays in the
page since it's presentation, not a cricket statistic someone could get
wrong in a way that matters beyond how a chart looks.
"""

from __future__ import annotations

from typing import Any

import pandas as pd


def innings_summary(innings_deliveries: pd.DataFrame, team_name: str) -> dict[str, Any]:
    """Score, wickets, and run rate for one team's innings in one match.

    Wickets counts every dismissal (including run-outs) since this is the
    team's total wickets lost, not a bowler-credited wicket count.
    """
    if innings_deliveries.empty:
        return {"team": team_name, "runs": 0, "wickets": 0, "run_rate": None}

    runs = int(innings_deliveries["total_runs"].sum())
    wickets = int(innings_deliveries["is_wicket"].sum()) if "is_wicket" in innings_deliveries.columns else 0
    legal_balls = (
        int((innings_deliveries["is_legal_delivery"] == 1).sum())
        if "is_legal_delivery" in innings_deliveries.columns
        else len(innings_deliveries)
    )
    run_rate = round(runs * 6 / legal_balls, 2) if legal_balls > 0 else None

    return {"team": team_name, "runs": runs, "wickets": wickets, "run_rate": run_rate}


def batting_performances(match_deliveries: pd.DataFrame) -> pd.DataFrame:
    """Per-batter runs/balls/fours/sixes/strike-rate for every innings in one match."""
    if match_deliveries.empty:
        return pd.DataFrame(columns=["inning", "batter", "runs", "balls", "fours", "sixes", "strike_rate"])

    grouped = match_deliveries.groupby(["inning", "batter"], as_index=False).agg(
        runs=("batter_runs", "sum"),
        balls=("is_legal_delivery", "sum"),
        fours=("is_four", "sum"),
        sixes=("is_six", "sum"),
    )
    grouped["strike_rate"] = (grouped["runs"] / grouped["balls"] * 100).where(grouped["balls"] > 0).round(1)
    return grouped


def bowling_performances(match_deliveries: pd.DataFrame) -> pd.DataFrame:
    """Per-bowler wickets/runs-conceded/economy for every innings in one match.

    Wickets here counts every dismissal credited to the delivery's
    bowler field as recorded (run-outs are rare edge cases in a single
    match view and are left in, consistent with the raw is_wicket flag;
    see player_analytics.bowler_wickets_mask for the career-stats
    convention that excludes them).
    """
    if match_deliveries.empty:
        return pd.DataFrame(columns=["inning", "bowler", "wickets", "runs_conceded", "balls", "overs", "economy"])

    grouped = match_deliveries.groupby(["inning", "bowler"], as_index=False).agg(
        wickets=("is_wicket", "sum"),
        runs_conceded=("total_runs", "sum"),
        balls=("is_legal_delivery", "sum"),
    )
    grouped["overs"] = (grouped["balls"] // 6) + (grouped["balls"] % 6) / 10
    grouped["economy"] = (grouped["runs_conceded"] / (grouped["balls"] / 6)).where(grouped["balls"] > 0).round(2)
    return grouped
