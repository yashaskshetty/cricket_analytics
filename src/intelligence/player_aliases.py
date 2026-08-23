"""Curated reference table mapping well-known players' full names to
their canonical scorecard name, for natural-language queries that name
a player in full ("Virat Kohli") rather than in Cricsheet's
scorecard-abbreviated form ("V Kohli").

This is NOT derived from the dataset. Cricsheet's raw match data (see
data/raw/json/*.json -> info.registry.people) only ever carries the
abbreviated scorecard name and an opaque player ID -- no full given
name exists anywhere in the pipeline (checked directly against a raw
match file). This module is a small, manually-curated reference table
-- the same category of static reference data as
src/intelligence/bowler_styles.py's bowling-style table -- covering
well-known players, with every canonical target verified against the
real player list (src.analytics.player_analytics.list_players) before
being added here, not guessed at.

Coverage is necessarily partial and will drift as new players and
seasons are added. A full name not in this table simply isn't
resolved by alias -- the query falls through to the deterministic
router's normal "unrecognized" handling, never a guessed match. Every
lookup that uses this table (see query_router._find_players) also
re-checks the canonical target against the *current* player pool at
call time and silently ignores any alias whose target isn't present,
so a stale or scoped-out entry can never fabricate a match either.

Coverage was built from this dataset's actual top-~220 batters by
career runs and top-~180 bowlers by career wickets (both leaderboards
pulled live from src/analytics/player_analytics.py), keeping only the
entries whose full given name is confidently and correctly known --
mostly internationally capped players. Domestic players with only a
Cricsheet initial-plus-surname on record (e.g. "P Kumar", "AP Tare")
were deliberately left out rather than guessed at, per this project's
"never fabricate" rule: a wrong full-name guess would misattribute a
real person's career stats to the wrong name, which is worse than no
alias at all. Players whose Cricsheet name is already their full name
("Shubman Gill", "Yuvraj Singh", "Rashid Khan", ...) need no alias --
a direct query already resolves them via query_router._find_entities.
"""

from __future__ import annotations

# full name (lowercase, as a user would type it) -> canonical name
# exactly as it appears in the `batter`/`bowler` columns.
PLAYER_ALIASES: dict[str, str] = {
    "virat kohli": "V Kohli",
    "rohit sharma": "RG Sharma",
    "mahendra singh dhoni": "MS Dhoni",
    "david warner": "DA Warner",
    "chris gayle": "CH Gayle",
    "suresh raina": "SK Raina",
    "shane watson": "SR Watson",
    "jasprit bumrah": "JJ Bumrah",
    "andre russell": "AD Russell",
    "kieron pollard": "KA Pollard",
    "gautam gambhir": "G Gambhir",
    "shikhar dhawan": "S Dhawan",
    "lokesh rahul": "KL Rahul",
    "hardik pandya": "HH Pandya",
    "krunal pandya": "KH Pandya",
    "ravindra jadeja": "RA Jadeja",
    "yuzvendra chahal": "YS Chahal",
    "bhuvneshwar kumar": "B Kumar",
    "dwayne bravo": "DJ Bravo",
    "sunil narine": "SP Narine",
    "faf du plessis": "F du Plessis",
    "quinton de kock": "Q de Kock",
    "jos buttler": "JC Buttler",
    "glenn maxwell": "GJ Maxwell",
    "ben stokes": "BA Stokes",
    "trent boult": "TA Boult",
    "ajinkya rahane": "AM Rahane",
    "manish pandey": "MK Pandey",
    "robin uthappa": "RV Uthappa",
    "dinesh karthik": "KD Karthik",
    "ambati rayudu": "AT Rayudu",
    "umesh yadav": "UT Yadav",
    "ravichandran ashwin": "R Ashwin",
    "virender sehwag": "V Sehwag",
    "adam gilchrist": "AC Gilchrist",
    "matthew hayden": "ML Hayden",
    "sachin tendulkar": "SR Tendulkar",
    "rahul dravid": "R Dravid",
    "brendon mccullum": "BB McCullum",
    "shane warne": "SK Warne",
    "anrich nortje": "A Nortje",
    "kagiso rabada": "K Rabada",
    "david miller": "DA Miller",
    "heinrich klaasen": "H Klaasen",
    "travis head": "TM Head",
    "liam livingstone": "LS Livingstone",
    "shreyas iyer": "SS Iyer",
    "sanju samson": "SV Samson",
    "prithvi shaw": "PP Shaw",
    "devdutt padikkal": "D Padikkal",
    "deepak hooda": "DJ Hooda",
    # -- Additional batters, verified against the real top-~220-by-runs leaderboard --
    "suryakumar yadav": "SA Yadav",
    "rishabh pant": "RR Pant",
    "yusuf pathan": "YK Pathan",
    "nitish rana": "N Rana",
    "wriddhiman saha": "WP Saha",
    "ruturaj gaikwad": "RD Gaikwad",
    "mayank agarwal": "MA Agarwal",
    "murali vijay": "M Vijay",
    "yashasvi jaiswal": "YBK Jaiswal",
    "nicholas pooran": "N Pooran",
    "steve smith": "SPD Smith",
    "steven smith": "SPD Smith",
    "shaun marsh": "SE Marsh",
    "jacques kallis": "JH Kallis",
    "dwayne smith": "DR Smith",
    "kane williamson": "KS Williamson",
    "aaron finch": "AJ Finch",
    "mike hussey": "MEK Hussey",
    "michael hussey": "MEK Hussey",
    "karun nair": "KK Nair",
    "kumar sangakkara": "KC Sangakkara",
    "jonny bairstow": "JM Bairstow",
    "aiden markram": "AK Markram",
    "rajat patidar": "RM Patidar",
    "shimron hetmyer": "SO Hetmyer",
    "sourav ganguly": "SC Ganguly",
    "chris lynn": "CA Lynn",
    "david hussey": "DJ Hussey",
    "phil salt": "PD Salt",
    "kedar jadhav": "KM Jadhav",
    "moeen ali": "MM Ali",
    "tillakaratne dilshan": "TM Dilshan",
    "irfan pathan": "IK Pathan",
    "devon conway": "DP Conway",
    "lendl simmons": "LMP Simmons",
    "kevin pietersen": "KP Pietersen",
    "sam curran": "SM Curran",
    "andrew symonds": "A Symonds",
    "cameron white": "CL White",
    "herschelle gibbs": "HH Gibbs",
    "sanath jayasuriya": "ST Jayasuriya",
    "graeme smith": "GC Smith",
    "angelo mathews": "AD Mathews",
    "jason roy": "JJ Roy",
    "will jacks": "WG Jacks",
    "hashim amla": "HM Amla",
    "corey anderson": "CJ Anderson",
    "ravi bopara": "RS Bopara",
    "sam billings": "SW Billings",
    "mark boucher": "MV Boucher",
    "cheteshwar pujara": "CA Pujara",
    "amit mishra": "A Mishra",
    "daryl mitchell": "DJ Mitchell",
    "jofra archer": "JC Archer",
    "jason holder": "JO Holder",
    "mohammad kaif": "M Kaif",
    # -- Additional bowlers, verified against the real top-~180-by-wickets leaderboard --
    "lasith malinga": "SL Malinga",
    "jaydev unadkat": "JD Unadkat",
    "varun chakravarthy": "CV Varun",
    "ashish nehra": "A Nehra",
    "zaheer khan": "Z Khan",
    "dale steyn": "DW Steyn",
    "deepak chahar": "DL Chahar",
    "ishant sharma": "I Sharma",
    "morne morkel": "M Morkel",
    "lakshmipathy balaji": "L Balaji",
    "mitchell starc": "MA Starc",
    "rahul chahar": "RD Chahar",
    "josh hazlewood": "JR Hazlewood",
    "mitchell mcclenaghan": "MJ McClenaghan",
    "ashok dinda": "AB Dinda",
    "muttiah muralitharan": "M Muralitharan",
    "mitchell johnson": "MG Johnson",
    "tushar deshpande": "TU Deshpande",
    "shreyas gopal": "S Gopal",
    "tim southee": "TG Southee",
    "anil kumble": "A Kumble",
    "ryan harris": "RJ Harris",
    "marco jansen": "M Jansen",
    "lungi ngidi": "L Ngidi",
    "andrew tye": "AJ Tye",
    "doug bollinger": "DE Bollinger",
    "mayank markande": "M Markande",
    "wayne parnell": "WD Parnell",
    "adam zampa": "A Zampa",
    "murali kartik": "M Kartik",
    "chris jordan": "CJ Jordan",
    "chris woakes": "CR Woakes",
    "mitchell santner": "MJ Santner",
    "ajit agarkar": "AB Agarkar",
    "daniel vettori": "DL Vettori",
    "pravin tambe": "PV Tambe",
    "brett lee": "B Lee",
    "brad hogg": "GB Hogg",
    "shaun tait": "SW Tait",
    "ben hilfenhaus": "BW Hilfenhaus",
    "dhawal kulkarni": "DS Kulkarni",
    "chris morris": "CH Morris",
    "pat cummins": "PJ Cummins",
    "piyush chawla": "PP Chawla",
    "prasidh krishna": "M Prasidh Krishna",
}
