"""
match_parser.py

Extracts match-level metadata from Cricsheet JSON files.

Author: Yashas
Project: AI-Powered Cricket Analytics & Performance Intelligence System
"""

from __future__ import annotations

from typing import Any, Dict, Iterable

LIST_SEPARATOR = " | "


def _join(values: Iterable[Any]) -> str | None:
    """Join a Cricsheet list field into a stable, human-readable string.

    Cricsheet stores several match fields (dates, umpires, officials, teams)
    as JSON arrays even when analytics code needs a flat scalar. Without this
    join, pandas serializes the raw list object to CSV as its Python repr
    (e.g. "['A Deshmukh']"), which is unreadable and unparsable downstream.
    """
    items = [str(value) for value in (values or []) if value not in (None, "")]
    return LIST_SEPARATOR.join(items) if items else None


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
    dates = info.get("dates", [])
    umpires = officials.get("umpires", [])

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
        "date": dates[0] if dates else None,
        "dates": _join(dates),
        "city": info.get("city"),
        "venue": info.get("venue"),

        # Match Format
        "match_type": info.get("match_type"),
        "gender": info.get("gender"),
        "team_type": info.get("team_type"),
        "balls_per_over": info.get("balls_per_over"),
        "scheduled_overs": info.get("overs"),

        # Teams
        "team1": teams[0] if len(teams) > 0 else None,
        "team2": teams[1] if len(teams) > 1 else None,
        "teams": _join(teams),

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
        "player_of_match": _join(info.get("player_of_match", [])),

        # Event
        "event_name": event.get("name"),
        "event_match_number": event.get("match_number"),
        "event_stage": event.get("stage"),

        # Officials
        "umpire1": umpires[0] if len(umpires) > 0 else None,
        "umpire2": umpires[1] if len(umpires) > 1 else None,
        "tv_umpires": _join(officials.get("tv_umpires", [])),
        "match_referees": _join(officials.get("match_referees", [])),
        "reserve_umpires": _join(officials.get("reserve_umpires", [])),
    }