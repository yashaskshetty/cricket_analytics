from analytics.batting.batting_base import (
    load_data,
    calculate_base_metrics,
    build_innings_summary,
)

from analytics.batting.batting_innings import (
    calculate_innings_metrics,
)

from batting_advanced import (
    calculate_batting_metrics,
    calculate_advanced_metrics,
)

from analytics.batting.batting_phase import (
    calculate_phase_metrics,
)
def save_results(batter_stats):
    """Save batter statistics."""

    print("\nBatter Statistics Preview")
    print(batter_stats.head(10))

    batter_stats.to_csv(
        "data/processed/batter_stats.csv"
    )

    print("\n✓ Batter statistics saved successfully.")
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


    save_results(
        batter_stats
    )


if __name__ == "__main__":
    main()