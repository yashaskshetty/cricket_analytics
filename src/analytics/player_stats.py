"""
Generate player-level statistics from cleaned Cricsheet datasets.

This module reads the cleaned deliveries dataset, calculates
batting, bowling and fielding statistics for every player,
and writes a consolidated player_stats.csv.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

LOGGER = logging.getLogger("player_stats")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DELIVERIES_PATH = PROCESSED_DIR / "deliveries_cleaned.csv"

OUTPUT_PATH = PROCESSED_DIR / "player_stats.csv"

def load_deliveries() -> pd.DataFrame:
    """Load the cleaned deliveries dataset."""

    LOGGER.info("Loading deliveries...")

    deliveries = pd.read_csv(
        DELIVERIES_PATH,
        low_memory=False,
    )

    LOGGER.info(
        "Loaded %d deliveries.",
        len(deliveries),
    )

    return deliveries


def get_all_players(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Return all unique players."""

    player_columns = [
        "batter",
        "bowler",
        "non_striker",
        "fielder_1",
        "fielder_2",
        "fielder_3",
    ]

    players = set()

    for column in player_columns:
        if column in deliveries.columns:
            players.update(
                deliveries[column]
                .dropna()
                .unique()
            )

    return pd.DataFrame(
        {
            "player": sorted(players)
        }
    )


def calculate_batting_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate batting statistics for every player."""

    # -----------------------------
    # Ball-level statistics
    # -----------------------------

    ball_stats = (
        deliveries
        .groupby("batter")
        .agg(
            runs=("batter_runs", "sum"),
            balls=("is_legal_delivery", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot_ball", "sum"),
        )
        .reset_index()
    )

    # -----------------------------
    # Innings-level statistics
    # -----------------------------

    innings_stats = (
        deliveries
        .groupby(
            ["match_id", "inning", "batter"],
            as_index=False,
        )
        .agg(
            runs=("batter_runs", "sum"),
            out=("player_out", lambda x: x.notna().any()),
        )
    )

    player_innings = (
        innings_stats
        .groupby("batter")
        .agg(
            innings=("runs", "count"),
            highest_score=("runs", "max"),
            fifties=("runs", lambda x: ((x >= 50) & (x < 100)).sum()),
            hundreds=("runs", lambda x: (x >= 100).sum()),
            not_outs=("out", lambda x: (~x).sum()),
        )
        .reset_index()
    )

    # -----------------------------
    # Merge
    # -----------------------------

    batting_stats = ball_stats.merge(
        player_innings,
        on="batter",
        how="left",
    )

    batting_stats["strike_rate"] = np.where(
        batting_stats["balls"] > 0,
        (batting_stats["runs"] / batting_stats["balls"]) * 100,
        0,
    ).round(2)

    batting_stats["average"] = np.where(
        (batting_stats["innings"] - batting_stats["not_outs"]) > 0,
        batting_stats["runs"]
        / (
            batting_stats["innings"]
            - batting_stats["not_outs"]
        ),
        batting_stats["runs"],
    ).round(2)

    batting_stats = batting_stats.rename(
        columns={
            "batter": "player",
        }
    )

    return batting_stats


def calculate_bowling_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate bowling statistics for every player."""

    bowling = deliveries.copy()

    # Runs charged to the bowler
    bowling["runs_conceded"] = (
        bowling["total_runs"]
        - bowling["byes"]
        - bowling["legbyes"]
    )

    bowling_stats = (
        bowling
        .groupby("bowler")
        .agg(
            wickets=("is_wicket", "sum"),
            balls_bowled=("is_legal_delivery", "sum"),
            runs_conceded=("runs_conceded", "sum"),
        )
        .reset_index()
    )

    bowling_stats["overs"] = (
        bowling_stats["balls_bowled"] / 6
    ).round(1)

    bowling_stats["economy"] = np.where(
        bowling_stats["balls_bowled"] > 0,
        bowling_stats["runs_conceded"]
        * 6
        / bowling_stats["balls_bowled"],
        0,
    ).round(2)

    bowling_stats["bowling_average"] = np.where(
        bowling_stats["wickets"] > 0,
        bowling_stats["runs_conceded"]
        / bowling_stats["wickets"],
        np.nan,
    ).round(2)

    bowling_stats["bowling_strike_rate"] = np.where(
        bowling_stats["wickets"] > 0,
        bowling_stats["balls_bowled"]
        / bowling_stats["wickets"],
        np.nan,
    ).round(2)

    bowling_stats = bowling_stats.rename(
        columns={
            "bowler": "player",
        }
    )

    return bowling_stats


def calculate_fielding_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate fielding statistics for every player."""

    fielders = []

    for column in [
        "fielder_1",
        "fielder_2",
        "fielder_3",
    ]:

        if column not in deliveries.columns:
            continue

        temp = deliveries[
            [column, "dismissal_kind"]
        ].copy()

        temp = temp.rename(
            columns={
                column: "player",
            }
        )

        temp = temp.dropna(subset=["player"])

        fielders.append(temp)

    fielding = pd.concat(
        fielders,
        ignore_index=True,
    )

    fielding_stats = (
        fielding
        .groupby("player")
        .agg(
            catches=(
                "dismissal_kind",
                lambda x: (x == "caught").sum(),
            ),
            run_outs=(
                "dismissal_kind",
                lambda x: (x == "run out").sum(),
            ),
            stumpings=(
                "dismissal_kind",
                lambda x: (x == "stumped").sum(),
            ),
        )
        .reset_index()
    )

    return fielding_stats


def merge_statistics(
    players: pd.DataFrame,
    *frames: pd.DataFrame,
) -> pd.DataFrame:
    """Merge all player statistics."""

    player_stats = players.copy()

    for frame in frames:
        player_stats = player_stats.merge(
            frame,
            on="player",
            how="left",
        )

    numeric_columns = player_stats.select_dtypes(
        include="number"
    ).columns

    player_stats[numeric_columns] = (
        player_stats[numeric_columns]
        .fillna(0)
    )

    return player_stats


def validate_player_statistics(
    player_stats: pd.DataFrame,
) -> None:
    """Validate generated player statistics."""

    LOGGER.info("Validating player statistics...")

    # Check if DataFrame is empty
    if player_stats.empty:
        raise ValueError("No player statistics generated.")

    # Check duplicate players
    if player_stats["player"].duplicated().any():
        raise ValueError("Duplicate players found.")

    # Check missing player names
    if player_stats["player"].isna().any():
        raise ValueError("Missing player names found.")

    # Check negative numeric values
    numeric_columns = player_stats.select_dtypes(
        include="number"
    ).columns

    for column in numeric_columns:
        if (player_stats[column] < 0).any():
            raise ValueError(
                f"Negative values found in '{column}'."
            )

    LOGGER.info("Validation passed.")


def save_statistics(
    player_stats: pd.DataFrame,
) -> None:
    """Save player statistics to CSV."""

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    player_stats.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    LOGGER.info(
        "Player statistics saved to %s",
        OUTPUT_PATH,
    )


def main() -> None:
    """Generate player statistics."""

    deliveries = load_deliveries()

    players = get_all_players(deliveries)

    batting_stats = calculate_batting_statistics(
        deliveries,
    )

    bowling_stats = calculate_bowling_statistics(
        deliveries,
    )

    fielding_stats = calculate_fielding_statistics(
        deliveries,
    )

    player_stats = merge_statistics(
        players,
        batting_stats,
        bowling_stats,
        fielding_stats,
    )

    validate_player_statistics(
        player_stats,
    )

    save_statistics(
        player_stats,
    )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )
    main()