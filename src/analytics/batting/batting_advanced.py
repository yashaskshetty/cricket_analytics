import pandas as pd
import numpy as np

def calculate_batting_metrics(
    batter_stats,
    innings_summary,
):
    """Calculate batting rate metrics."""

    # Batting Average
    batter_stats["Average"] = (
        batter_stats["Runs"]
        .div(batter_stats["Outs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Strike Rate
    batter_stats["Strike_Rate"] = (
        batter_stats["Runs"]
        .mul(100)
        .div(batter_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Fours
    batter_stats["Fours"] = (
        innings_summary
        .groupby("batter")["Fours"]
        .sum()
    )

    # Sixes
    batter_stats["Sixes"] = (
        innings_summary
        .groupby("batter")["Sixes"]
        .sum()
    )

    # Boundaries
    batter_stats["Boundaries"] = (
        batter_stats["Fours"]
        + batter_stats["Sixes"]
    )

    # Dot Balls
    batter_stats["Dot_Balls"] = (
        innings_summary
        .groupby("batter")["Dot_Balls"]
        .sum()
    )

    # Dot Ball %
    batter_stats["Dot_Ball_%"] = (
        batter_stats["Dot_Balls"]
        .mul(100)
        .div(batter_stats["Balls"])
        .round(2)
    )

    # Convert count columns to integers
    count_cols = [
        "Fours",
        "Sixes",
        "Boundaries",
        "Dot_Balls",
    ]

    batter_stats[count_cols] = (
        batter_stats[count_cols]
        .fillna(0)
        .astype(int)
    )

    return batter_stats


def calculate_advanced_metrics(
    batter_stats,
    deliveries,
):
    """Calculate advanced batting metrics."""

    # Boundary %
    batter_stats["Boundary_%"] = (
        batter_stats["Boundaries"]
        .mul(100)
        .div(batter_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Balls per Boundary
    batter_stats["Balls_per_Boundary"] = (
        batter_stats["Balls"]
        .div(batter_stats["Boundaries"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Singles
    batter_stats["Singles"] = (
        deliveries[
            deliveries["batter_runs"] == 1
        ]
        .groupby("batter")
        .size()
    )

    # Doubles
    batter_stats["Doubles"] = (
        deliveries[
            deliveries["batter_runs"] == 2
        ]
        .groupby("batter")
        .size()
    )

    # Triples
    batter_stats["Triples"] = (
        deliveries[
            deliveries["batter_runs"] == 3
        ]
        .groupby("batter")
        .size()
    )

    # Convert running count columns
    count_cols = [
        "Singles",
        "Doubles",
        "Triples",
    ]

    batter_stats[count_cols] = (
        batter_stats[count_cols]
        .fillna(0)
        .astype(int)
    )

    # Boundary Runs
    batter_stats["Boundary_Runs"] = (
        batter_stats["Fours"].mul(4)
        + batter_stats["Sixes"].mul(6)
    )

    # Boundary Run %
    batter_stats["Boundary_Run_%"] = (
        batter_stats["Boundary_Runs"]
        .mul(100)
        .div(batter_stats["Runs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Rotation %
    batter_stats["Rotation_%"] = (
        (
            batter_stats["Singles"]
            + batter_stats["Doubles"]
            + batter_stats["Triples"]
        )
        .mul(100)
        .div(batter_stats["Balls"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    # Dismissal Frequency
    batter_stats["Dismissal_Frequency"] = (
        batter_stats["Balls"]
        .div(batter_stats["Outs"])
        .replace([np.inf, -np.inf], np.nan)
        .round(2)
    )

    return batter_stats