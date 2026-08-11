import pandas as pd
import numpy as np


def calculate_consistency_metrics(
    innings_summary,
):
    """Calculate bowling consistency metrics."""

    consistency = (
        innings_summary.groupby("bowler")
        .agg(
            Mean_Wickets=(
                "Wickets",
                "mean",
            ),
            Median_Wickets=(
                "Wickets",
                "median",
            ),
            Std_Deviation=(
                "Wickets",
                "std",
            ),
        )
        .fillna(0)
    )

    consistency["Coefficient_of_Variation"] = np.where(
        consistency["Mean_Wickets"] > 0,
        (
            consistency["Std_Deviation"]
            / consistency["Mean_Wickets"]
        )
        * 100,
        0,
    )

    consistency = consistency.round(2)

    return consistency


def calculate_conversion_metrics(
    innings_summary,
):
    """Calculate wicket haul percentages."""

    conversion = (
        innings_summary.groupby("bowler")
        .agg(
            Innings=(
                "match_id",
                "count",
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
    )

    conversion["Three_Wicket_Haul_Percentage"] = np.where(
        conversion["Innings"] > 0,
        (
            conversion["Three_Wicket_Hauls"]
            / conversion["Innings"]
        )
        * 100,
        0,
    )

    conversion["Four_Wicket_Haul_Percentage"] = np.where(
        conversion["Innings"] > 0,
        (
            conversion["Four_Wicket_Hauls"]
            / conversion["Innings"]
        )
        * 100,
        0,
    )

    conversion["Five_Wicket_Haul_Percentage"] = np.where(
        conversion["Innings"] > 0,
        (
            conversion["Five_Wicket_Hauls"]
            / conversion["Innings"]
        )
        * 100,
        0,
    )

    conversion = conversion.round(2)

    return conversion


def calculate_consistency_analysis(
    bowler_stats,
    innings_summary,
):
    """Merge bowling consistency metrics."""

    consistency = calculate_consistency_metrics(
        innings_summary,
    )

    conversion = calculate_conversion_metrics(
        innings_summary,
    )

    consistency = consistency.merge(
        conversion,
        left_index=True,
        right_index=True,
        how="left",
    )

    bowler_stats = bowler_stats.merge(
        consistency,
        left_index=True,
        right_index=True,
        how="left",
    )

    return bowler_stats