import argparse
import json
import os
import numpy as np
import pandas as pd
import requests

LAKES_FILE = "hyderabad_lakes.json"
DATA_DIR = "data"


def load_lakes() -> dict:
    with open(LAKES_FILE, "r", encoding="utf-8") as f:
        lakes = json.load(f)
    return {lake["id"]: lake for lake in lakes}


def find_s2_csv(lake_id: str) -> str | None:
    candidates = [
        os.path.join(DATA_DIR, f"{lake_id}_s2.csv"),
        f"{lake_id}_s2.csv",
    ]
    if lake_id == "hussain_sagar":
        candidates.append("hussain_sagar_s2.csv")
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def fetch_open_meteo(lat: float, lon: float, start_date: str, end_date: str) -> pd.DataFrame:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_mean,precipitation_sum,wind_speed_10m_max",
        "timezone": "Asia/Kolkata",
    }
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    daily = resp.json()["daily"]

    weather = pd.DataFrame({
        "date": pd.to_datetime(daily["time"]),
        "temp_mean": daily["temperature_2m_mean"],
        "rain_mm": daily["precipitation_sum"],
        "wind_max": daily["wind_speed_10m_max"],
    }).sort_values("date").reset_index(drop=True)

    weather["rain_1d"] = weather["rain_mm"]
    weather["rain_3d"] = weather["rain_mm"].rolling(3, min_periods=1).sum()
    weather["rain_7d"] = weather["rain_mm"].rolling(7, min_periods=1).sum()
    weather["temp_5d"] = weather["temp_mean"].rolling(5, min_periods=1).mean()
    weather["wind_3d"] = weather["wind_max"].rolling(3, min_periods=1).mean()
    return weather


def compute_risk_table(s2: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    merged = pd.merge_asof(s2, weather, on="date", direction="backward")
    merged["ndci_change_pct"] = (
        (merged["NDCI_p90"] - merged["NDCI_p90"].shift(1))
        / (merged["NDCI_p90"].shift(1).abs() + 0.05)
        * 100.0
    ).fillna(0.0)

    s_ndci = np.clip((merged["NDCI_p90"] + 0.05) / 0.35, 0, 1)
    s_ndti = np.clip((merged["NDTI_p90"] + 0.05) / 0.30, 0, 1)
    s_rain = np.clip(merged["rain_3d"] / 40.0, 0, 1)
    s_temp = np.clip((merged["temp_5d"] - 22.0) / 12.0, 0, 1)
    s_calm = np.clip(1.0 - (merged["wind_3d"] / 25.0), 0, 1)

    merged["risk_score"] = np.round(
        0.35 * s_ndci + 0.25 * s_ndti + 0.20 * s_rain + 0.10 * s_temp + 0.10 * s_calm,
        3,
    )
    merged["risk_level"] = pd.cut(
        merged["risk_score"],
        bins=[-1.0, 0.38, 0.62, 2.0],
        labels=["Low", "Moderate", "High"],
    ).astype(str)
    return merged


def process_lake(lake: dict) -> str:
    os.makedirs(DATA_DIR, exist_ok=True)
    lake_id = lake["id"]
    csv_path = find_s2_csv(lake_id)
    if not csv_path:
        raise FileNotFoundError(
            f"No Sentinel-2 CSV found for '{lake['name']}' ({lake_id}). "
            f"Export '{lake_id}_s2.csv' from GEE and place it in '{DATA_DIR}/'."
        )

    s2 = pd.read_csv(csv_path)
    s2["date"] = pd.to_datetime(s2["date"])
    s2 = s2[["date", "NDCI_median", "NDCI_p90", "NDTI_median", "NDTI_p90"]].dropna()
    s2 = s2.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    start_str = (s2["date"].min() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    end_str = s2["date"].max().strftime("%Y-%m-%d")
    weather = fetch_open_meteo(lake["lat"], lake["lon"], start_str, end_str)

    result = compute_risk_table(s2, weather)
    out_path = os.path.join(DATA_DIR, f"{lake_id}_cached.csv")
    result.to_csv(out_path, index=False)
    print(f"Saved {out_path} ({len(result)} rows)")
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake", type=str, default="hussain_sagar")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    lakes_map = load_lakes()
    if args.all:
        for lake in lakes_map.values():
            try:
                process_lake(lake)
            except FileNotFoundError as exc:
                print(f"Skipping {lake['name']}: {exc}")
    else:
        if args.lake not in lakes_map:
            raise ValueError(f"Unknown lake id '{args.lake}'. Available: {list(lakes_map.keys())}")
        process_lake(lakes_map[args.lake])


if __name__ == "__main__":
    main()