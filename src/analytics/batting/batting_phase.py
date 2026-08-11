import pandas as pd
import numpy as np


def calculate_phase_statistics(
    deliveries,
    phase,
    prefix,
):
    """Calculate batting statistics for a single phase."""

    phase_data = deliveries[
        deliveries["phase"] == phase
    ].copy()

    if phase_data.empty:
        return pd.DataFrame(columns=["batter"])

    # Base Statistics
    phase_stats = (
        phase_data
        .groupby("batter")
        .agg(
            Runs=("batter_runs", "sum"),
            Balls=("is_legal_delivery", "sum"),
            Outs=(
                "player_out",
                lambda x: x.notna().sum(),
            ),
            Fours=("is_four", "sum"),
            Sixes=("is_six", "sum"),
            Dot_Balls=("is_dot_ball", "sum"),
            Singles=("batter_runs", lambda x: (x == 1).sum()),
            Doubles=("batter_runs", lambda x: (x == 2).sum()),
            Triples=("batter_runs", lambda x: (x == 3).sum()),
        )
        .reset_index()
    )

    # Batting Average
    phase_stats["Average"] = (
        phase_stats["Runs"]
        .div(phase_stats["Outs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Strike Rate
    phase_stats["Strike_Rate"] = (
        phase_stats["Runs"]
        .mul(100)
        .div(phase_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Boundaries
    phase_stats["Boundaries"] = (
        phase_stats["Fours"]
        + phase_stats["Sixes"]
    )

    # Dot Ball %
    phase_stats["Dot_Ball_%"] = (
        phase_stats["Dot_Balls"]
        .mul(100)
        .div(phase_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Boundary %
    phase_stats["Boundary_%"] = (
        phase_stats["Boundaries"]
        .mul(100)
        .div(phase_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Balls per Boundary
    phase_stats["Balls_per_Boundary"] = (
        phase_stats["Balls"]
        .div(phase_stats["Boundaries"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Boundary Runs
    phase_stats["Boundary_Runs"] = (
        phase_stats["Fours"] * 4
        + phase_stats["Sixes"] * 6
    )

    # Boundary Run %
    phase_stats["Boundary_Run_%"] = (
        phase_stats["Boundary_Runs"]
        .mul(100)
        .div(phase_stats["Runs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Rotation %
    phase_stats["Rotation_%"] = (
        (
            phase_stats["Singles"]
            + phase_stats["Doubles"]
            + phase_stats["Triples"]
        )
        .mul(100)
        .div(phase_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Dismissal Frequency
    phase_stats["Dismissal_Frequency"] = (
        phase_stats["Balls"]
        .div(phase_stats["Outs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Prefix all columns except batter
    phase_stats.rename(
        columns={
            col: f"{prefix}_{col}"
            for col in phase_stats.columns
            if col != "batter"
        },
        inplace=True,
    )

    return phase_stats


def calculate_phase_metrics(
    batter_stats,
    deliveries,
):
    """Calculate batting metrics by phase."""

    pp = calculate_phase_statistics(
        deliveries,
        "Powerplay",
        "PP",
    )

    middle = calculate_phase_statistics(
        deliveries,
        "Middle Overs",
        "Middle",
    )

    death = calculate_phase_statistics(
        deliveries,
        "Death Overs",
        "Death",
    )

    batter_stats = batter_stats.merge(
        pp,
        on="batter",
        how="left",
    )

    batter_stats = batter_stats.merge(
        middle,
        on="batter",
        how="left",
    )

    batter_stats = batter_stats.merge(
        death,
        on="batter",
        how="left",
    )

    phase_columns = [
        col
        for col in batter_stats.columns
        if col.startswith(("PP_", "Middle_", "Death_"))
    ]

    batter_stats[phase_columns] = (
        batter_stats[phase_columns]
        .fillna(0)
    )

    return batter_stats