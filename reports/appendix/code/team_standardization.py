        result["officials"] = result[official_columns].apply(
            lambda row: LIST_SEPARATOR.join(
                str(value) for value in row if pd.notna(value)
            )
            or pd.NA,
            axis=1,
        )

    for required in (
        "country",
        "team1_players",
        "team2_players",
        "registry_ids",
        "super_over",
        "target_runs",
        "target_overs",
    ):
        if required not in result.columns:
            result[required] = pd.NA
    return result


def add_delivery_aliases(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Add canonical delivery names expected by downstream modules."""
    result = deliveries.copy()
    aliases = {
