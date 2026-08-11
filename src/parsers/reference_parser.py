"""
reference_parser.py

Extracts reference metadata from Cricsheet JSON files.

Author: Yashas
Project: AI-Powered Cricket Analytics & Performance Intelligence System
"""

from __future__ import annotations

from typing import Any, Dict, List


def parse_match_reference(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> Dict[str, Any]:
    """
    Parse match reference metadata.
    """
    info = match_data.get("info", {})

    event = info.get("event", {})

    return {
        "match_id": match_id,
        "balls_per_over": info.get("balls_per_over"),
        "city": info.get("city"),
        "venue": info.get("venue"),
        "season": info.get("season"),
        "gender": info.get("gender"),
        "match_type": info.get("match_type"),
        "team_type": info.get("team_type"),
        "overs": info.get("overs"),
        "event_name": event.get("name"),
        "match_number": event.get("match_number"),
        "dates": info.get("dates", []),
        "teams": info.get("teams", []),
        "player_of_match": info.get("player_of_match", []),
    }


def parse_players(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> List[Dict[str, Any]]:
    """
    Parse team-player mapping.
    """
    info = match_data.get("info", {})

    players = info.get("players", {})

    records = []

    for team, squad in players.items():
        for player in squad:
            records.append(
                {
                    "match_id": match_id,
                    "team": team,
                    "player": player,
                }
            )

    return records


def parse_registry(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> List[Dict[str, Any]]:
    """
    Parse player registry.
    """
    info = match_data.get("info", {})

    registry = info.get("registry", {})

    people = registry.get("people", {})

    records = []

    for player, player_id in people.items():
        records.append(
            {
                "match_id": match_id,
                "player": player,
                "player_id": player_id,
            }
        )

    return records


def parse_officials(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> Dict[str, Any]:
    """
    Parse match officials.
    """
    info = match_data.get("info", {})

    officials = info.get("officials", {})

    return {
    "match_id": match_id,
    "umpires": officials.get("umpires", []),
    "tv_umpires": officials.get("tv_umpires", []),
    "match_referees": officials.get("match_referees", []),
    "reserve_umpires": officials.get("reserve_umpires", []),
}


def parse_reference(
    match_data: Dict[str, Any],
    *,
    match_id: str,
) -> Dict[str, Any]:

    return {
        "match_reference": parse_match_reference(
            match_data,
            match_id=match_id,
        ),
        "players": parse_players(
            match_data,
            match_id=match_id,
        ),
        "registry": parse_registry(
            match_data,
            match_id=match_id,
        ),
        "officials": parse_officials(
            match_data,
            match_id=match_id,
        ),
    }