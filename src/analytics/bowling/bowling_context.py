import pandas as pd
import numpy as np


def calculate_context_metrics(
    deliveries,
):
    """Calculate context-based bowling metrics."""

    deliveries = deliveries.copy()

    # Runs conceded
    deliveries["runs_conceded"] = (
        deliveries["total_runs"]
        - deliveries["byes"]
        - deliveries["legbyes"]
    )

    # Bowling wickets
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

    context_stats = (
        deliveries.groupby(
            [
                "bowler",
                "match_result",
            ]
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
        .reset_index()
    )

    context_stats["Economy"] = np.where(
        context_stats["Balls"] > 0,
        (
            context_stats["Runs_Conceded"] * 6
        )
        / context_stats["Balls"],
        0,
    )

    context_stats["Strike_Rate"] = np.where(
        context_stats["Wickets"] > 0,
        context_stats["Balls"]
        / context_stats["Wickets"],
        0,
    )

    context_stats["Bowling_Average"] = np.where(
        context_stats["Wickets"] > 0,
        context_stats["Runs_Conceded"]
        / context_stats["Wickets"],
        0,
    )

    context_stats = context_stats.round(2)

    context_stats = (
        context_stats
        .pivot(
            index="bowler",
            columns="match_result",
        )
    )

    context_stats.columns = [
        f"{result}_{metric}"
        for metric, result in context_stats.columns
    ]

    context_stats = context_stats.reset_index()

    return context_stats


def calculate_context_analysis(
    bowler_stats,
    deliveries,
):
    """Merge context metrics."""

    context_stats = (
        calculate_context_metrics(
            deliveries,
        )
    )

    bowler_stats = bowler_stats.merge(
        context_stats,
        left_index=True,
        right_on="bowler",
        how="left",
    )

    bowler_stats = (
        bowler_stats
        .set_index("bowler")
    )

    return bowler_stats