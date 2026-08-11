    ball_stats = (
        deliveries
        .groupby("batter")
        .agg(
            runs=("batter_runs", "sum"),
            balls=("is_legal_delivery", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot_ball", "sum"),
        )
        .reset_index()
    )

    # -----------------------------
    # Innings-level statistics
    # -----------------------------

    innings_stats = (
        deliveries
        .groupby(
            ["match_id", "inning", "batter"],
            as_index=False,
        )
        .agg(
            runs=("batter_runs", "sum"),
            out=("player_out", lambda x: x.notna().any()),
        )
    )

    player_innings = (
        innings_stats
