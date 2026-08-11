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


def fall_of_wickets(innings_deliveries: pd.DataFrame) -> pd.DataFrame:
    """One row per wicket lost in an innings, in chronological order.

    Standard cricket "FoW" notation: the team score at the moment of
    dismissal and the over.ball it fell on (both 1-indexed for display,
    matching the over_display convention used elsewhere in this project).
    """
    columns = ["wicket_number", "score", "over_ball", "player_out", "dismissal_kind"]
    if innings_deliveries.empty or "is_wicket" not in innings_deliveries.columns:
        return pd.DataFrame(columns=columns)

    ordered = innings_deliveries.sort_values(["over", "ball"]).reset_index(drop=True)
    ordered["cumulative_runs"] = ordered["total_runs"].cumsum()

    fallen = ordered[ordered["is_wicket"] == 1].copy()
    if fallen.empty:
        return pd.DataFrame(columns=columns)

    fallen["wicket_number"] = range(1, len(fallen) + 1)
    fallen["score"] = fallen["cumulative_runs"].astype(int)
    fallen["over_ball"] = (fallen["over"] + 1).astype(str) + "." + fallen["ball"].astype(str)

    return fallen[columns].reset_index(drop=True)


def partnership_breakdown(innings_deliveries: pd.DataFrame) -> pd.DataFrame:
    """Runs added by each successive pair of batters in an innings.

    A new partnership begins at the start of the innings and immediately
    after every wicket; it's identified by the batter/non_striker pair
    on the first ball of that stretch. Requires a populated non_striker
    column (present in the processed Cricsheet data); returns an empty
    frame rather than a misleading result if it's missing.
    """
    columns = ["partnership_number", "batters", "runs", "balls"]
    if innings_deliveries.empty or "non_striker" not in innings_deliveries.columns:
        return pd.DataFrame(columns=columns)
    if innings_deliveries["non_striker"].isna().all():
        return pd.DataFrame(columns=columns)

    ordered = innings_deliveries.sort_values(["over", "ball"]).reset_index(drop=True)
    previous_ball_was_wicket = ordered["is_wicket"].shift(1, fill_value=0)
    ordered["partnership_id"] = previous_ball_was_wicket.cumsum().astype(int)

    grouped = ordered.groupby("partnership_id", as_index=False).agg(
        runs=("total_runs", "sum"),
        balls=("is_legal_delivery", "sum"),
        batter=("batter", "first"),
        non_striker=("non_striker", "first"),
    )
    grouped["partnership_number"] = range(1, len(grouped) + 1)
    grouped["batters"] = grouped["batter"].astype(str) + " & " + grouped["non_striker"].astype(str)

    return grouped[columns]


def run_rate_progression(innings_deliveries: pd.DataFrame) -> pd.DataFrame:
    """Cumulative run rate after each over of an innings.

    Uses cumulative legal balls (not a flat /6 per over), consistent
    with how run rate/economy is computed everywhere else in this
    project -- an over with wides/no-balls doesn't inflate the ball count.
    """
    columns = ["over_number", "cumulative_runs", "run_rate"]
    if innings_deliveries.empty:
        return pd.DataFrame(columns=columns)

    per_over = (
        innings_deliveries.groupby("over", as_index=False)
        .agg(runs=("total_runs", "sum"), legal_balls=("is_legal_delivery", "sum"))
        .sort_values("over")
    )
    per_over["cumulative_runs"] = per_over["runs"].cumsum()
    per_over["cumulative_balls"] = per_over["legal_balls"].cumsum()
    per_over["over_number"] = per_over["over"] + 1
    per_over["run_rate"] = per_over.apply(
        lambda r: round(r["cumulative_runs"] * 6 / r["cumulative_balls"], 2) if r["cumulative_balls"] > 0 else None,
        axis=1,
    )
    return per_over[columns].reset_index(drop=True)
