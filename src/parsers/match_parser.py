"""
match_parser.py

Extracts match-level metadata from Cricsheet JSON files.

Author: Yashas
Project: AI-Powered Cricket Analytics & Performance Intelligence System
"""

from __future__ import annotations

from typing import Any, Dict


def parse_match(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> Dict[str, Any]:
    """
    Parse match-level metadata from a Cricsheet JSON file.

    Parameters
    ----------
    match_data : dict
        Parsed Cricsheet JSON.

    match_id : str
        Unique match identifier.

    Returns
    -------
    dict
        Flattened match metadata.
    """

    meta = match_data.get("meta", {})
    info = match_data.get("info", {})

    event = info.get("event", {})
    toss = info.get("toss", {})
    outcome = info.get("outcome", {})
    officials = info.get("officials", {})

    teams = info.get("teams", [])

    # -----------------------------
    # Match Result
    # -----------------------------
    winner = outcome.get("winner")

    result = outcome.get("result")

    result_type = None
    result_margin = None

    if "by" in outcome:

        by = outcome.get("by", {})

        if "runs" in by:
            result_type = "runs"
            result_margin = by.get("runs")

        elif "wickets" in by:
            result_type = "wickets"
            result_margin = by.get("wickets")

    # -----------------------------
    # Return Record
    # -----------------------------
    return {

        # Match Identifier
        "match_id": match_id,

        # Meta Information
        "data_version": meta.get("data_version"),
        "created": meta.get("created"),
        "revision": meta.get("revision"),

        # Basic Match Information
        "season": info.get("season"),
        "dates": info.get("dates", []),
        "city": info.get("city"),
        "venue": info.get("venue"),

        # Match Format
        "match_type": info.get("match_type"),
        "gender": info.get("gender"),
        "team_type": info.get("team_type"),
        "balls_per_over": info.get("balls_per_over"),
        "overs": info.get("overs"),

        # Teams
        "team1": teams[0] if len(teams) > 0 else None,
        "team2": teams[1] if len(teams) > 1 else None,

        # Toss
        "toss_winner": toss.get("winner"),
        "toss_decision": toss.get("decision"),

        # Match Result
        "winner": winner,
        "result": result,
        "result_type": result_type,
        "result_margin": result_margin,
        "outcome_method": outcome.get("method"),
        "eliminator": outcome.get("eliminator"),

        # Awards
        "player_of_match": info.get("player_of_match", []),

        # Event
        "event_name": event.get("name"),
        "match_number": event.get("match_number"),
        "stage": event.get("stage"),

        # Officials
        "umpires": officials.get("umpires", []),
        "tv_umpires": officials.get("tv_umpires", []),
        "match_referees": officials.get("match_referees", []),
        "reserve_umpires": officials.get("reserve_umpires", []),
    }