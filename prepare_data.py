import os
import numpy as np
import pandas as pd
import requests

S2_CSV = "hussain_sagar_s2.csv"
OUTPUT_CSV = "aquapulse_cached.csv"

# Hussain Sagar, Hyderabad coordinates
LAT, LON = 17.4239, 78.4738


def load_satellite_data() -> pd.DataFrame:
    if not os.path.exists(S2_CSV):
        raise FileNotFoundError(
            f"'{S2_CSV}' not found in {os.getcwd()}. Download it from Google Drive first!"
        )
    df = pd.read_csv(S2_CSV)
    df["date"] = pd.to_datetime(df["date"])
    cols = ["date", "NDCI_median", "NDCI_p90", "NDTI_median", "NDTI_p90"]
    df = df[cols].dropna().sort_values("date").drop_duplicates("date").reset_index(drop=True)
    return df


def fetch_open_meteo(start_date: str, end_date: str) -> pd.DataFrame:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LAT,
        "longitude": LON,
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

    # Weather lag/rolling features
    weather["rain_1d"] = weather["rain_mm"]
    weather["rain_3d"] = weather["rain_mm"].rolling(3, min_periods=1).sum()
    weather["rain_7d"] = weather["rain_mm"].rolling(7, min_periods=1).sum()
    weather["temp_5d"] = weather["temp_mean"].rolling(5, min_periods=1).mean()
    weather["wind_3d"] = weather["wind_max"].rolling(3, min_periods=1).mean()
    return weather


def main():
    print("Loading Sentinel-2 CSV...")
    s2 = load_satellite_data()
    start_str = (s2["date"].min() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    end_str = s2["date"].max().strftime("%Y-%m-%d")

    print("Fetching weather from Open-Meteo...")
    weather = fetch_open_meteo(start_str, end_str)
    merged = pd.merge_asof(s2, weather, on="date", direction="backward")

    # Percentage change in NDCI hotspot from previous satellite pass
    merged["ndci_change_pct"] = (
        (merged["NDCI_p90"] - merged["NDCI_p90"].shift(1))
        / (merged["NDCI_p90"].shift(1).abs() + 0.05)
        * 100.0
    ).fillna(0.0)

    # Normalize each input into [0, 1]
    s_ndci = np.clip((merged["NDCI_p90"] + 0.05) / 0.35, 0, 1)
    s_ndti = np.clip((merged["NDTI_p90"] + 0.05) / 0.30, 0, 1)
    s_rain = np.clip(merged["rain_3d"] / 40.0, 0, 1)
    s_temp = np.clip((merged["temp_5d"] - 22.0) / 12.0, 0, 1)
    s_calm = np.clip(1.0 - (merged["wind_3d"] / 25.0), 0, 1)

    # Composite risk score
    merged["risk_score"] = np.round(
        0.35 * s_ndci + 0.25 * s_ndti + 0.20 * s_rain + 0.10 * s_temp + 0.10 * s_calm,
        3,
    )

    merged["risk_level"] = pd.cut(
        merged["risk_score"],
        bins=[-1.0, 0.38, 0.62, 2.0],
        labels=["Low", "Moderate", "High"],
    ).astype(str)

    merged.to_csv(OUTPUT_CSV, index=False)
    print(f"Saved '{OUTPUT_CSV}' with {len(merged)} rows.")


if __name__ == "__main__":
    main()