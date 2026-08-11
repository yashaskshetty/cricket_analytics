import pandas as pd
import numpy as np


def calculate_basic_bowling_stats(
    deliveries,
):
    """Calculate basic bowling statistics."""

    # Runs conceded (exclude byes and leg byes)
    deliveries["runs_conceded"] = (
        deliveries["total_runs"]
        - deliveries["byes"]
        - deliveries["legbyes"]
    )

    # Wickets (exclude run outs and retired hurt)
    wickets = (
        deliveries[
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
        ]
        .groupby("bowler")
        .size()
    )

    # Legal balls bowled
    balls = (
        deliveries[
            deliveries["is_legal_delivery"] == 1
        ]
        .groupby("bowler")
        .size()
    )

    # Runs conceded
    runs_conceded = (
        deliveries
        .groupby("bowler")["runs_conceded"]
        .sum()
    )

    # Dot balls
    dot_balls = (
        deliveries[
            (deliveries["is_dot_ball"] == 1)
            &
            (deliveries["is_legal_delivery"] == 1)
        ]
        .groupby("bowler")
        .size()
    )

    # Create bowling dataframe
    bowler_stats = (
        pd.DataFrame(
            {
                "Wickets": wickets,
                "Balls": balls,
                "Runs_Conceded": runs_conceded,
                "Dot_Balls": dot_balls,
            }
        )
        .fillna(0)
    )

    bowler_stats[
        [
            "Wickets",
            "Balls",
            "Runs_Conceded",
            "Dot_Balls",
        ]
    ] = (
        bowler_stats[
            [
                "Wickets",
                "Balls",
                "Runs_Conceded",
                "Dot_Balls",
            ]
        ]
        .astype(int)
    )

    return bowler_stats