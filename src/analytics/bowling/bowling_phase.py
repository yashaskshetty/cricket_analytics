import pandas as pd
import numpy as np


def calculate_phase_metrics(
    deliveries,
):
    """Calculate phase-wise bowling metrics."""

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

    phase_stats = (
        deliveries.groupby(
            [
                "bowler",
                "phase",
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
            Dot_Balls=(
                "is_dot_ball",
                "sum",
            ),
        )
        .reset_index()
    )

    phase_stats["Economy"] = np.where(
        phase_stats["Balls"] > 0,
        (
            phase_stats["Runs_Conceded"] * 6
        )
        / phase_stats["Balls"],
        0,
    )

    phase_stats["Strike_Rate"] = np.where(
        phase_stats["Wickets"] > 0,
        phase_stats["Balls"]
        / phase_stats["Wickets"],
        0,
    )

    phase_stats["Bowling_Average"] = np.where(
        phase_stats["Wickets"] > 0,
        phase_stats["Runs_Conceded"]
        / phase_stats["Wickets"],
        0,
    )

    phase_stats["Dot_Ball_Percentage"] = np.where(
        phase_stats["Balls"] > 0,
        (
            phase_stats["Dot_Balls"]
            / phase_stats["Balls"]
        )
        * 100,
        0,
    )

    phase_stats = phase_stats.round(2)

    phase_stats = (
        phase_stats
        .pivot(
            index="bowler",
            columns="phase",
        )
    )

    phase_stats.columns = [
        f"{phase}_{metric}"
        for metric, phase in phase_stats.columns
    ]

    phase_stats = phase_stats.reset_index()

    return phase_stats


def calculate_phase_analysis(
    bowler_stats,
    deliveries,
):
    """Merge phase-wise bowling metrics."""

    phase_stats = (
        calculate_phase_metrics(
            deliveries,
        )
    )

    bowler_stats = bowler_stats.merge(
        phase_stats,
        left_index=True,
        right_on="bowler",
        how="left",
    )

    bowler_stats = (
        bowler_stats
        .set_index("bowler")
    )

    return bowler_stats