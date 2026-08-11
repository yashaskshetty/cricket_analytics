import pandas as pd
import numpy as np


def calculate_bowling_advanced_metrics(
    bowler_stats,
):
    """Calculate rate-based bowling metrics from basic counting stats.

    Expects columns produced by bowling_base.calculate_basic_bowling_stats:
    Wickets, Balls, Runs_Conceded, Dot_Balls.
    """

    bowler_stats = bowler_stats.copy()

    bowler_stats["Overs"] = (
        bowler_stats["Balls"] / 6
    ).round(1)

    bowler_stats["Economy"] = np.where(
        bowler_stats["Balls"] > 0,
        (bowler_stats["Runs_Conceded"] * 6) / bowler_stats["Balls"],
        0,
    ).round(2)

    bowler_stats["Bowling_Average"] = np.where(
        bowler_stats["Wickets"] > 0,
        bowler_stats["Runs_Conceded"] / bowler_stats["Wickets"],
        np.nan,
    )
    bowler_stats["Bowling_Average"] = bowler_stats["Bowling_Average"].round(2)

    bowler_stats["Strike_Rate"] = np.where(
        bowler_stats["Wickets"] > 0,
        bowler_stats["Balls"] / bowler_stats["Wickets"],
        np.nan,
    )
    bowler_stats["Strike_Rate"] = bowler_stats["Strike_Rate"].round(2)

    bowler_stats["Dot_Ball_Percentage"] = np.where(
        bowler_stats["Balls"] > 0,
        (bowler_stats["Dot_Balls"] / bowler_stats["Balls"]) * 100,
        0,
    ).round(2)

    return bowler_stats