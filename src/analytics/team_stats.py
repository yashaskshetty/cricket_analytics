"""Generate team-level statistics from cleaned Cricsheet datasets.

This module reads the cleaned match and delivery datasets, calculates
team-level batting, bowling, fielding, toss, and match statistics,
and writes a consolidated team_stats.csv for downstream analytics.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

LOGGER = logging.getLogger("team_stats")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

MATCHES_PATH = PROCESSED_DIR / "matches_cleaned.csv"
DELIVERIES_PATH = PROCESSED_DIR / "deliveries_cleaned.csv"

OUTPUT_PATH = PROCESSED_DIR / "team_stats.csv"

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
    matches = pd.read_csv(MATCHES_PATH, low_memory=False)

    LOGGER.info("Loading deliveries...")
    deliveries = pd.read_csv(DELIVERIES_PATH, low_memory=False)

    return matches, deliveries

def get_all_teams(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Return every unique team."""

    teams = set()

    for column in (
        "team1",
        "team2",
        "winner",
        "toss_winner",
        "batting_team",
        "bowling_team",
    ):
        if column in matches.columns:
            teams.update(matches[column].dropna().unique())

        if column in deliveries.columns:
            teams.update(deliveries[column].dropna().unique())

    return pd.DataFrame(
        {
            "team": sorted(teams),
        }
    )

def calculate_match_statistics(matches: pd.DataFrame) -> pd.DataFrame:
    """Calculate team-level match statistics."""

    required = {"team1", "team2", "winner"}
    missing = required - set(matches.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    # Matches played
    played = (
        pd.concat(
            [
                matches["team1"],
                matches["team2"],
            ],
            ignore_index=True,
        )
        .value_counts()
        .rename("matches_played")
    )

    # Wins
    wins = (
        matches["winner"]
        .dropna()
        .value_counts()
        .rename("wins")
    )

    # Merge
    result = (
        pd.concat(
            [
                played,
                wins,
            ],
            axis=1,
        )
        .fillna(0)
        .reset_index()
        .rename(columns={"index": "team"})
    )

    result["matches_played"] = (
        result["matches_played"]
        .astype(int)
    )

    result["wins"] = (
        result["wins"]
        .astype(int)
    )

    result["losses"] = (
        result["matches_played"]
        - result["wins"]
    )

    # No result / abandoned matches
    if "result" in matches.columns:
        no_results = (
            matches.loc[
                matches["result"]
                .astype(str)
                .str.lower()
                .isin(
                    [
                        "no result",
                        "abandoned",
                        "tie",
                    ]
                ),
                ["team1", "team2"],
            ]
        )

        nr = (
            pd.concat(
                [
                    no_results["team1"],
                    no_results["team2"],
                ],
                ignore_index=True,
            )
            .value_counts()
            .rename("no_results")
        )

        result = result.merge(
            nr,
            left_on="team",
            right_index=True,
            how="left",
        )

        result["no_results"] = (
            result["no_results"]
            .fillna(0)
            .astype(int)
        )

    else:
        result["no_results"] = 0

    result["win_percentage"] = np.where(
        result["matches_played"] > 0,
        (
            result["wins"]
            / result["matches_played"]
            * 100
        ).round(2),
        0,
    )

    return result.sort_values(
        "wins",
        ascending=False,
    ).reset_index(drop=True)


def calculate_toss_statistics(matches: pd.DataFrame) -> pd.DataFrame:
    """Calculate toss statistics."""
    pass


def calculate_batting_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate batting statistics."""
    pass


def calculate_bowling_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate bowling statistics."""
    pass


def calculate_fielding_statistics(
    deliveries: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate fielding statistics."""
    pass

def merge_statistics(
    teams: pd.DataFrame,
    *frames: pd.DataFrame,
) -> pd.DataFrame:
    """Merge every statistics table."""

    result = teams.copy()

    for frame in frames:
        result = result.merge(
            frame,
            on="team",
            how="left",
        )

    return result.fillna(0)

def save_statistics(team_stats: pd.DataFrame) -> None:
    """Save team statistics."""

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    team_stats.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    LOGGER.info("Saved %s", OUTPUT_PATH)

def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    # Load cleaned datasets
    matches, deliveries = load_data()

    # Get all teams
    teams = get_all_teams(
        matches,
        deliveries,
    )

    # Calculate match statistics
    match_stats = calculate_match_statistics(matches)

    # Merge all statistics
    team_stats = merge_statistics(
        teams,
        match_stats,
    )

    # Save CSV
    save_statistics(team_stats)

    print(team_stats.head())


if __name__ == "__main__":
    main()