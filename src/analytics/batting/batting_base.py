import pandas as pd
import numpy as np


def load_data():
    """Load processed delivery data."""

    deliveries = pd.read_csv(
        "data/processed/deliveries_cleaned.csv",
        low_memory=False,
    )

    print(f"Loaded {len(deliveries)} deliveries.")

    return deliveries


def calculate_base_metrics(deliveries):
    """Calculate basic batting statistics."""

    runs = (
        deliveries
        .groupby("batter")["batter_runs"]
        .sum()
    )

    balls = (
        deliveries[
            deliveries["is_legal_delivery"] == 1
        ]
        .groupby("batter")
        .size()
    )

    innings = (
        deliveries[
            ["match_id", "inning", "batter"]
        ]
        .drop_duplicates()
        .groupby("batter")
        .size()
    )

    outs = (
        deliveries[
            deliveries["player_out"] == deliveries["batter"]
        ]
        .groupby("batter")
        .size()
    )

    batter_stats = (
        pd.DataFrame({
            "Runs": runs,
            "Balls": balls,
            "Innings": innings,
            "Outs": outs,
        })
        .fillna(0)
    )

    count_cols = ["Runs", "Balls", "Innings", "Outs"]
    batter_stats[count_cols] = batter_stats[count_cols].astype(int)

    batter_stats["Not_Outs"] = (
        batter_stats["Innings"] -
        batter_stats["Outs"]
    )

    return batter_stats


def build_innings_summary(deliveries):
    """Create one record per batting innings."""

    innings_summary = (
        deliveries
        .groupby(
            ["match_id", "inning", "batter"],
            as_index=False
        )
        .agg(
            Innings_Runs=("batter_runs", "sum"),
            Balls=("is_legal_delivery", "sum"),
            Fours=("is_four", "sum"),
            Sixes=("is_six", "sum"),
            Dot_Balls=("is_dot_ball", "sum"),
        )
    )

    return innings_summary