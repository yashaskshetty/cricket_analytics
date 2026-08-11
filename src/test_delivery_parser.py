import json
from pathlib import Path

from parsers.delivery_parser import parse_deliveries


json_file = Path("data/raw/json/335982.json")

with open(json_file, "r", encoding="utf-8") as f:
    match_data = json.load(f)

records = parse_deliveries(
    match_data=match_data,
    match_id="335982",
    file_name=json_file.name,
)

print(f"Total deliveries: {len(records)}")

print("\nFirst record:")
print(records[0])

print("\nLast record:")
print(records[-1])

print(f"Total deliveries: {len(records)}")

print(f"Legal deliveries: {sum(r['is_legal_delivery'] for r in records)}")

print(f"Wickets: {sum(r['is_wicket'] for r in records)}")

print(f"Boundaries: {sum(r['is_boundary'] for r in records)}")

print(f"Dot balls: {sum(r['is_dot_ball'] for r in records)}")