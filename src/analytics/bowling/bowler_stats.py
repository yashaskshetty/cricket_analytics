from pathlib import Path

import pandas as pd

from analytics.bowling.bowling_base import calculate_basic_bowling_stats
from analytics.bowling.bowling_advanced import calculate_bowling_advanced_metrics
from analytics.bowling.bowling_innings import calculate_bowling_innings_analysis
from analytics.bowling.bowling_phase import calculate_phase_analysis
from analytics.bowling.bowling_consistency import calculate_consistency_analysis

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DELIVERIES_PATH = PROJECT_ROOT / "data" / "processed" / "deliveries_cleaned.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "bowler_stats.csv"


def calculate_bowling_analysis(
    deliveries,
):
    """Run complete bowling analysis pipeline."""

    # Basic statistics
    bowler_stats = (
        calculate_basic_bowling_stats(
            deliveries,
        )
    )

    # Advanced metrics
    bowler_stats = (
        calculate_bowling_advanced_metrics(
            bowler_stats,
        )
    )

    # Innings analysis
    (
        bowler_stats,
        innings_summary,
    ) = calculate_bowling_innings_analysis(
        bowler_stats,
        deliveries,
    )

    # Phase analysis
    bowler_stats = (
        calculate_phase_analysis(
            bowler_stats,
            deliveries,
        )
    )

    # Context analysis
    # (Enable only if your dataset contains the required columns)
    # bowler_stats = (
    #     calculate_context_analysis(
    #         bowler_stats,
    #         deliveries,
    #     )
    # )

    # Consistency analysis
    bowler_stats = (
        calculate_consistency_analysis(
            bowler_stats,
            innings_summary,
        )
    )

    return bowler_stats


def main():

    deliveries = pd.read_csv(
        DELIVERIES_PATH,
        dtype={
            "fielder_2": "string",
            "fielder_3": "string",
        },
    )

    bowler_stats = (
        calculate_bowling_analysis(
            deliveries,
        )
    )

    bowler_stats = bowler_stats.sort_values(
        by="Wickets",
        ascending=False,
    )

    bowler_stats.to_csv(
        OUTPUT_PATH,
    )

    print(
        f"{OUTPUT_PATH.name} saved successfully!"
    )


if __name__ == "__main__":
    main()