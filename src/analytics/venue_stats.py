"""
Generate venue-level statistics from cleaned Cricsheet datasets.

This module reads the cleaned match and delivery datasets,
calculates venue-level statistics,
and writes venue_stats.csv.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

LOGGER = logging.getLogger("venue_stats")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

MATCHES_PATH = PROCESSED_DIR / "matches_cleaned.csv"
DELIVERIES_PATH = PROCESSED_DIR / "deliveries_cleaned.csv"

OUTPUT_PATH = PROCESSED_DIR / "venue_stats.csv"

def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load cleaned datasets."""

    if not MATCHES_PATH.exists():
        raise FileNotFoundError(
            f"Missing cleaned matches dataset: {MATCHES_PATH}"
        )

    if not DELIVERIES_PATH.exists():
        raise FileNotFoundError(
            f"Missing cleaned deliveries dataset: {DELIVERIES_PATH}"
        )

    LOGGER.info("Loading matches...")
    matches = pd.read_csv(
        MATCHES_PATH,
        low_memory=False,
    )

    LOGGER.info("Loading deliveries...")
    deliveries = pd.read_csv(
        DELIVERIES_PATH,
        low_memory=False,
    )

    LOGGER.info(
        "Loaded %d matches and %d deliveries.",
        len(matches),
        len(deliveries),
    )

    return matches, deliveries

def get_all_venues(
    matches: pd.DataFrame,
) -> pd.DataFrame:
    """Return every unique venue."""

    if "venue" not in matches.columns:
        raise ValueError(
            "Missing required column: venue"
        )

    venues = (
        matches["venue"]
        .dropna()
        .astype(str)
        .str.strip()
        .unique()
    )

    return pd.DataFrame(
        {
            "venue": sorted(venues),
        }
    )

def calculate_match_statistics(
    matches: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate venue-level match statistics."""

    required = {
        "venue",
        "winner",
        "result",
    }

    missing = required - set(matches.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    stats = (
        matches.groupby(
            "venue",
            as_index=False,
        )
        .agg(
            matches_played=("venue", "size"),
        )
    )

    # Matches won batting first
    bat_first = (
        matches.loc[
            matches["result"]
            .astype(str)
            .str.lower()
            .eq("runs")
        ]
        .groupby("venue")
        .size()
        .rename("bat_first_wins")
    )

    # Matches won chasing
    chase = (
        matches.loc[
            matches["result"]
            .astype(str)
            .str.lower()
            .eq("wickets")
        ]
        .groupby("venue")
        .size()
        .rename("chase_wins")
    )

    # No results
    no_result = (
        matches.loc[
            matches["result"]
            .astype(str)
            .str.lower()
            .isin(
                [
                    "no result",
                    "abandoned",
                ]
            )
        ]
        .groupby("venue")
        .size()
        .rename("no_results")
    )

    stats = (
        stats
        .merge(
            bat_first,
            left_on="venue",
            right_index=True,
            how="left",
        )
        .merge(
            chase,
            left_on="venue",
            right_index=True,
            how="left",
        )
        .merge(
            no_result,
            left_on="venue",
            right_index=True,
            how="left",
        )
    )

    stats = stats.fillna(0)

    integer_columns = [
        "matches_played",
        "bat_first_wins",
        "chase_wins",
        "no_results",
    ]

    stats[integer_columns] = stats[
        integer_columns
    ].astype(int)

    stats["bat_first_win_percentage"] = np.where(
        stats["matches_played"] > 0,
        (
            stats["bat_first_wins"]
            / stats["matches_played"]
            * 100
        ).round(2),
        0,
    )

    stats["chase_win_percentage"] = np.where(
        stats["matches_played"] > 0,
        (
            stats["chase_wins"]
            / stats["matches_played"]
            * 100
        ).round(2),
        0,
    )

    return stats.sort_values(
        "matches_played",
        ascending=False,
    ).reset_index(drop=True)

def calculate_batting_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate venue-level batting statistics."""

    required = {
        "venue",
        "match_id",
        "inning",
        "batting_team",
        "total_runs",
    }

    missing = required - set(deliveries.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    innings_scores = (
        deliveries
        .groupby(
            [
                "venue",
                "match_id",
                "inning",
                "batting_team",
            ],
            as_index=False,
        )["total_runs"]
        .sum()
        .rename(
            columns={
                "total_runs": "innings_score",
            }
        )
    )

    batting_stats = (
        innings_scores
        .groupby(
            "venue",
            as_index=False,
        )
        .agg(
            total_innings=(
                "innings_score",
                "count",
            ),
            total_runs=(
                "innings_score",
                "sum",
            ),
            highest_team_score=(
                "innings_score",
                "max",
            ),
            lowest_team_score=(
                "innings_score",
                "min",
            ),
        )
    )

    matches_played = (
        innings_scores
        .groupby("venue")["match_id"]
        .nunique()
        .rename("matches_played")
    )

    batting_stats = batting_stats.merge(
        matches_played,
        left_on="venue",
        right_index=True,
        how="left",
    )

    batting_stats["average_runs_per_match"] = (
        batting_stats["total_runs"]
        / batting_stats["matches_played"]
    ).round(2)

    batting_stats["average_runs_per_innings"] = (
        batting_stats["total_runs"]
        / batting_stats["total_innings"]
    ).round(2)

    return batting_stats.drop(columns=["matches_played"])

def calculate_bowling_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate venue-level bowling statistics."""

    required = {
        "venue",
        "match_id",
        "total_runs",
        "is_legal_delivery",
        "is_wicket",
        "dismissal_kind"
    }

    missing = required - set(deliveries.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    bowling = deliveries.copy()

    # Legal delivery
    bowling["legal_ball"] = bowling["is_legal_delivery"].astype(int)

    # Dot ball
    bowling["dot_ball"] = (
        (bowling["total_runs"] == 0)
        & (bowling["legal_ball"] == 1)
    ).astype(int)

    # Team wicket
    bowling["team_wicket"] = (
        (bowling["is_wicket"] == 1)
        & ~bowling["dismissal_kind"]
        .astype(str)
        .str.lower()
        .eq("retired hurt")
    ).astype(int)

    bowling_stats = (
        bowling.groupby(
            "venue",
            as_index=False,
        )
        .agg(
            total_wickets=(
                "team_wicket",
                "sum",
            ),
            dot_balls=(
                "dot_ball",
                "sum",
            ),
            legal_balls=(
                "legal_ball",
                "sum",
            ),
            runs_conceded=(
                "total_runs",
                "sum",
            ),
        )
    )

    matches_played = (
        bowling.groupby("venue")["match_id"]
        .nunique()
        .rename("matches_played")
    )

    bowling_stats = bowling_stats.merge(
        matches_played,
        left_on="venue",
        right_index=True,
        how="left",
    )

    bowling_stats["average_wickets_per_match"] = (
        bowling_stats["total_wickets"]
        / bowling_stats["matches_played"]
    ).round(2)

    bowling_stats["dot_ball_percentage"] = np.where(
        bowling_stats["legal_balls"] > 0,
        (
            bowling_stats["dot_balls"]
            / bowling_stats["legal_balls"]
            * 100
        ).round(2),
        0,
    )

    bowling_stats["average_economy_rate"] = np.where(
        bowling_stats["legal_balls"] > 0,
        (
            bowling_stats["runs_conceded"]
            * 6
            / bowling_stats["legal_balls"]
        ).round(2),
        0,
    )

    return bowling_stats.drop(columns=["matches_played"])

def calculate_boundary_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate venue-level boundary statistics."""

    required = {
        "venue",
        "match_id",
        "batter_runs",
    }

    missing = required - set(deliveries.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    boundary = deliveries.copy()

    boundary["is_four"] = (
        boundary["batter_runs"] == 4
    ).astype(int)

    boundary["is_six"] = (
        boundary["batter_runs"] == 6
    ).astype(int)

    boundary["boundary_runs"] = (
        boundary["is_four"] * 4
        + boundary["is_six"] * 6
    )

    stats = (
        boundary.groupby(
            "venue",
            as_index=False,
        )
        .agg(
            total_fours=("is_four", "sum"),
            total_sixes=("is_six", "sum"),
            boundary_runs=("boundary_runs", "sum"),
            total_batter_runs=("batter_runs", "sum"),
        )
    )

    matches_played = (
        boundary.groupby("venue")["match_id"]
        .nunique()
        .rename("matches_played")
    )

    stats = stats.merge(
        matches_played,
        left_on="venue",
        right_index=True,
        how="left",
    )

    stats["average_fours_per_match"] = (
        stats["total_fours"]
        / stats["matches_played"]
    ).round(2)

    stats["average_sixes_per_match"] = (
        stats["total_sixes"]
        / stats["matches_played"]
    ).round(2)

    stats["boundary_percentage"] = np.where(
        stats["total_batter_runs"] > 0,
        (
            stats["boundary_runs"]
            / stats["total_batter_runs"]
            * 100
        ).round(2),
        0,
    )

    return stats.drop(
        columns=[
            "total_batter_runs",
            "matches_played",
        ]
    )

def merge_statistics(
    venues: pd.DataFrame,
    *frames: pd.DataFrame,
) -> pd.DataFrame:
    """Merge all venue statistics."""

    venue_stats = venues.copy()

    for frame in frames:
        venue_stats = venue_stats.merge(
            frame,
            on="venue",
            how="left",
        )

    numeric_columns = venue_stats.select_dtypes(
        include="number",
    ).columns

    venue_stats[numeric_columns] = (
        venue_stats[numeric_columns]
        .fillna(0)
    )

    return venue_stats

def validate_venue_statistics(
    venue_stats: pd.DataFrame,
) -> None:
    """Validate venue statistics."""

    LOGGER.info("Validating venue statistics...")

    if venue_stats.empty:
        raise ValueError(
            "Venue statistics DataFrame is empty."
        )

    if venue_stats["venue"].isna().any():
        raise ValueError(
            "Venue column contains missing values."
        )

    if venue_stats["venue"].duplicated().any():
        raise ValueError(
            "Duplicate venues found."
        )

    numeric_columns = venue_stats.select_dtypes(
        include=[np.number]
    ).columns

    if venue_stats[numeric_columns].isna().any().any():
        raise ValueError(
            "Numeric columns contain missing values."
        )

    if np.isinf(
        venue_stats[numeric_columns]
    ).any().any():
        raise ValueError(
            "Numeric columns contain infinite values."
        )

    LOGGER.info(
        "Validation passed successfully."
    )
def save_statistics(
    venue_stats: pd.DataFrame,
) -> None:
    """Save venue statistics."""

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    venue_stats.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    LOGGER.info(
        "Venue statistics saved to %s",
        OUTPUT_PATH,
    )

def main() -> None:
    """Generate venue statistics."""

    LOGGER.info(
        "Starting venue statistics generation..."
    )

    matches, deliveries = load_data()

    if "venue" not in deliveries.columns:
        deliveries = deliveries.merge(
            matches[["match_id", "venue"]],
            on="match_id",
            how="left",
        )

    venues = get_all_venues(matches)

    match_stats = calculate_match_statistics(
        matches,
    )

    batting_stats = calculate_batting_statistics(
        deliveries,
    )

    bowling_stats = calculate_bowling_statistics(
        deliveries,
    )

    boundary_stats = calculate_boundary_statistics(
        deliveries,
    )

    venue_stats = merge_statistics(
        venues,
        match_stats,
        batting_stats,
        bowling_stats,
        boundary_stats,
    )

    validate_venue_statistics(
        venue_stats,
    )

    save_statistics(
        venue_stats,
    )

    LOGGER.info(
        "Venue statistics generation completed successfully."
    )

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    main()



