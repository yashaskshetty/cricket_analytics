"""Curated reference table mapping well-known bowlers to their bowling
style, for "which bowler type does X struggle against" style queries.

This is NOT derived from ball-by-ball data. Cricsheet's raw deliveries
carry player names only -- no bowling-arm or bowling-type metadata
exists anywhere in the pipeline (checked directly: neither
deliveries_cleaned.csv nor matches_cleaned.csv has any such column).
This module is a small, manually-curated reference table -- the same
category of static reference data as the team-name-standardization
mapping elsewhere in this pipeline -- covering the ~110 most-bowled
bowlers in this dataset (verified against the real bowling leaderboard,
not guessed at). Every statistic computed from this categorization
(runs, balls, dismissals, economy) still comes entirely from real
deliveries; only the category LABEL is external reference data.

Coverage is necessarily partial. Any analysis using this table must
report what fraction of the player's relevant balls were against a
categorized bowler (see player_analytics.batting_vs_bowler_category),
so it is never presented as if it covers a whole career. Names not in
this table are simply excluded, never guessed.
"""

from __future__ import annotations

# name (exactly as it appears in the `bowler` column) -> (arm, pace_or_spin, subtype)
BOWLER_STYLES: dict[str, tuple[str, str, str]] = {
    "R Ashwin": ("Right", "Spin", "Right-arm Off Spin"),
    "SP Narine": ("Right", "Spin", "Right-arm Off Spin"),
    "B Kumar": ("Right", "Pace", "Right-arm Medium-fast"),
    "RA Jadeja": ("Left", "Spin", "Left-arm Orthodox"),
    "YS Chahal": ("Right", "Spin", "Right-arm Leg Spin"),
    "PP Chawla": ("Right", "Spin", "Right-arm Leg Spin"),
    "JJ Bumrah": ("Right", "Pace", "Right-arm Fast"),
    "AR Patel": ("Left", "Spin", "Left-arm Orthodox"),
    "Rashid Khan": ("Right", "Spin", "Right-arm Leg Spin"),
    "Harbhajan Singh": ("Right", "Spin", "Right-arm Off Spin"),
    "A Mishra": ("Right", "Spin", "Right-arm Leg Spin"),
    "Sandeep Sharma": ("Right", "Pace", "Right-arm Medium-fast"),
    "DJ Bravo": ("Right", "Pace", "Right-arm Medium-fast"),
    "UT Yadav": ("Right", "Pace", "Right-arm Fast"),
    "Mohammed Shami": ("Right", "Pace", "Right-arm Fast-medium"),
    "SL Malinga": ("Right", "Pace", "Right-arm Fast"),
    "TA Boult": ("Left", "Pace", "Left-arm Fast-medium"),
    "KH Pandya": ("Left", "Spin", "Left-arm Orthodox"),
    "Mohammed Siraj": ("Right", "Pace", "Right-arm Fast-medium"),
    "P Kumar": ("Right", "Pace", "Right-arm Medium"),
    "HV Patel": ("Right", "Pace", "Right-arm Medium-fast"),
    "I Sharma": ("Right", "Pace", "Right-arm Fast-medium"),
    "MM Sharma": ("Right", "Pace", "Right-arm Medium-fast"),
    "JD Unadkat": ("Left", "Pace", "Left-arm Medium-fast"),
    "K Rabada": ("Right", "Pace", "Right-arm Fast"),
    "Kuldeep Yadav": ("Left", "Spin", "Left-arm Chinaman"),
    "SN Thakur": ("Right", "Pace", "Right-arm Medium-fast"),
    "Z Khan": ("Left", "Pace", "Left-arm Fast-medium"),
    "DW Steyn": ("Right", "Pace", "Right-arm Fast"),
    "CV Varun": ("Right", "Spin", "Right-arm Mystery Spin"),
    "R Vinay Kumar": ("Right", "Pace", "Right-arm Medium-fast"),
    "DL Chahar": ("Right", "Pace", "Right-arm Medium"),
    "IK Pathan": ("Left", "Pace", "Left-arm Medium-fast"),
    "Arshdeep Singh": ("Left", "Pace", "Left-arm Medium-fast"),
    "SR Watson": ("Right", "Pace", "Right-arm Fast-medium"),
    "A Nehra": ("Left", "Pace", "Left-arm Fast-medium"),
    "PP Ojha": ("Left", "Spin", "Left-arm Orthodox"),
    "PJ Cummins": ("Right", "Pace", "Right-arm Fast"),
    "AD Russell": ("Right", "Pace", "Right-arm Fast-medium"),
    "Ravi Bishnoi": ("Right", "Spin", "Right-arm Leg Spin"),
    "DS Kulkarni": ("Right", "Pace", "Right-arm Medium-fast"),
    "RP Singh": ("Left", "Pace", "Left-arm Medium-fast"),
    "Avesh Khan": ("Right", "Pace", "Right-arm Fast-medium"),
    "HH Pandya": ("Right", "Pace", "Right-arm Medium-fast"),
    "JH Kallis": ("Right", "Pace", "Right-arm Medium-fast"),
    "M Prasidh Krishna": ("Right", "Pace", "Right-arm Fast"),
    "CH Morris": ("Right", "Pace", "Right-arm Fast-medium"),
    "JA Morkel": ("Right", "Pace", "Right-arm Medium-fast"),
    "RD Chahar": ("Right", "Spin", "Right-arm Leg Spin"),
    "KK Ahmed": ("Left", "Pace", "Left-arm Medium-fast"),
    "M Morkel": ("Right", "Pace", "Right-arm Fast"),
    "KV Sharma": ("Right", "Spin", "Right-arm Leg Spin"),
    "JC Archer": ("Right", "Pace", "Right-arm Fast"),
    "T Natarajan": ("Left", "Pace", "Left-arm Medium-fast"),
    "M Muralitharan": ("Right", "Spin", "Right-arm Off Spin"),
    "AB Dinda": ("Right", "Pace", "Right-arm Medium-fast"),
    "L Balaji": ("Right", "Pace", "Right-arm Medium-fast"),
    "KA Pollard": ("Right", "Pace", "Right-arm Medium"),
    "Shakib Al Hasan": ("Left", "Spin", "Left-arm Orthodox"),
    "S Nadeem": ("Left", "Spin", "Left-arm Orthodox"),
    "Mustafizur Rahman": ("Left", "Pace", "Left-arm Medium-fast"),
    "MM Patel": ("Right", "Pace", "Right-arm Fast-medium"),
    "Imran Tahir": ("Right", "Spin", "Right-arm Leg Spin"),
    "MJ McClenaghan": ("Left", "Pace", "Left-arm Fast-medium"),
    "SM Curran": ("Left", "Pace", "Left-arm Medium-fast"),
    "JP Faulkner": ("Left", "Pace", "Left-arm Medium-fast"),
    "MG Johnson": ("Left", "Pace", "Left-arm Fast"),
    "JO Holder": ("Right", "Pace", "Right-arm Fast-medium"),
    "S Kaul": ("Right", "Pace", "Right-arm Medium-fast"),
    "TG Southee": ("Right", "Pace", "Right-arm Fast-medium"),
    "MA Starc": ("Left", "Pace", "Left-arm Fast"),
    "SK Warne": ("Right", "Spin", "Right-arm Leg Spin"),
    "JR Hazlewood": ("Right", "Pace", "Right-arm Fast-medium"),
    "Washington Sundar": ("Right", "Spin", "Right-arm Off Spin"),
    "M Kartik": ("Left", "Spin", "Left-arm Orthodox"),
    "YK Pathan": ("Right", "Spin", "Right-arm Off Spin"),
    "A Nortje": ("Right", "Pace", "Right-arm Fast"),
    "TU Deshpande": ("Right", "Pace", "Right-arm Medium-fast"),
    "Noor Ahmad": ("Left", "Spin", "Left-arm Chinaman"),
    "LH Ferguson": ("Right", "Pace", "Right-arm Fast"),
    "GJ Maxwell": ("Right", "Spin", "Right-arm Off Spin"),
    "M Jansen": ("Left", "Pace", "Left-arm Fast-medium"),
    "VR Aaron": ("Right", "Pace", "Right-arm Fast"),
    "S Gopal": ("Right", "Spin", "Right-arm Leg Spin"),
    "A Kumble": ("Right", "Spin", "Right-arm Leg Spin"),
    "MP Stoinis": ("Right", "Pace", "Right-arm Medium-fast"),
    "Iqbal Abdulla": ("Left", "Spin", "Left-arm Orthodox"),
    "SK Raina": ("Right", "Spin", "Right-arm Off Spin"),
    "MS Gony": ("Right", "Pace", "Right-arm Medium-fast"),
    "DT Christian": ("Right", "Pace", "Right-arm Medium-fast"),
    "S Sreesanth": ("Right", "Pace", "Right-arm Fast-medium"),
    "M Theekshana": ("Right", "Spin", "Right-arm Off Spin"),
    "B Lee": ("Right", "Pace", "Right-arm Fast"),
    "Yash Dayal": ("Left", "Pace", "Left-arm Medium-fast"),
    "Yuvraj Singh": ("Left", "Spin", "Left-arm Orthodox"),
    "Harpreet Brar": ("Left", "Spin", "Left-arm Orthodox"),
    "NM Coulter-Nile": ("Right", "Pace", "Right-arm Fast-medium"),
    "PJ Sangwan": ("Left", "Pace", "Left-arm Medium-fast"),
    "MM Ali": ("Right", "Spin", "Right-arm Off Spin"),
    "R Tewatia": ("Right", "Spin", "Right-arm Leg Spin"),
    "RJ Harris": ("Right", "Pace", "Right-arm Fast-medium"),
    "Mukesh Kumar": ("Right", "Pace", "Right-arm Medium-fast"),
    "Suyash Sharma": ("Right", "Spin", "Right-arm Leg Spin"),
    "PWH de Silva": ("Right", "Spin", "Right-arm Leg Spin"),
    "AD Mathews": ("Right", "Pace", "Right-arm Medium"),
    "AB Agarkar": ("Right", "Pace", "Right-arm Fast-medium"),
    "DL Vettori": ("Left", "Spin", "Left-arm Orthodox"),
    "S Aravind": ("Left", "Pace", "Left-arm Medium-fast"),
    "M Markande": ("Right", "Spin", "Right-arm Leg Spin"),
    "P Awana": ("Right", "Pace", "Right-arm Medium-fast"),
    "Kartik Tyagi": ("Right", "Pace", "Right-arm Fast-medium"),
    "WD Parnell": ("Left", "Pace", "Left-arm Medium-fast"),
    "P Negi": ("Left", "Spin", "Left-arm Orthodox"),
}


def style_label(bowler: str) -> str | None:
    """Human-readable style label (e.g. "Left-arm Orthodox"), or None if
    this bowler isn't in the curated table."""
    entry = BOWLER_STYLES.get(bowler)
    return entry[2] if entry else None


def broad_category(bowler: str) -> str | None:
    """Coarse "Pace" / "Spin" label, or None if not in the curated table."""
    entry = BOWLER_STYLES.get(bowler)
    return entry[1] if entry else None


def arm(bowler: str) -> str | None:
    """"Left" / "Right", or None if not in the curated table."""
    entry = BOWLER_STYLES.get(bowler)
    return entry[0] if entry else None
