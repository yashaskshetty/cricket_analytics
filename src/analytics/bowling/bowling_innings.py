import pandas as pd
import numpy as np


def calculate_bowling_innings_summary(
    deliveries,
):
    """Create innings-wise bowling summary."""

    # Runs conceded (exclude byes and leg byes)
    deliveries = deliveries.copy()

    deliveries["runs_conceded"] = (
        deliveries["total_runs"]
        - deliveries["byes"]
        - deliveries["legbyes"]
    )

    # Wickets (exclude run out and retired hurt)
    deliveries["bowler_wicket"] = np.where(
        (
            (deliveries["is_wicket"] == 1)
            &
            (
                ~deliveries["dismissal_kind"]
                .astype(str)
                .str.lower()
                .isin(
                    [
                        "run out",
                        "retired hurt",
                    ]
                )
            )
        ),
        1,
        0,
    )

    innings_summary = (
        deliveries.groupby(
            [
                "match_id",
                "innings",
                "bowler",
            ],
            as_index=False,
        )
        .agg(
            Balls=(
                "is_legal_delivery",
                "sum",
            ),
            Runs_Conceded=(
                "runs_conceded",
                "sum",
            ),
            Wickets=(
                "bowler_wicket",
                "sum",
            ),
        )
    )

    return innings_summary


def calculate_bowling_innings_metrics(
    innings_summary,
):
    """Calculate innings-based bowling achievements."""

    bowling_innings = (
        innings_summary.groupby("bowler")
        .agg(
            Innings=(
                "match_id",
                "count",
            ),
            Best_Wickets=(
                "Wickets",
                "max",
            ),
            Mean_Wickets=(
                "Wickets",
                "mean",
            ),
            Median_Wickets=(
                "Wickets",
                "median",
            ),
            Lowest_Wickets=(
                "Wickets",
                "min",
            ),
            Std_Deviation=(
                "Wickets",
                "std",
            ),
            Three_Wicket_Hauls=(
                "Wickets",
                lambda x: (x >= 3).sum(),
            ),
            Four_Wicket_Hauls=(
                "Wickets",
                lambda x: (x >= 4).sum(),
            ),
            Five_Wicket_Hauls=(
                "Wickets",
                lambda x: (x >= 5).sum(),
            ),
        )
        .fillna(0)
    )

    bowling_innings["Mean_Wickets"] = (
        bowling_innings["Mean_Wickets"]
        .round(2)
    )

    bowling_innings["Median_Wickets"] = (
        bowling_innings["Median_Wickets"]
        .round(2)
    )

    bowling_innings["Std_Deviation"] = (
        bowling_innings["Std_Deviation"]
        .round(2)
    )

    return bowling_innings


def calculate_bowling_innings_analysis(
    bowler_stats,
    deliveries,
):
    """Merge innings-based bowling metrics."""

    innings_summary = (
        calculate_bowling_innings_summary(
            deliveries,
        )
    )

    bowling_innings = (
        calculate_bowling_innings_metrics(
            innings_summary,
        )
    )

    bowler_stats = bowler_stats.merge(
        bowling_innings,
        left_index=True,
        right_index=True,
        how="left",
    )

    return (
        bowler_stats,
        innings_summary,
    )