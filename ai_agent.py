import os
import pandas as pd
from google import genai
from google.genai import types


def run_lake_agent(
    lake_id: str,
    lake_name: str,
    zone: str,
    df: pd.DataFrame,
    selected_idx: int,
    user_question: str,
) -> str:
    """Answers student or municipal operator questions using exact pass telemetry via online Gemini API."""
    row = df.iloc[selected_idx]
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return (
            "Online AI integration is not configured yet. "
            "Please set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in your environment and restart the app."
        )

    def get_selected_pass_metrics() -> dict:
        """Returns exact satellite and weather metrics for the selected lake and date."""
        return {
            "lake_id": lake_id,
            "lake_name": lake_name,
            "zone": zone,
            "date": row["date"].strftime("%Y-%m-%d"),
            "risk_score": float(row["risk_score"]),
            "risk_level": str(row["risk_level"]),
            "ndci_median": float(row["NDCI_median"]),
            "ndci_p90": float(row["NDCI_p90"]),
            "ndti_p90": float(row["NDTI_p90"]),
            "ndci_change_pct": float(row["ndci_change_pct"]),
            "rain_3d_mm": float(row["rain_3d"]),
            "temp_5d_c": float(row["temp_5d"]),
            "wind_3d_kmh": float(row["wind_3d"]),
        }

    def get_recent_trend(passes: int = 5) -> list[dict]:
        """Returns the last N satellite passes to explain recent changes."""
        start = max(0, selected_idx - passes + 1)
        sub = df.iloc[start : selected_idx + 1]
        return [
            {
                "date": r["date"].strftime("%Y-%m-%d"),
                "ndci_p90": round(float(r["NDCI_p90"]), 3),
                "ndti_p90": round(float(r["NDTI_p90"]), 3),
                "rain_3d": round(float(r["rain_3d"]), 1),
                "risk_score": round(float(r["risk_score"]), 3),
            }
            for _, r in sub.iterrows()
        ]

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_question,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are AquaPulse's friendly academic and water-monitoring guide. "
                    "Explain concepts like NDCI, NDTI, eutrophication, and risk scores in simple, clear language "
                    "for students and municipal water officers. Always call your tools first to read the exact numbers. "
                    "Keep answers concise (under 120 words), accurate, and easy to scan."
                ),
                tools=[get_selected_pass_metrics, get_recent_trend],
                temperature=0.2,
            ),
        )
        return response.text or "No response returned from Gemini API."
    except Exception as exc:
        return f"Online AI request failed: `{exc}`"