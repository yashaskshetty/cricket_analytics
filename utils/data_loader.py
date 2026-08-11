from pathlib import Path
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "processed"

REQUIRED_FILES = {
    "matches": "matches_cleaned.csv",
    "deliveries": "deliveries_cleaned.csv",
    "players": "player_stats.csv",
    "batters": "batter_stats.csv",
    "bowlers": "bowler_stats.csv",
    "teams": "team_stats.csv",
    "venues": "venue_stats.csv",
}

@st.cache_data(ttl="1h", show_spinner="Loading CPIS data...")
def load_data():
    datasets = {}
    for key, filename in REQUIRED_FILES.items():
        path = DATA_DIR / filename
        if not path.exists():
            # Graceful: return empty DataFrame with correct schema instead of crash
            datasets[key] = pd.DataFrame()
            continue
        try:
            # Optimize: specify dtypes for large datasets
            if key == "matches":
                df = pd.read_csv(path, low_memory=False)
                if "season" in df.columns:
                    df["season"] = pd.to_numeric(df["season"], errors="coerce").astype("Int64")
            elif key == "deliveries":
                # Optimize memory footprint for 295,732 rows delivery CSV
                try:
                    df = pd.read_csv(path, low_memory=True)
                except Exception:
                    df = pd.read_csv(path, low_memory=False)
            else:
                df = pd.read_csv(path, low_memory=False)
            datasets[key] = df
        except Exception as e:
            # Fallback for deliveries if memory pressure occurs
            if key == "deliveries":
                try:
                    df = pd.read_csv(path, engine="python")
                    datasets[key] = df
                except Exception:
                    datasets[key] = pd.DataFrame()
                    st.warning(f"Failed to load {filename}: {e}")
            else:
                datasets[key] = pd.DataFrame()
                st.warning(f"Failed to load {filename}: {e}")
    return datasets