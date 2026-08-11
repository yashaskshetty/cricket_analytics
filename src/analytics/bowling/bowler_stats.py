import pandas as pd

from bowling_base import calculate_basic_bowling_stats
from bowling_advanced import calculate_bowling_advanced_metrics
from bowling_innings import calculate_bowling_innings_analysis
from bowling_phase import calculate_phase_analysis
from bowling_context import calculate_context_analysis
from bowling_consistency import calculate_consistency_analysis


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
        "data/processed/deliveries_cleaned.csv",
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
        "data/processed/bowler_stats.csv",
    )

    print(
        "bowler_stats.csv saved successfully!"
    )


if __name__ == "__main__":
    main()