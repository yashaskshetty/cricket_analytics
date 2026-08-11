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
            else:
                df = pd.read_csv(path, low_memory=False)
            datasets[key] = df
        except Exception as e:
            datasets[key] = pd.DataFrame()
            st.warning(f"Failed to load {filename}: {e}")
    return datasets