import pandas as pd
import numpy as np


def calculate_innings_metrics(
    batter_stats,
    innings_summary,
):
    """Calculate innings-based batting metrics."""

    # Highest Score
    batter_stats["Highest_Score"] = (
        innings_summary
        .groupby("batter")["Innings_Runs"]
        .max()
    )

    # Fifties
    batter_stats["Fifties"] = (
        innings_summary[
            (innings_summary["Innings_Runs"] >= 50)
            &
            (innings_summary["Innings_Runs"] < 100)
        ]
        .groupby("batter")
        .size()
    )

    # Hundreds
    batter_stats["Hundreds"] = (
        innings_summary[
            innings_summary["Innings_Runs"] >= 100
        ]
        .groupby("batter")
        .size()
    )

    # Thirty Plus
    batter_stats["Thirty_Plus"] = (
        innings_summary[
            (innings_summary["Innings_Runs"] >= 30)
            &
            (innings_summary["Innings_Runs"] < 50)
        ]
        .groupby("batter")
        .size()
    )

    # Innings Played
    batter_stats["Innings"] = (
        innings_summary
        .groupby("batter")
        .size()
    )

    # Mean Score
    batter_stats["Mean_Score"] = (
        innings_summary
        .groupby("batter")["Innings_Runs"]
        .mean()
        .round(2)
    )

    # Median Score
    batter_stats["Median_Score"] = (
        innings_summary
        .groupby("batter")["Innings_Runs"]
        .median()
    )

    # Lowest Score
    batter_stats["Lowest_Score"] = (
        innings_summary
        .groupby("batter")["Innings_Runs"]
        .min()
    )

    # Standard Deviation
    batter_stats["Std_Deviation"] = (
        innings_summary
        .groupby("batter")["Innings_Runs"]
        .std()
        .fillna(0)
        .round(2)
    )

    batter_stats[
        [
            "Highest_Score",
            "Fifties",
            "Hundreds",
            "Thirty_Plus",
            "Innings",
            "Mean_Score",
            "Median_Score",
            "Lowest_Score",
            "Std_Deviation",
        ]
    ] = (
        batter_stats[
            [
                "Highest_Score",
                "Fifties",
                "Hundreds",
                "Thirty_Plus",
                "Innings",
                "Mean_Score",
                "Median_Score",
                "Lowest_Score",
                "Std_Deviation",
            ]
        ]
        .fillna(0)
    )

    batter_stats[
        [
            "Highest_Score",
            "Fifties",
            "Hundreds",
            "Thirty_Plus",
            "Innings",
            "Lowest_Score",
        ]
    ] = (
        batter_stats[
            [
                "Highest_Score",
                "Fifties",
                "Hundreds",
                "Thirty_Plus",
                "Innings",
                "Lowest_Score",
            ]
        ]
        .astype(int)
    )

    return batter_stats