from pathlib import Path

from analytics.batting.batting_base import (
    calculate_base_metrics,
    build_innings_summary,
)

from analytics.batting.batting_innings import (
    calculate_innings_metrics,
)

from analytics.batting.batting_advanced import (
    calculate_batting_metrics,
    calculate_advanced_metrics,
)

from analytics.batting.batting_phase import (
    calculate_phase_metrics,
)

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DELIVERIES_PATH = PROJECT_ROOT / "data" / "processed" / "deliveries_cleaned.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "batter_stats.csv"


def load_data():
    """Load processed delivery data."""

    deliveries = pd.read_csv(
        DELIVERIES_PATH,
        low_memory=False,
    )

    print(f"Loaded {len(deliveries)} deliveries.")

    return deliveries


def save_results(batter_stats):
    """Save batter statistics."""

    print("\nBatter Statistics Preview")
    print(batter_stats.head(10))

    batter_stats.to_csv(
        OUTPUT_PATH
    )

    print("\nBatter statistics saved successfully.")
    print(f"Total Batters: {len(batter_stats)}")


def main():

    deliveries = load_data()

    batter_stats = calculate_base_metrics(
        deliveries
    )

    innings_summary = build_innings_summary(
        deliveries
    )

    batter_stats = calculate_innings_metrics(
        batter_stats,
        innings_summary,
    )

    batter_stats = calculate_batting_metrics(
        batter_stats,
        innings_summary,
    )

    batter_stats = calculate_advanced_metrics(
        batter_stats,
        deliveries,
    )

    batter_stats = calculate_phase_metrics(
        batter_stats,
        deliveries,
    )

    save_results(
        batter_stats
    )


if __name__ == "__main__":
    main()
