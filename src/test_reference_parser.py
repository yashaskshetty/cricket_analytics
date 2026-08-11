import json

from parsers.reference_parser import (
    parse_match_reference,
    parse_players,
    parse_registry,
    parse_officials,
    parse_reference,
)

JSON_FILE = "data/raw/json/335982.json"


with open(JSON_FILE, "r", encoding="utf-8") as f:
    match_data = json.load(f)

print("=" * 60)
print("MATCH REFERENCE")
print("=" * 60)
print(parse_match_reference(match_data))

print("\n")

print("=" * 60)
print("PLAYERS")
print("=" * 60)

players = parse_players(match_data)

print(f"Total Players: {len(players)}")
print(players[:5])

print("\n")

print("=" * 60)
print("REGISTRY")
print("=" * 60)

registry = parse_registry(match_data)

print(f"Registry Records: {len(registry)}")
print(registry[:5])

print("\n")

print("=" * 60)
print("OFFICIALS")
print("=" * 60)

print(parse_officials(match_data))

print("\n")

print("=" * 60)
print("FULL REFERENCE")
print("=" * 60)

reference = parse_reference(match_data)

print(reference.keys())