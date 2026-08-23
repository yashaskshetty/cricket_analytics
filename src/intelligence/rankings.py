"""Deterministic, qualified leaderboards for the AI Insights page.

Every function here is a thin, list-of-dict-shaped wrapper around
src/analytics/{player,team,venue}_analytics.py, built so a future RAG/LLM
layer can serialize rankings directly (e.g. as tool-call results or
context for a prompt) without needing to know about pandas. Nothing here
calls an LLM -- see src/intelligence/insights.py's module docstring for
why that distinction matters.
"""

from __future__ import annotations

import pandas as pd

from src.analytics import player_analytics as pa
from src.analytics import team_analytics as ta
from src.analytics import venue_analytics as va


def _records(df: pd.DataFrame, columns: list[str]) -> list[dict]:
    if df.empty:
        return []
    return df[columns].to_dict(orient="records")


def top_run_scorers(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 200) -> list[dict]:
    """Top `n` batters by runs, qualified by a minimum balls-faced threshold."""
    board = pa.batting_leaderboard(deliveries, min_balls=min_balls)
    top = board.nlargest(n, "runs")
    return _records(top, ["player", "runs", "average", "strike_rate", "matches"])


def best_batting_averages(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 200) -> list[dict]:
    """Top `n` batters by average, qualified by a minimum balls-faced threshold."""
    board = pa.batting_leaderboard(deliveries, min_balls=min_balls).dropna(subset=["average"])
    top = board.nlargest(n, "average")
    return _records(top, ["player", "average", "runs", "strike_rate", "matches"])

def best_strike_rates(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 200) -> list[dict]:
    """Top `n` batters by strike rate, qualified by a minimum balls-faced threshold."""
    board = pa.batting_leaderboard(deliveries, min_balls=min_balls).dropna(subset=["strike_rate"])
    top = board.nlargest(n, "strike_rate")
    return _records(top, ["player", "strike_rate", "runs", "average", "matches"])


def top_wicket_takers(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 120) -> list[dict]:
    """Top `n` bowlers by wickets, qualified by a minimum balls-bowled threshold."""
    board = pa.bowling_leaderboard(deliveries, min_balls=min_balls)
    top = board.nlargest(n, "wickets")
    return _records(top, ["player", "wickets", "economy", "bowling_average", "matches"])


def best_bowling_economy(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 120) -> list[dict]:
    """Top `n` bowlers by economy (lowest first), qualified by a minimum balls-bowled threshold."""
    board = pa.bowling_leaderboard(deliveries, min_balls=min_balls).dropna(subset=["economy"])
    top = board.nsmallest(n, "economy")
    return _records(top, ["player", "economy", "wickets", "bowling_average", "matches"])


def team_win_rankings(matches: pd.DataFrame, min_matches: int = 20) -> list[dict]:
    """All teams ranked by win %, qualified by a minimum matches-played threshold."""
    teams = sorted(set(matches["team1"].dropna()) | set(matches["team2"].dropna()))
    rows = []
    for team in teams:
        record = ta.team_record(matches, team)
        if record["matches"] >= min_matches:
            rows.append({"team": team, **record})
    rows.sort(key=lambda r: (r["win_pct"] is None, -(r["win_pct"] or 0)))
    return rows


def team_chase_defend_rankings(matches: pd.DataFrame, mode: str = "chase", min_matches: int = 10) -> list[dict]:
    """All teams ranked by win % when chasing (mode="chase") or defending
    (mode="defend"), qualified by a minimum matches-in-that-role threshold.
    """
    teams = sorted(set(matches["team1"].dropna()) | set(matches["team2"].dropna()))
    matches_key, pct_key = f"{mode}_matches", f"{mode}_win_pct"
    rows = []
    for team in teams:
        order = ta.team_batting_order_record(matches, team)
        if order[matches_key] >= min_matches:
            rows.append({"team": team, **order})
    rows.sort(key=lambda r: (r[pct_key] is None, -(r[pct_key] or 0)))
    return rows


def _batting_innings_totals(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Runs scored per batter per innings -- the building block for any
    per-innings stat (centuries, fifties, highest score) that a
    per-player aggregate table like batting_leaderboard can't answer.
    """
    innings_key = ["batter", "match_id", "inning"] if "inning" in deliveries.columns else ["batter", "match_id"]
    return deliveries.groupby(innings_key, as_index=False).agg(runs=("batter_runs", "sum"))


def most_centuries(deliveries: pd.DataFrame, n: int = 10) -> list[dict]:
    """Top `n` batters by number of individual 100+ run innings."""
    totals = _batting_innings_totals(deliveries)
    hundreds = totals[totals["runs"] >= 100].groupby("batter").size().reset_index(name="hundreds")
    hundreds = hundreds.rename(columns={"batter": "player"}).sort_values("hundreds", ascending=False)
    return _records(hundreds.head(n), ["player", "hundreds"])


def most_fifties(deliveries: pd.DataFrame, n: int = 10) -> list[dict]:
    """Top `n` batters by number of individual 50-99 run innings."""
    totals = _batting_innings_totals(deliveries)
    fifties_mask = (totals["runs"] >= 50) & (totals["runs"] < 100)
    fifties = totals[fifties_mask].groupby("batter").size().reset_index(name="fifties")
    fifties = fifties.rename(columns={"batter": "player"}).sort_values("fifties", ascending=False)
    return _records(fifties.head(n), ["player", "fifties"])


def highest_individual_scores(deliveries: pd.DataFrame, n: int = 10) -> list[dict]:
    """Top `n` batters by their single highest individual innings score."""
    totals = _batting_innings_totals(deliveries)
    if totals.empty:
        return []
    top_per_player = totals.loc[totals.groupby("batter")["runs"].idxmax()]
    top_per_player = top_per_player.rename(columns={"batter": "player"}).sort_values("runs", ascending=False)
    return _records(top_per_player.head(n), ["player", "runs"])


def most_sixes(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 200) -> list[dict]:
    """Top `n` batters by career sixes, qualified by a minimum balls-faced threshold."""
    board = pa.batting_leaderboard(deliveries, min_balls=min_balls)
    top = board.nlargest(n, "sixes")
    return _records(top, ["player", "sixes", "runs", "matches"])


def most_fours(deliveries: pd.DataFrame, n: int = 10, min_balls: int = 200) -> list[dict]:
    """Top `n` batters by career fours, qualified by a minimum balls-faced threshold."""
    board = pa.batting_leaderboard(deliveries, min_balls=min_balls)
    top = board.nlargest(n, "fours")
    return _records(top, ["player", "fours", "runs", "matches"])


def _bowling_innings_totals(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Wickets and runs conceded per bowler per innings -- the building
    block for single-innings bowling figures, which a per-player
    aggregate table like bowling_leaderboard can't answer.
    """
    working = deliveries.assign(
        _wicket=pa.bowler_wickets_mask(deliveries).astype(int),
        _runs_conceded=deliveries["total_runs"] - deliveries["byes"] - deliveries["legbyes"],
    )
    innings_key = ["bowler", "match_id", "inning"] if "inning" in deliveries.columns else ["bowler", "match_id"]
    return working.groupby(innings_key, as_index=False).agg(
        wickets=("_wicket", "sum"), runs_conceded=("_runs_conceded", "sum")
    )


def best_bowling_figures(deliveries: pd.DataFrame, n: int = 10, min_wickets: int = 3) -> list[dict]:
    """Top `n` single-innings bowling performances, qualified by a minimum
    wickets-in-that-innings threshold (best economy/average alone would
    surface tiny, unrepresentative spells otherwise).
    """
    totals = _bowling_innings_totals(deliveries)
    qualified = totals[totals["wickets"] >= min_wickets]
    if qualified.empty:
        return []
    ranked = qualified.sort_values(["wickets", "runs_conceded"], ascending=[False, True])
    ranked = ranked.rename(columns={"bowler": "player"})
    ranked = ranked.assign(
        figures=ranked["wickets"].astype(int).astype(str) + "/" + ranked["runs_conceded"].astype(int).astype(str)
    )
    return _records(ranked.head(n), ["player", "figures", "wickets", "runs_conceded"])


def venue_rankings(matches: pd.DataFrame, deliveries: pd.DataFrame, min_matches: int = 5) -> list[dict]:
    """All venues ranked by average innings score, qualified by a minimum matches-hosted threshold."""
    rows = []
    for venue in sorted(matches["venue"].dropna().unique()):
        venue_matches = matches[matches["venue"] == venue]
        if len(venue_matches) < min_matches:
            continue
        venue_deliveries = deliveries[deliveries["match_id"].isin(venue_matches["match_id"])]
        summary = va.venue_summary(venue_matches, venue_deliveries)
        rows.append({"venue": venue, **summary})
    rows.sort(key=lambda r: (r["average_score"] is None, -(r["average_score"] or 0)))
    return rows
