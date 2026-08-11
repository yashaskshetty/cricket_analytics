"""On-demand player analytics for the CPIS dashboard.

Unlike the batch pipelines in src/analytics/{batting,bowling}/ (which
pre-aggregate career-long stats to CSV), every function here operates
directly on an already-loaded (and possibly already filtered, e.g. by
season/venue/opponent) deliveries/matches DataFrame. This lets dashboard
pages recompute a player's stats live under whatever filters the user has
selected, without re-reading CSVs or duplicating cricket-statistics logic
inside Streamlit page files.

Cricket-correctness conventions used throughout this module:
  - "balls" always means legal deliveries (is_legal_delivery == 1); wides
    and no-balls are not credited as balls faced/bowled.
  - Run-outs and retirements are never credited to the bowler: they are
    excluded from bowling wickets, bowling average, and bowling strike rate.
  - A ratio with an undefined denominator (e.g. batting average for a
    player never dismissed, or any rate with zero balls) returns None
    rather than 0 or a fabricated placeholder. Callers should render None
    as "N/A" -- never silently show a fake number.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

PHASE_ORDER = ["Powerplay", "Middle Overs", "Death Overs"]

# Dismissal kinds that cricket convention does not credit to the bowler.
NON_BOWLER_DISMISSALS = {
    "run out",
    "retired hurt",
    "retired not out",
    "retired out",
    "obstructing the field",
    "timed out",
}


def _safe_div(numerator: float, denominator: float, ndigits: int = 2) -> float | None:
    """Divide, returning None (not 0 or NaN) when the result is undefined."""
    if denominator in (0, None) or pd.isna(denominator):
        return None
    if numerator is None or pd.isna(numerator):
        return None
    return round(float(numerator) / float(denominator), ndigits)


def bowler_wickets_mask(deliveries: pd.DataFrame) -> pd.Series:
    """True where a delivery produced a wicket creditable to the bowler."""
    if deliveries.empty:
        return pd.Series(dtype=bool)
    dismissal = deliveries["dismissal_kind"].astype("string").str.lower()
    return (deliveries["is_wicket"] == 1) & (~dismissal.isin(NON_BOWLER_DISMISSALS))


def batting_summary(deliveries: pd.DataFrame, player: str) -> dict[str, Any]:
    """Career (or filtered-scope) batting summary for a single player.

    Parameters
    ----------
    deliveries : pd.DataFrame
        Ball-by-ball data, already filtered to the desired scope
        (season / venue / opponent / phase) by the caller.
    player : str
        Batter name as it appears in the ``batter`` column.

    Returns
    -------
    dict
        matches, innings, runs, balls, dismissals, not_outs, average,
        strike_rate, highest_score, highest_score_not_out, fours, sixes,
        fifties, hundreds, dot_balls, dot_ball_pct, boundary_pct,
        balls_per_boundary. Rate stats are None when undefined.
    """
    bat = deliveries[deliveries["batter"] == player]

    if bat.empty:
        return {
            "matches": 0, "innings": 0, "runs": 0, "balls": 0,
            "dismissals": 0, "not_outs": 0, "average": None,
            "strike_rate": None, "highest_score": 0,
            "highest_score_not_out": False, "fours": 0, "sixes": 0,
            "fifties": 0, "hundreds": 0, "dot_balls": 0,
            "dot_ball_pct": None, "boundary_pct": None,
            "balls_per_boundary": None,
        }

    matches = int(bat["match_id"].nunique())
    runs = int(bat["batter_runs"].sum())
    balls = int(bat["is_legal_delivery"].sum())
    fours = int(bat["is_four"].sum())
    sixes = int(bat["is_six"].sum())
    dot_balls = int((bat["is_dot_ball"] == 1).sum())

    # Dismissals are counted from player_out directly (not restricted to
    # deliveries where this player was the one facing the ball), because a
    # run-out at the non-striker's end still ends the innings and must
    # count against the batting average even though `batter` on that row
    # is the other batter on strike.
    dismissals = int((deliveries["player_out"] == player).sum())

    innings_key = ["match_id", "inning"] if "inning" in bat.columns else ["match_id"]
    dismissed_innings = (
        deliveries.loc[deliveries["player_out"] == player, innings_key]
        .drop_duplicates()
        .assign(dismissed=True)
    )
    per_innings = (
        bat.groupby(innings_key, as_index=False)
        .agg(runs=("batter_runs", "sum"))
        .merge(dismissed_innings, on=innings_key, how="left")
    )
    per_innings["dismissed"] = per_innings["dismissed"].fillna(False)
    innings = int(len(per_innings))
    not_outs = innings - int(per_innings["dismissed"].sum())

    fifties = int(((per_innings["runs"] >= 50) & (per_innings["runs"] < 100)).sum())
    hundreds = int((per_innings["runs"] >= 100).sum())

    highest_score = 0
    highest_score_not_out = False
    if not per_innings.empty:
        top = per_innings.loc[per_innings["runs"].idxmax()]
        highest_score = int(top["runs"])
        highest_score_not_out = not bool(top["dismissed"])

    boundary_runs = fours * 4 + sixes * 6

    return {
        "matches": matches,
        "innings": innings,
        "runs": runs,
        "balls": balls,
        "dismissals": dismissals,
        "not_outs": not_outs,
        "average": _safe_div(runs, dismissals),
        "strike_rate": _safe_div(runs * 100, balls),
        "highest_score": highest_score,
        "highest_score_not_out": highest_score_not_out,
        "fours": fours,
        "sixes": sixes,
        "fifties": fifties,
        "hundreds": hundreds,
        "dot_balls": dot_balls,
        "dot_ball_pct": _safe_div(dot_balls * 100, balls),
        "boundary_pct": _safe_div((fours + sixes) * 100, balls),
        "balls_per_boundary": _safe_div(balls, fours + sixes),
        "boundary_runs": boundary_runs,
        "boundary_run_pct": _safe_div(boundary_runs * 100, runs),
    }


def bowling_summary(deliveries: pd.DataFrame, player: str) -> dict[str, Any]:
    """Career (or filtered-scope) bowling summary for a single player.

    Run-outs and retirements are excluded from wickets/average/strike rate
    per standard cricket convention (see NON_BOWLER_DISMISSALS).

    Returns
    -------
    dict
        matches, innings, balls, overs, runs_conceded, wickets, economy,
        bowling_average, bowling_strike_rate, dot_balls, dot_ball_pct,
        best_figures (e.g. "3/24"), best_figures_wickets/runs.
    """
    bowl = deliveries[deliveries["bowler"] == player]

    if bowl.empty:
        return {
            "matches": 0, "innings": 0, "balls": 0, "overs": 0.0,
            "runs_conceded": 0, "wickets": 0, "economy": None,
            "bowling_average": None, "bowling_strike_rate": None,
            "dot_balls": 0, "dot_ball_pct": None,
            "best_figures": "N/A", "best_figures_wickets": 0,
            "best_figures_runs": 0,
        }

    matches = int(bowl["match_id"].nunique())
    balls = int(bowl["is_legal_delivery"].sum())
    runs_conceded = int((bowl["total_runs"] - bowl["byes"] - bowl["legbyes"]).sum())
    wicket_mask = bowler_wickets_mask(bowl)
    wickets = int(wicket_mask.sum())
    dot_balls = int(((bowl["is_dot_ball"] == 1) & (bowl["is_legal_delivery"] == 1)).sum())

    innings_key = ["match_id", "inning"] if "inning" in bowl.columns else ["match_id"]
    bowl = bowl.assign(_bowler_wicket=wicket_mask.astype(int))
    per_innings = (
        bowl.groupby(innings_key, as_index=False)
        .agg(
            wickets=("_bowler_wicket", "sum"),
            runs=("total_runs", "sum"),
            byes=("byes", "sum"),
            legbyes=("legbyes", "sum"),
        )
    )
    per_innings["runs_conceded"] = (
        per_innings["runs"] - per_innings["byes"] - per_innings["legbyes"]
    )
    innings = int(len(per_innings))

    best_figures_wickets = 0
    best_figures_runs = 0
    best_figures = "N/A"
    if not per_innings.empty:
        ranked = per_innings.sort_values(
            ["wickets", "runs_conceded"], ascending=[False, True]
        )
        best = ranked.iloc[0]
        best_figures_wickets = int(best["wickets"])
        best_figures_runs = int(best["runs_conceded"])
        best_figures = f"{best_figures_wickets}/{best_figures_runs}"

    return {
        "matches": matches,
        "innings": innings,
        "balls": balls,
        "overs": round(balls / 6, 1),
        "runs_conceded": runs_conceded,
        "wickets": wickets,
        "economy": _safe_div(runs_conceded * 6, balls),
        "bowling_average": _safe_div(runs_conceded, wickets),
        "bowling_strike_rate": _safe_div(balls, wickets),
        "dot_balls": dot_balls,
        "dot_ball_pct": _safe_div(dot_balls * 100, balls),
        "best_figures": best_figures,
        "best_figures_wickets": best_figures_wickets,
        "best_figures_runs": best_figures_runs,
    }


def classify_role(batting: dict[str, Any], bowling: dict[str, Any]) -> str:
    """Classify a player as Batter, Bowler, or All-Rounder from their summaries.

    Heuristic (not an official cricket classification): a player who has
    both a meaningful batting sample (>= 300 runs) and a meaningful bowling
    sample (>= 15 wickets) in the current scope is an All-Rounder; otherwise
    whichever discipline has more scaled contribution wins.
    """
    runs = batting.get("runs", 0)
    wickets = bowling.get("wickets", 0)

    if runs >= 300 and wickets >= 15:
        return "All-Rounder"
    if wickets > 0 and wickets > runs / 15:
        return "Bowler"
    if runs > 0 or wickets > 0:
        return "Batter"
    return "Unclassified"


def composite_index(batting: dict[str, Any], bowling: dict[str, Any]) -> dict[str, Any]:
    """A custom, transparently-computed impact index -- NOT an official statistic.

    Formula (documented so it can be shown to users, not hidden):
        impact  = 0.1 * runs + 2 * sixes + 12 * wickets + 0.5 * bowling_dot_balls
        consistency = min(100, 1.2 * batting_average + 0.3 * strike_rate)

    consistency is only meaningful once a player has faced enough balls to
    have a defined batting average; returns None otherwise.
    """
    runs = batting.get("runs", 0) or 0
    sixes = batting.get("sixes", 0) or 0
    wickets = bowling.get("wickets", 0) or 0
    bowling_dots = bowling.get("dot_balls", 0) or 0

    impact_score = round(0.1 * runs + 2 * sixes + 12 * wickets + 0.5 * bowling_dots, 1)

    average = batting.get("average")
    strike_rate = batting.get("strike_rate")
    consistency_score = None
    if average is not None and strike_rate is not None:
        consistency_score = round(min(100, 1.2 * average + 0.3 * strike_rate), 1)

    return {"impact_score": impact_score, "consistency_score": consistency_score}


def player_profile(
    deliveries: pd.DataFrame,
    player: str,
) -> dict[str, Any]:
    """Compose batting + bowling summaries, role, and composite index for one player."""
    batting = batting_summary(deliveries, player)
    bowling = bowling_summary(deliveries, player)
    role = classify_role(batting, bowling)
    index = composite_index(batting, bowling)

    primary_team = None
    bat_rows = deliveries.loc[deliveries["batter"] == player, "batting_team"]
    bowl_rows = deliveries.loc[deliveries["bowler"] == player, "bowling_team"]
    if not bat_rows.empty:
        primary_team = bat_rows.mode().iat[0]
    elif not bowl_rows.empty:
        primary_team = bowl_rows.mode().iat[0]

    return {
        "player": player,
        "role": role,
        "primary_team": primary_team,
        "matches": max(batting["matches"], bowling["matches"]),
        "batting": batting,
        "bowling": bowling,
        **index,
    }


def batting_phase_split(deliveries: pd.DataFrame, player: str) -> pd.DataFrame:
    """Runs/strike-rate/average by match phase for one batter.

    Returns a DataFrame with one row per phase present in the data,
    ordered Powerplay -> Middle Overs -> Death Overs.
    """
    bat = deliveries[(deliveries["batter"] == player) & deliveries["phase"].notna()]
    if bat.empty:
        return pd.DataFrame(
            columns=["phase", "runs", "balls", "dismissals", "average",
                     "strike_rate", "fours", "sixes", "dot_ball_pct"]
        )

    # Dismissals use player_out over the full deliveries frame (not `bat`)
    # so a non-striker run-out is attributed to the phase it happened in
    # even though this player wasn't the one facing that ball.
    dismissals_by_phase = (
        deliveries.loc[
            (deliveries["player_out"] == player) & deliveries["phase"].notna(),
            "phase",
        ]
        .value_counts()
        .rename("dismissals")
    )

    grouped = (
        bat.groupby("phase")
        .agg(
            runs=("batter_runs", "sum"),
            balls=("is_legal_delivery", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot_ball", "sum"),
        )
        .join(dismissals_by_phase, how="left")
        .reset_index()
    )
    grouped["dismissals"] = grouped["dismissals"].fillna(0).astype(int)
    grouped["average"] = grouped.apply(
        lambda r: _safe_div(r["runs"], r["dismissals"]), axis=1
    )
    grouped["strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["runs"] * 100, r["balls"]), axis=1
    )
    grouped["dot_ball_pct"] = grouped.apply(
        lambda r: _safe_div(r["dot_balls"] * 100, r["balls"]), axis=1
    )
    grouped["phase"] = pd.Categorical(grouped["phase"], categories=PHASE_ORDER, ordered=True)
    return grouped.sort_values("phase").reset_index(drop=True)


def bowling_phase_split(deliveries: pd.DataFrame, player: str) -> pd.DataFrame:
    """Wickets/economy/strike-rate by match phase for one bowler."""
    bowl = deliveries[(deliveries["bowler"] == player) & deliveries["phase"].notna()]
    if bowl.empty:
        return pd.DataFrame(
            columns=["phase", "balls", "runs_conceded", "wickets",
                     "economy", "bowling_average", "bowling_strike_rate", "dot_ball_pct"]
        )

    bowl = bowl.assign(
        _wicket=bowler_wickets_mask(bowl).astype(int),
        _runs_conceded=bowl["total_runs"] - bowl["byes"] - bowl["legbyes"],
    )
    grouped = (
        bowl.groupby("phase")
        .agg(
            balls=("is_legal_delivery", "sum"),
            runs_conceded=("_runs_conceded", "sum"),
            wickets=("_wicket", "sum"),
            dot_balls=("is_dot_ball", "sum"),
        )
        .reset_index()
    )
    grouped["economy"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"] * 6, r["balls"]), axis=1
    )
    grouped["bowling_average"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"], r["wickets"]), axis=1
    )
    grouped["bowling_strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["balls"], r["wickets"]), axis=1
    )
    grouped["dot_ball_pct"] = grouped.apply(
        lambda r: _safe_div(r["dot_balls"] * 100, r["balls"]), axis=1
    )
    grouped["phase"] = pd.Categorical(grouped["phase"], categories=PHASE_ORDER, ordered=True)
    return grouped.sort_values("phase").reset_index(drop=True)


def batting_season_trend(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
    player: str,
) -> pd.DataFrame:
    """Season-by-season runs and strike rate for one batter."""
    bat = deliveries[deliveries["batter"] == player]
    if bat.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "runs", "balls", "strike_rate"])

    merged = bat.merge(matches[["match_id", "season"]], on="match_id", how="left")
    grouped = (
        merged.groupby("season", as_index=False)
        .agg(runs=("batter_runs", "sum"), balls=("is_legal_delivery", "sum"))
    )
    grouped["strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["runs"] * 100, r["balls"]), axis=1
    )
    grouped["season"] = grouped["season"].astype("Int64")
    return grouped.dropna(subset=["season"]).sort_values("season").reset_index(drop=True)


def bowling_season_trend(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
    player: str,
) -> pd.DataFrame:
    """Season-by-season wickets and economy for one bowler."""
    bowl = deliveries[deliveries["bowler"] == player]
    if bowl.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "wickets", "balls", "economy"])

    bowl = bowl.assign(
        _wicket=bowler_wickets_mask(bowl).astype(int),
        _runs_conceded=bowl["total_runs"] - bowl["byes"] - bowl["legbyes"],
    )
    merged = bowl.merge(matches[["match_id", "season"]], on="match_id", how="left")
    grouped = (
        merged.groupby("season", as_index=False)
        .agg(
            wickets=("_wicket", "sum"),
            balls=("is_legal_delivery", "sum"),
            runs_conceded=("_runs_conceded", "sum"),
        )
    )
    grouped["economy"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"] * 6, r["balls"]), axis=1
    )
    grouped["season"] = grouped["season"].astype("Int64")
    return grouped.dropna(subset=["season"]).sort_values("season").reset_index(drop=True)


def batting_match_log(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
    player: str,
) -> pd.DataFrame:
    """Match-by-match batting figures for one player, most recent season first."""
    bat = deliveries[deliveries["batter"] == player]
    if bat.empty:
        return pd.DataFrame(
            columns=["season", "match_id", "team1", "team2", "venue",
                     "runs", "balls", "strike_rate", "fours", "sixes", "dot_balls"]
        )

    grouped = (
        bat.groupby("match_id", as_index=False)
        .agg(
            runs=("batter_runs", "sum"),
            balls=("is_legal_delivery", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot_ball", "sum"),
        )
    )
    grouped["strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["runs"] * 100, r["balls"]), axis=1
    )
    match_cols = [c for c in ("match_id", "season", "team1", "team2", "venue") if c in matches.columns]
    grouped = grouped.merge(matches[match_cols], on="match_id", how="left")
    sort_cols = [c for c in ("season", "match_id") if c in grouped.columns]
    return grouped.sort_values(sort_cols, ascending=False).reset_index(drop=True)


def bowling_match_log(
    deliveries: pd.DataFrame,
    matches: pd.DataFrame,
    player: str,
) -> pd.DataFrame:
    """Match-by-match bowling figures for one player, most recent season first."""
    bowl = deliveries[deliveries["bowler"] == player]
    if bowl.empty:
        return pd.DataFrame(
            columns=["season", "match_id", "team1", "team2", "venue",
                     "overs", "runs_conceded", "wickets", "economy"]
        )

    bowl = bowl.assign(
        _wicket=bowler_wickets_mask(bowl).astype(int),
        _runs_conceded=bowl["total_runs"] - bowl["byes"] - bowl["legbyes"],
    )
    grouped = (
        bowl.groupby("match_id", as_index=False)
        .agg(
            balls=("is_legal_delivery", "sum"),
            runs_conceded=("_runs_conceded", "sum"),
            wickets=("_wicket", "sum"),
        )
    )
    grouped["overs"] = (grouped["balls"] / 6).round(1)
    grouped["economy"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"] * 6, r["balls"]), axis=1
    )
    match_cols = [c for c in ("match_id", "season", "team1", "team2", "venue") if c in matches.columns]
    grouped = grouped.merge(matches[match_cols], on="match_id", how="left")
    sort_cols = [c for c in ("season", "match_id") if c in grouped.columns]
    return grouped.sort_values(sort_cols, ascending=False).reset_index(drop=True)


def batting_leaderboard(deliveries: pd.DataFrame, min_balls: int = 200) -> pd.DataFrame:
    """League-wide batting leaderboard, qualified by a minimum balls-faced threshold.

    Small samples produce misleadingly extreme rates (e.g. a strike rate of
    300 from 2 balls faced), so callers ranking by average/strike_rate should
    use this qualified table rather than raw per-player aggregates.
    """
    grouped = (
        deliveries.groupby("batter")
        .agg(
            runs=("batter_runs", "sum"),
            balls=("is_legal_delivery", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot_ball", "sum"),
            matches=("match_id", "nunique"),
        )
        .reset_index()
        .rename(columns={"batter": "player"})
    )
    dismissed = deliveries[deliveries["player_out"].notna()].groupby("player_out").size()
    grouped["dismissals"] = grouped["player"].map(dismissed).fillna(0).astype(int)

    grouped["average"] = grouped.apply(
        lambda r: _safe_div(r["runs"], r["dismissals"]), axis=1
    )
    grouped["strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["runs"] * 100, r["balls"]), axis=1
    )
    grouped["boundary_pct"] = grouped.apply(
        lambda r: _safe_div((r["fours"] + r["sixes"]) * 100, r["balls"]), axis=1
    )
    grouped["dot_ball_pct"] = grouped.apply(
        lambda r: _safe_div(r["dot_balls"] * 100, r["balls"]), axis=1
    )
    # .apply(axis=1) infers an object dtype instead of float64 when every
    # row happens to return None (e.g. a narrowly-filtered view where no
    # qualified player has been dismissed yet) -- an object column then
    # breaks numeric ops like nlargest/nsmallest for callers (found via a
    # real narrow-scope query, not a synthetic edge case). Coercing back
    # to numeric keeps "undefined" as NaN rather than an untyped None.
    for col in ("average", "strike_rate", "boundary_pct", "dot_ball_pct"):
        grouped[col] = pd.to_numeric(grouped[col], errors="coerce")
    return grouped[grouped["balls"] >= min_balls].reset_index(drop=True)


def bowling_leaderboard(deliveries: pd.DataFrame, min_balls: int = 120) -> pd.DataFrame:
    """League-wide bowling leaderboard, qualified by a minimum balls-bowled threshold."""
    working = deliveries.assign(
        _wicket=bowler_wickets_mask(deliveries).astype(int),
        _runs_conceded=deliveries["total_runs"] - deliveries["byes"] - deliveries["legbyes"],
    )
    grouped = (
        working.groupby("bowler")
        .agg(
            balls=("is_legal_delivery", "sum"),
            runs_conceded=("_runs_conceded", "sum"),
            wickets=("_wicket", "sum"),
            dot_balls=("is_dot_ball", "sum"),
            matches=("match_id", "nunique"),
        )
        .reset_index()
        .rename(columns={"bowler": "player"})
    )
    grouped["overs"] = (grouped["balls"] / 6).round(1)
    grouped["economy"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"] * 6, r["balls"]), axis=1
    )
    grouped["bowling_average"] = grouped.apply(
        lambda r: _safe_div(r["runs_conceded"], r["wickets"]), axis=1
    )
    grouped["bowling_strike_rate"] = grouped.apply(
        lambda r: _safe_div(r["balls"], r["wickets"]), axis=1
    )
    grouped["dot_ball_pct"] = grouped.apply(
        lambda r: _safe_div(r["dot_balls"] * 100, r["balls"]), axis=1
    )
    # See the matching comment in batting_leaderboard(): .apply(axis=1)
    # can yield an object dtype when every row is None, which breaks
    # numeric ops like nlargest/nsmallest downstream.
    for col in ("economy", "bowling_average", "bowling_strike_rate", "dot_ball_pct"):
        grouped[col] = pd.to_numeric(grouped[col], errors="coerce")
    return grouped[grouped["balls"] >= min_balls].reset_index(drop=True)


def list_players(deliveries: pd.DataFrame) -> list[str]:
    """All unique batters and bowlers appearing in a deliveries frame, sorted."""
    batters = set(deliveries["batter"].dropna().unique())
    bowlers = set(deliveries["bowler"].dropna().unique())
    return sorted(batters | bowlers)


# Metrics where a *lower* value is better -- percentile rank must be
# inverted for these relative to the "higher value wins" default.
_LOWER_IS_BETTER = {"dot_ball_pct", "economy", "bowling_average", "bowling_strike_rate"}

BATTING_PERCENTILE_METRICS = {
    "average": "Batting Average",
    "strike_rate": "Strike Rate",
    "boundary_pct": "Boundary %",
    "dot_ball_pct": "Dot Ball Control",
}
BOWLING_PERCENTILE_METRICS = {
    "economy": "Economy",
    "bowling_average": "Bowling Average",
    "bowling_strike_rate": "Bowling Strike Rate",
    "dot_ball_pct": "Dot Ball %",
}


def _percentile_rank(peer_values: pd.Series, value: float, lower_is_better: bool) -> float:
    """% of peers this value outperforms (0-100). Ties count as a tie,
    not a win, so a player can't inflate rank just by matching the field.
    """
    valid = peer_values.dropna()
    if valid.empty:
        return 50.0
    if lower_is_better:
        better = (valid > value).sum()
    else:
        better = (valid < value).sum()
    return round(float(better) / len(valid) * 100, 1)


def batting_percentiles(
    deliveries: pd.DataFrame, player: str, min_balls: int = 200
) -> dict[str, float | None] | None:
    """Percentile rank (0-100) of `player`'s batting metrics against the
    qualified peer leaderboard -- "this player's average is higher than
    X% of qualified batters." Returns None if the player doesn't
    qualify (insufficient balls faced in the current filter scope) or
    the peer pool is empty.
    """
    board = batting_leaderboard(deliveries, min_balls=min_balls)
    if board.empty or player not in set(board["player"]):
        return None

    row = board[board["player"] == player].iloc[0]
    result: dict[str, float | None] = {}
    for metric in BATTING_PERCENTILE_METRICS:
        value = row[metric]
        if pd.isna(value):
            result[metric] = None
            continue
        result[metric] = _percentile_rank(board[metric], value, metric in _LOWER_IS_BETTER)
    return result


def bowling_percentiles(
    deliveries: pd.DataFrame, player: str, min_balls: int = 120
) -> dict[str, float | None] | None:
    """Percentile rank (0-100) of `player`'s bowling metrics against the
    qualified peer leaderboard. Returns None if the player doesn't
    qualify or the peer pool is empty.
    """
    board = bowling_leaderboard(deliveries, min_balls=min_balls)
    if board.empty or player not in set(board["player"]):
        return None

    row = board[board["player"] == player].iloc[0]
    result: dict[str, float | None] = {}
    for metric in BOWLING_PERCENTILE_METRICS:
        value = row[metric]
        if pd.isna(value):
            result[metric] = None
            continue
        result[metric] = _percentile_rank(board[metric], value, metric in _LOWER_IS_BETTER)
    return result


def strengths_and_weaknesses(
    percentiles: dict[str, float | None],
    labels: dict[str, str],
    strong_threshold: float = 75.0,
    weak_threshold: float = 25.0,
) -> tuple[list[str], list[str]]:
    """Split a percentile dict into (strengths, weaknesses) label lists.

    A metric only appears in either list once it's a clear signal (top
    or bottom quartile against qualified peers) -- everything in between
    is unremarkable and deliberately omitted rather than padded in.
    """
    strengths = [labels[k] for k, v in percentiles.items() if v is not None and v >= strong_threshold]
    weaknesses = [labels[k] for k, v in percentiles.items() if v is not None and v <= weak_threshold]
    return strengths, weaknesses


def batter_vs_bowler(deliveries: pd.DataFrame, batter: str, bowler: str) -> dict[str, Any]:
    """Ball-by-ball head-to-head between one batter and one specific bowler.

    Reuses batting_summary/bowling_summary exactly as-is on deliveries
    scoped to "everything this bowler bowled" / "everything this batter
    faced" respectively -- the same dismissal semantics as a career
    summary (a run-out at the non-striker's end during this bowler's
    over still counts), just narrowed to this one matchup instead of a
    whole career. No new counting logic, so no new correctness risk.
    """
    bowler_scoped = deliveries[deliveries["bowler"] == bowler]
    batter_scoped = deliveries[deliveries["batter"] == batter]
    return {
        "batter": batter,
        "bowler": bowler,
        "batting": batting_summary(bowler_scoped, batter),
        "bowling": bowling_summary(batter_scoped, bowler),
    }


def batting_vs_bowler_category(deliveries: pd.DataFrame, batter: str, style_map: dict[str, tuple]) -> pd.DataFrame:
    """A batter's record against each bowling category in `style_map`
    (see src/intelligence/bowler_styles.py), plus overall coverage.

    Only bowlers present in `style_map` are categorized -- deliveries
    against an unmapped bowler are excluded from every category row,
    never guessed into one. Returns an empty frame if the batter has no
    categorizable deliveries at all.
    """
    bat = deliveries[deliveries["batter"] == batter].copy()
    if bat.empty:
        return pd.DataFrame(columns=["category", "runs", "balls", "dismissals", "strike_rate", "average", "dot_ball_pct"])

    bat["_category"] = bat["bowler"].map(lambda b: style_map[b][2] if b in style_map else None)
    categorized = bat[bat["_category"].notna()]
    if categorized.empty:
        return pd.DataFrame(columns=["category", "runs", "balls", "dismissals", "strike_rate", "average", "dot_ball_pct"])

    rows = []
    for category, group in categorized.groupby("_category"):
        runs = int(group["batter_runs"].sum())
        balls = int(group["is_legal_delivery"].sum())
        dot_balls = int((group["is_dot_ball"] == 1).sum())
        # Dismissals: count real dismissals (from player_out) whose bowler
        # falls in this category -- matches the career-summary convention
        # of using player_out rather than restricting to rows the batter
        # was on strike for.
        category_bowlers = {b for b in style_map if style_map[b][2] == category}
        dismissals = int(
            deliveries[
                (deliveries["player_out"] == batter) & (deliveries["bowler"].isin(category_bowlers))
            ].shape[0]
        )
        rows.append({
            "category": category,
            "runs": runs,
            "balls": balls,
            "dismissals": dismissals,
            "strike_rate": _safe_div(runs * 100, balls),
            "average": _safe_div(runs, dismissals),
            "dot_ball_pct": _safe_div(dot_balls * 100, balls),
        })

    result = pd.DataFrame(rows).sort_values("balls", ascending=False).reset_index(drop=True)
    # A single-row result whose only "average" value is None gets an object
    # dtype column (pandas can't infer float from a lone None), which
    # breaks numeric ops like nsmallest/nlargest downstream -- force it
    # back to float64 so undefined stays NaN instead of an untyped None.
    result["average"] = pd.to_numeric(result["average"], errors="coerce")
    return result


def bowler_category_coverage(deliveries: pd.DataFrame, batter: str, style_map: dict[str, tuple]) -> float | None:
    """Fraction (0-100) of `batter`'s total legal balls faced that were
    against a bowler present in `style_map` -- always report this next
    to a bowler-category breakdown so partial coverage is never silently
    presented as a complete picture.
    """
    bat = deliveries[deliveries["batter"] == batter]
    total_balls = int(bat["is_legal_delivery"].sum())
    if total_balls == 0:
        return None
    categorized_balls = int(bat[bat["bowler"].isin(style_map.keys())]["is_legal_delivery"].sum())
    return round(categorized_balls / total_balls * 100, 1)
