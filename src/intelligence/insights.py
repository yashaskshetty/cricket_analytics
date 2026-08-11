"""Deterministic, data-derived league insights -- not an AI model.

This module computes plain-English statements from real aggregated
statistics (season totals, team records, venue averages). There is no
language model involved: every statement is a Python f-string built from
a number this codebase already computed and can point back to.

It exists as the architecture seam for a future natural-language layer:
a RAG/LLM assistant could summarize, rank, or answer free-form questions
about the *same* underlying data this module already structures, without
this module itself ever claiming to be that assistant. Do not present its
output as AI-generated -- it is a rules-based summary.
"""

from __future__ import annotations

from typing import Any

import pandas as pd


def _season_runs(matches: pd.DataFrame, deliveries: pd.DataFrame) -> pd.DataFrame:
    if deliveries.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "runs"])
    merged = (
        deliveries.groupby("match_id")["total_runs"].sum().reset_index()
        .merge(matches[["match_id", "season"]], on="match_id", how="left")
        .dropna(subset=["season"])
    )
    return merged.groupby("season", as_index=False)["total_runs"].sum().rename(columns={"total_runs": "runs"})


def _season_run_rate(matches: pd.DataFrame, deliveries: pd.DataFrame) -> pd.DataFrame:
    if deliveries.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "run_rate"])
    merged = deliveries.merge(matches[["match_id", "season"]], on="match_id", how="left").dropna(subset=["season"])
    grouped = merged.groupby("season", as_index=False).agg(
        runs=("total_runs", "sum"), balls=("is_legal_delivery", "sum"),
    )
    grouped = grouped[grouped["balls"] > 0]
    grouped["run_rate"] = (grouped["runs"] * 6 / grouped["balls"]).round(2)
    return grouped[["season", "run_rate"]]


def _season_wickets(deliveries: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    from src.analytics.player_analytics import bowler_wickets_mask

    if deliveries.empty or "season" not in matches.columns:
        return pd.DataFrame(columns=["season", "wickets"])
    merged = deliveries.assign(_wicket=bowler_wickets_mask(deliveries).astype(int))
    merged = merged.merge(matches[["match_id", "season"]], on="match_id", how="left").dropna(subset=["season"])
    return merged.groupby("season", as_index=False)["_wicket"].sum().rename(columns={"_wicket": "wickets"})


def generate_league_insights(matches: pd.DataFrame, deliveries: pd.DataFrame) -> list[dict[str, Any]]:
    """Produce a list of {title, statement} insights from real league data.

    Returns an empty list (never a fabricated one) if there isn't enough
    data under the current filter scope to support a given insight.
    """
    insights: list[dict[str, Any]] = []

    season_runs = _season_runs(matches, deliveries)
    if not season_runs.empty:
        top = season_runs.loc[season_runs["runs"].idxmax()]
        insights.append({
            "title": "Highest Scoring Season",
            "statement": f"Season {int(top['season'])} produced the most total runs in this view, "
                         f"with {int(top['runs']):,} runs scored.",
        })

    season_rr = _season_run_rate(matches, deliveries)
    if not season_rr.empty:
        top = season_rr.loc[season_rr["run_rate"].idxmax()]
        insights.append({
            "title": "Highest Run-Rate Season",
            "statement": f"Season {int(top['season'])} had the highest league run rate in this view, "
                         f"at {top['run_rate']:.2f} runs per over.",
        })

    season_wkts = _season_wickets(deliveries, matches)
    if not season_wkts.empty:
        top = season_wkts.loc[season_wkts["wickets"].idxmax()]
        insights.append({
            "title": "Best Bowling Season",
            "statement": f"Season {int(top['season'])} saw the most wickets fall in this view, "
                         f"with {int(top['wickets']):,} wickets taken.",
        })

    if "winner" in matches.columns and matches["winner"].notna().any():
        top_team = matches["winner"].value_counts().idxmax()
        top_wins = int(matches["winner"].value_counts().max())
        insights.append({
            "title": "Most Successful Team",
            "statement": f"{top_team} leads the win leaderboard in this view with {top_wins} wins.",
        })

    if "venue" in matches.columns and matches["venue"].notna().any():
        top_venue = matches["venue"].value_counts().idxmax()
        top_count = int(matches["venue"].value_counts().max())
        insights.append({
            "title": "Most Active Venue",
            "statement": f"{top_venue} hosted the most matches in this view, with {top_count} games played.",
        })

    return insights
