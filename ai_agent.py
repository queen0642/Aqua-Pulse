import os
import pandas as pd
from google import genai
from google.genai import types

GEMINI_MODELS = (
    os.environ.get("GEMINI_MODEL"),
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-1.5-pro",
)


def load_local_env() -> None:
    """Loads `.env` from the project root without overriding existing process env."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


load_local_env()


def get_gemini_api_key(override: str | None = None) -> str | None:
    key = (override or "").strip() or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    return key.strip() if key else None


def _history_contents(history: list[dict] | None) -> list[types.Content]:
    contents: list[types.Content] = []
    for msg in history or []:
        role = msg.get("role")
        text = (msg.get("content") or "").strip()
        if not text:
            continue
        gemini_role = "model" if role == "assistant" else "user"
        contents.append(
            types.Content(role=gemini_role, parts=[types.Part.from_text(text=text)])
        )
    return contents


def _extract_text(response) -> str:
    try:
        text = response.text
        if text:
            return text
    except Exception:
        pass
    chunks: list[str] = []
    for candidate in getattr(response, "candidates", None) or []:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            part_text = getattr(part, "text", None)
            if part_text:
                chunks.append(part_text)
    return "\n".join(chunks).strip() or "No response returned from Gemini API."


def _should_retry_model(exc: Exception) -> bool:
    message = str(exc).lower()
    retry_tokens = ("not found", "not supported", "unknown model", "404", "invalid model")
    fatal_tokens = ("api key", "permission", "401", "403", "quota", "resource_exhausted")
    if any(token in message for token in fatal_tokens):
        return False
    return any(token in message for token in retry_tokens)


def run_lake_agent(
    lake_id: str,
    lake_name: str,
    zone: str,
    df: pd.DataFrame,
    selected_idx: int,
    user_question: str,
    api_key: str | None = None,
    history: list[dict] | None = None,
) -> str:
    """Answers questions with live Gemini using the selected lake pass telemetry."""
    row = df.iloc[selected_idx]
    resolved_key = get_gemini_api_key(api_key)
    if not resolved_key:
        return (
            "Online AI is not connected yet. Set `GEMINI_API_KEY` in a `.env` file "
            "(see `.env.example`) or paste a Gemini API key in the sidebar."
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

    snapshot = get_selected_pass_metrics()
    contents = _history_contents(history)
    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=(
                        f"Selected lake context: {snapshot}. "
                        f"Student/operator question: {user_question}"
                    )
                )
            ],
        )
    )

    config = types.GenerateContentConfig(
        system_instruction=(
            "You are AquaPulse's online academic and municipal water-monitoring guide. "
            "Use the provided lake snapshot and call tools when you need exact numbers or recent trend. "
            "Explain NDCI, NDTI, eutrophication, and risk scores in simple language. "
            "Keep answers concise (under 120 words), accurate, and easy to scan. "
            "Do not invent telemetry values."
        ),
        tools=[get_selected_pass_metrics, get_recent_trend],
        temperature=0.2,
    )

    client = genai.Client(
        api_key=resolved_key,
        http_options={"api_version": "v1beta"},
    )
    last_error: Exception | None = None
    for model_name in GEMINI_MODELS:
        if not model_name:
            continue
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return _extract_text(response)
        except Exception as exc:
            last_error = exc
            if _should_retry_model(exc):
                continue
            return f"Online AI request failed: `{exc}`"

    # Fallback: dynamically discover an available Gemini model from the API key's ListModels
    try:
        for m in client.models.list():
            name = getattr(m, "name", "") or ""
            actions = getattr(m, "supported_actions", None) or []
            if "gemini" in name.lower() and (not actions or "generateContent" in actions):
                try:
                    response = client.models.generate_content(
                        model=name,
                        contents=contents,
                        config=config,
                    )
                    return _extract_text(response)
                except Exception as exc:
                    last_error = exc
                    if _should_retry_model(exc):
                        continue
                    return f"Online AI request failed: `{exc}`"
    except Exception:
        pass

    return f"Online AI request failed: `{last_error}`"
