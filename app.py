import json
import os
import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from ai_agent import get_gemini_api_key, load_local_env, run_lake_agent

load_local_env()

st.set_page_config(
    page_title="AquaPulse — Urban Lake Early Warning",
    page_icon="◐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 1. Data Loading Helpers
# ---------------------------------------------------------------------------
DEFAULT_LAKES = [
    {
        "id": "hussain_sagar",
        "name": "Hussain Sagar",
        "zone": "Central Hyderabad",
        "type": "Urban Lake",
        "lat": 17.4239,
        "lon": 78.4738,
        "inlets": [
            {"name": "Northern Nala Inflow", "lat": 17.4315, "lon": 78.4730},
            {"name": "Western Nala Inlet", "lat": 17.4220, "lon": 78.4675},
        ],
    }
]


def get_lakes_list() -> list[dict]:
    if os.path.exists("hyderabad_lakes.json"):
        with open("hyderabad_lakes.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_LAKES


def load_lake_df(lake_id: str) -> pd.DataFrame | None:
    candidates = [
        os.path.join("data", f"{lake_id}_cached.csv"),
        f"{lake_id}_cached.csv",
    ]
    if lake_id == "hussain_sagar":
        candidates.append("aquapulse_cached.csv")
    for path in candidates:
        if os.path.exists(path):
            df = pd.read_csv(path)
            df["date"] = pd.to_datetime(df["date"])
            return df.sort_values("date").reset_index(drop=True)
    return None


lakes = get_lakes_list()
available_lakes = [lk for lk in lakes if load_lake_df(lk["id"]) is not None] or lakes

if "selected_lake_id" not in st.session_state:
    st.session_state.selected_lake_id = available_lakes[0]["id"]

selected_lake = next(
    (lk for lk in lakes if lk["id"] == st.session_state.selected_lake_id),
    available_lakes[0],
)
df = load_lake_df(selected_lake["id"])

if df is None or df.empty:
    st.error("Cached dataset not found. Run `python prepare_data.py` first.")
    st.stop()

if "pass_idx" not in st.session_state or st.session_state.pass_idx >= len(df):
    st.session_state.pass_idx = len(df) - 1

row = df.iloc[st.session_state.pass_idx]
start_date_str = df["date"].min().strftime("%Y-%m-%d")
end_date_str = df["date"].max().strftime("%Y-%m-%d")
selected_date_str = row["date"].strftime("%Y-%m-%d")

hussain_df = load_lake_df("hussain_sagar")
hussain_pass_count = len(hussain_df) if hussain_df is not None else len(df)
hussain_start = (
    hussain_df["date"].min().strftime("%Y-%m-%d") if hussain_df is not None else "2025-12-08"
)
hussain_end = (
    hussain_df["date"].max().strftime("%Y-%m-%d") if hussain_df is not None else "2026-12-08"
)
cached_lake_count = len([lk for lk in lakes if load_lake_df(lk["id"]) is not None])
registry_lake_count = len(lakes)

# ---------------------------------------------------------------------------
# 2. Design system — Sleek Tech / SaaS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

    :root {
        --bg-page: #0B0F19;
        --bg-card: #151B2B;
        --bg-elevated: #1C2438;
        --accent: #3B82F6;
        --accent-hover: #2563EB;
        --accent-soft: rgba(59, 130, 246, 0.14);
        --text-primary: #F8FAFC;
        --text-muted: #94A3B8;
        --border: rgba(148, 163, 184, 0.16);
        --drawer-width: 380px;
    }

    html, body, [class*="css"], .stApp {
        background-color: var(--bg-page) !important;
        color: var(--text-primary) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        scroll-behavior: smooth;
    }

    h1, h2, h3, h4, .ap-heading {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        color: var(--text-primary) !important;
        letter-spacing: -0.02em;
    }

    header[data-testid="stHeader"],
    div[data-testid="stDecoration"],
    #MainMenu,
    footer { display: none !important; }

    .block-container {
        max-width: 1180px !important;
        padding-top: 1rem !important;
        padding-bottom: 4rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
    }

    .ap-navbar {
        position: sticky;
        top: 0.4rem;
        z-index: 990;
        background: rgba(11, 15, 25, 0.92);
        backdrop-filter: blur(14px);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 0.75rem 1.15rem;
        margin-bottom: 1.35rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
    }
    .ap-brand {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-weight: 800;
        font-size: 1.12rem;
        color: var(--text-primary);
        text-decoration: none;
        letter-spacing: -0.03em;
    }
    .ap-brand span { color: var(--accent); }
    .ap-nav-links {
        display: flex;
        align-items: center;
        gap: 1.35rem;
        flex-wrap: wrap;
    }
    .ap-nav-links a {
        color: var(--text-muted);
        text-decoration: none;
        font-size: 0.86rem;
        font-weight: 500;
        transition: color 0.18s ease;
    }
    .ap-nav-links a:hover,
    .ap-nav-links a:focus-visible { color: var(--text-primary); }
    .ap-nav-cta,
    .ap-primary-btn {
        background-color: var(--accent);
        color: #FFFFFF !important;
        padding: 0.55rem 1.05rem;
        border-radius: 10px;
        font-weight: 600;
        font-size: 0.86rem;
        text-decoration: none;
        display: inline-block;
        transition: background-color 0.18s ease, transform 0.18s ease;
    }
    .ap-nav-cta:hover,
    .ap-primary-btn:hover {
        background-color: var(--accent-hover);
        transform: translateY(-1px);
    }
    .ap-nav-mobile {
        display: none;
        gap: 0.85rem;
        flex-wrap: wrap;
        margin: -0.4rem 0 1.2rem 0;
        font-size: 0.8rem;
    }
    .ap-nav-mobile a { color: var(--text-muted); text-decoration: none; }

    .ap-kicker {
        display: inline-block;
        background: var(--accent-soft);
        color: #93C5FD;
        border: 1px solid rgba(59, 130, 246, 0.28);
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding: 0.32rem 0.75rem;
        border-radius: 999px;
        margin-bottom: 1rem;
        text-transform: uppercase;
    }
    .ap-hero {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 20px;
        padding: 2.4rem 2.3rem;
        display: grid;
        grid-template-columns: 1.15fr 1fr;
        gap: 2rem;
        align-items: center;
        margin-bottom: 2rem;
    }
    .ap-hero h1 {
        font-size: clamp(1.85rem, 3.4vw, 2.55rem);
        font-weight: 800;
        line-height: 1.15;
        margin: 0 0 0.9rem 0;
    }
    .ap-hero p.lead {
        font-size: 1.02rem;
        line-height: 1.55;
        color: var(--text-muted);
        margin: 0 0 1.4rem 0;
        max-width: 34rem;
    }
    .ap-cta-row { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; }
    .ap-text-link { color: #93C5FD; text-decoration: none; font-size: 0.9rem; font-weight: 600; }
    .ap-text-link:hover { text-decoration: underline; }

    .ap-snapshot {
        background: var(--bg-elevated);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 1.25rem;
    }
    .ap-snapshot-label {
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #93C5FD;
        text-transform: uppercase;
        margin-bottom: 0.85rem;
    }
    .ap-kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
    .ap-kpi {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 0.9rem 1rem;
    }
    .ap-kpi small { display: block; color: var(--text-muted); font-size: 0.75rem; margin-bottom: 0.25rem; }
    .ap-kpi strong {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.4rem;
        color: var(--text-primary);
        font-weight: 700;
    }

    .ap-section { margin: 2.4rem 0 0.4rem 0; }
    .ap-section h2 {
        font-size: 1.5rem;
        font-weight: 800;
        margin: 0 0 0.45rem 0;
    }
    .ap-section .sub {
        color: var(--text-muted);
        font-size: 0.95rem;
        margin: 0 0 1.2rem 0;
        max-width: 40rem;
        line-height: 1.5;
    }

    .ap-grid-3, .ap-grid-4, .ap-proof {
        display: grid;
        gap: 1rem;
        margin-bottom: 0.5rem;
    }
    .ap-grid-3 { grid-template-columns: repeat(3, 1fr); }
    .ap-grid-4 { grid-template-columns: repeat(4, 1fr); }
    .ap-proof { grid-template-columns: repeat(3, 1fr); }
    .ap-card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 1.35rem 1.4rem;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .ap-card:hover {
        border-color: rgba(59, 130, 246, 0.45);
        transform: translateY(-2px);
    }
    .ap-card h3 {
        font-size: 1.08rem;
        font-weight: 700;
        margin: 0 0 0.45rem 0;
        color: var(--text-primary);
    }
    .ap-card p { font-size: 0.9rem; line-height: 1.5; color: var(--text-muted); margin: 0; }
    .ap-step-num {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.75rem;
        font-weight: 800;
        color: var(--accent);
        letter-spacing: 0.06em;
        margin-bottom: 0.4rem;
    }
    .ap-proof .ap-card strong {
        font-family: 'Plus Jakarta Sans', sans-serif;
        display: block;
        font-size: 1.85rem;
        font-weight: 800;
        color: var(--accent);
        margin-bottom: 0.3rem;
    }

    .ap-advisory {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        color: var(--text-muted);
        font-size: 0.9rem;
        line-height: 1.5;
        margin: 0.4rem 0 1rem 0;
    }
    .ap-advisory b { color: var(--text-primary); }

    details.ap-faq {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 0.85rem 1.1rem;
        margin-bottom: 0.65rem;
    }
    details.ap-faq summary {
        cursor: pointer;
        font-weight: 600;
        color: var(--text-primary);
        font-size: 0.95rem;
    }
    details.ap-faq p {
        color: var(--text-muted);
        font-size: 0.9rem;
        line-height: 1.5;
        margin: 0.65rem 0 0.15rem 0;
    }

    .ap-contact {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 1.5rem 1.6rem;
        margin-bottom: 0.5rem;
    }

    .ap-footer {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 2rem 1.6rem;
        margin-top: 2.4rem;
        display: grid;
        grid-template-columns: 1.5fr 1fr 1fr 1fr;
        gap: 1.6rem;
        font-size: 0.88rem;
        color: var(--text-muted);
    }
    .ap-footer h4 {
        font-size: 0.92rem;
        font-weight: 700;
        margin: 0 0 0.6rem 0;
        color: var(--text-primary);
    }
    .ap-footer a { color: #93C5FD; text-decoration: none; }
    .ap-footer a:hover { text-decoration: underline; }

    div.stButton > button {
        background-color: var(--accent) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
    }
    div.stDownloadButton > button {
        background-color: var(--bg-elevated) !important;
        color: #93C5FD !important;
        border: 1px solid var(--accent) !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
    }

    /* Right-side hover / focus AI drawer */
    section[data-testid="stSidebar"] {
        position: fixed !important;
        left: auto !important;
        right: 0 !important;
        top: 0 !important;
        height: 100vh !important;
        width: var(--drawer-width) !important;
        max-width: 92vw !important;
        background: #0E1422 !important;
        color: var(--text-primary) !important;
        border-left: 1px solid rgba(59, 130, 246, 0.28) !important;
        box-shadow: -12px 0 36px rgba(0, 0, 0, 0.55) !important;
        transform: translateX(calc(100% - 22px)) !important;
        transition: transform 0.28s ease !important;
        z-index: 1000 !important;
    }
    section[data-testid="stSidebar"]:hover,
    section[data-testid="stSidebar"]:focus-within {
        transform: translateX(0) !important;
    }
    section[data-testid="stSidebar"]::before {
        content: "AI";
        position: absolute;
        left: 3px;
        top: 46%;
        writing-mode: vertical-rl;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.72rem;
        font-weight: 800;
        letter-spacing: 0.18em;
        color: #93C5FD;
    }
    section[data-testid="stSidebar"] > div:first-child {
        padding: 0.75rem 1.15rem !important;
        height: 100vh !important;
        display: flex !important;
        flex-direction: column !important;
        overflow: hidden !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"],
    section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"] > div {
        display: flex !important;
        flex-direction: column !important;
        flex: 1 1 auto !important;
        height: 100% !important;
        min-height: 0 !important;
    }
    div[data-testid="stSidebarHeader"],
    button[kind="headerNoPadding"],
    div[data-testid="stSidebarCollapseButton"] { display: none !important; }

    @media (min-width: 901px) {
        div[data-testid="stAppViewContainer"] {
            padding-right: 22px !important;
            box-sizing: border-box !important;
        }
    }

    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown { color: var(--text-primary) !important; }
    section[data-testid="stSidebar"] .stCaption,
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #93C5FD !important; }
    section[data-testid="stSidebar"] button {
        background: var(--accent-soft) !important;
        color: #93C5FD !important;
        border: 1px solid rgba(59, 130, 246, 0.35) !important;
        font-weight: 600 !important;
        font-size: 0.82rem !important;
        border-radius: 999px !important;
    }
    section[data-testid="stSidebar"] button:hover {
        background: var(--accent) !important;
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(21, 27, 43, 0.8) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        height: calc(100vh - 240px) !important;
        min-height: calc(100vh - 240px) !important;
        max-height: calc(100vh - 240px) !important;
        overflow-y: auto !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatMessage"] {
        background: var(--bg-elevated) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        color: var(--text-primary) !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] {
        background-color: #151B2B !important;
        border: 1px solid rgba(59, 130, 246, 0.35) !important;
        border-radius: 14px !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] textarea {
        color: var(--text-primary) !important;
        caret-color: var(--accent) !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] button {
        background: var(--accent) !important;
        color: #FFFFFF !important;
    }

    @media (max-width: 900px) {
        .ap-hero, .ap-grid-3, .ap-grid-4, .ap-proof, .ap-footer {
            grid-template-columns: 1fr;
        }
        .ap-nav-links { display: none; }
        .ap-nav-mobile { display: flex; }
        .ap-hero { padding: 1.4rem; }
        section[data-testid="stSidebar"] {
            transform: none !important;
            position: relative !important;
            height: auto !important;
            width: 100% !important;
        }
        section[data-testid="stSidebar"]::before { display: none; }
        div[data-testid="stAppViewContainer"] { padding-right: 0 !important; }
    }

    @media (prefers-reduced-motion: reduce) {
        html { scroll-behavior: auto; }
        *, *::before, *::after {
            animation: none !important;
            transition: none !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 3. AI Study & Field Guide (right drawer)
# ---------------------------------------------------------------------------
with st.sidebar:
    online_key = get_gemini_api_key(st.session_state.get("gemini_api_key"))
    status_label = "Gemini connected" if online_key else "Needs API key"
    status_color = "#93C5FD" if online_key else "#F59E0B"
    st.markdown(
        f"""
        <div role="complementary" aria-label="AI Study and Field Guide" style="
            background: rgba(59,130,246,0.08);
            border: 1px solid rgba(59,130,246,0.22);
            border-radius: 14px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.85rem;
        ">
            <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:0.3rem;">
                <span style="font-family:'Plus Jakarta Sans',sans-serif; font-weight:800; font-size:1.02rem;">
                    AI Study &amp; Field Guide
                </span>
                <span style="font-size:0.7rem; font-weight:600; color:{status_color};">{status_label}</span>
            </div>
            <div style="font-size:0.78rem; color:#94A3B8; line-height:1.4;">
                {selected_lake['name']} · {selected_date_str}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "chat_messages" not in st.session_state:
        greeting = (
            "Connected to Google Gemini and this lake pass. Ask about the risk score, NDCI/NDTI, or sampling order."
            if online_key
            else "Hover this panel to keep it open. Connect a Gemini API key to get live explanations of the selected pass."
        )
        st.session_state.chat_messages = [{"role": "assistant", "content": greeting}]

    q_col1, q_col2 = st.columns(2)
    quick_q = None
    if q_col1.button("Explain this score", use_container_width=True):
        quick_q = "Explain the current risk score, NDCI, and NDTI in simple words."
    if q_col2.button("Where to sample?", use_container_width=True):
        quick_q = "Where should a field team sample first and what parameters should they test?"

    with st.expander("Connect Gemini API Key", expanded=not online_key):
        entered_key = st.text_input(
            "Gemini API Key",
            type="password",
            placeholder="Paste GEMINI_API_KEY from Google AI Studio",
            label_visibility="collapsed",
        )
        if entered_key:
            st.session_state.gemini_api_key = entered_key.strip()
            st.rerun()
        st.caption("Or set GEMINI_API_KEY in `.env`.")

    chat_container = st.container(border=True)
    with chat_container:
        st.markdown(
            f"""
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;margin-bottom:0.75rem;">
                <div class="ap-kpi"><small>Risk</small><strong>{row['risk_level']} ({row['risk_score']:.2f})</strong></div>
                <div class="ap-kpi"><small>NDCI P90</small><strong>{row['NDCI_p90']:.3f}</strong></div>
                <div class="ap-kpi"><small>NDTI P90</small><strong>{row['NDTI_p90']:.3f}</strong></div>
                <div class="ap-kpi"><small>3-day rain</small><strong>{row['rain_3d']:.1f} mm</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    user_input = st.chat_input("Ask about this lake pass…")
    active_prompt = quick_q or user_input
    if active_prompt:
        history = list(st.session_state.chat_messages)
        st.session_state.chat_messages.append({"role": "user", "content": active_prompt})
        with st.spinner("Asking Gemini…"):
            answer = run_lake_agent(
                lake_id=selected_lake["id"],
                lake_name=selected_lake["name"],
                zone=selected_lake["zone"],
                df=df,
                selected_idx=st.session_state.pass_idx,
                user_question=active_prompt,
                api_key=st.session_state.get("gemini_api_key"),
                history=history,
            )
        st.session_state.chat_messages.append({"role": "assistant", "content": answer})
        st.rerun()

# ---------------------------------------------------------------------------
# 4. Navigation + Overview hero
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <nav class="ap-navbar" aria-label="Primary">
        <a class="ap-brand" href="#overview">Aqua<span>Pulse</span></a>
        <div class="ap-nav-links">
            <a href="#overview">Overview</a>
            <a href="#telemetry">Live Telemetry</a>
            <a href="#methodology">Methodology &amp; Data</a>
            <a href="#b2g-scale">B2G &amp; Scalability</a>
            <a href="#contact">Contact / Pilot</a>
        </div>
        <a class="ap-nav-cta" href="#telemetry">Explore Live Telemetry</a>
    </nav>
    <div class="ap-nav-mobile" aria-label="Section shortcuts">
        <a href="#overview">Overview</a>
        <a href="#telemetry">Telemetry</a>
        <a href="#methodology">Methodology</a>
        <a href="#b2g-scale">B2G</a>
        <a href="#contact">Contact</a>
    </div>

    <section id="overview" class="ap-hero" aria-labelledby="hero-title">
        <div>
            <div class="ap-kicker">Academic monitoring · Municipal early warning</div>
            <h1 id="hero-title">Urban lake eutrophication and harmful algal bloom early warning</h1>
            <p class="lead">
                Reproducible Sentinel-2 water-quality telemetry fused with weather lags —
                built for students, researchers, and municipal field teams.
            </p>
            <div class="ap-cta-row">
                <a class="ap-primary-btn" href="#telemetry">Explore Live Telemetry</a>
                <a class="ap-text-link" href="#contact">Municipal pilot inquiry</a>
            </div>
        </div>
        <aside class="ap-snapshot" aria-label="Selected satellite pass snapshot">
            <div class="ap-snapshot-label">Selected pass · {selected_lake['name']} · {selected_date_str}</div>
            <div class="ap-kpi-grid">
                <div class="ap-kpi"><small>Bloom risk tier</small><strong>{row['risk_level']}</strong></div>
                <div class="ap-kpi"><small>NDCI 90th %ile</small><strong>{row['NDCI_p90']:.3f}</strong></div>
                <div class="ap-kpi"><small>NDTI 90th %ile</small><strong>{row['NDTI_p90']:.3f}</strong></div>
                <div class="ap-kpi"><small>3-day rainfall</small><strong>{row['rain_3d']:.1f} mm</strong></div>
            </div>
        </aside>
    </section>

    <section class="ap-section" aria-labelledby="offerings-title">
        <h2 id="offerings-title">What this prototype shows</h2>
        <p class="sub">Three operational views used by students reproducing the pipeline and by officers prioritizing sampling.</p>
        <div class="ap-grid-3">
            <article class="ap-card">
                <h3>Inlet hotspot detection</h3>
                <p>Uses the 90th percentile of NDCI and NDTI so localized nala and inflow patches are not averaged away.</p>
            </article>
            <article class="ap-card">
                <h3>Weather lag attribution</h3>
                <p>Links 3-day rainfall, 5-day mean temperature, and 3-day max wind speed to bloom-favoring conditions.</p>
            </article>
            <article class="ap-card">
                <h3>AI study &amp; field guide</h3>
                <p>Hover the right-edge panel to ask plain-language questions about the selected pass and sampling order.</p>
            </article>
        </div>
    </section>

    <section class="ap-section" aria-labelledby="proof-title">
        <h2 id="proof-title">Verified prototype coverage</h2>
        <p class="sub">Counts below are taken from this repository’s cached CSVs and lake registry — not marketing estimates.</p>
        <div class="ap-proof">
            <article class="ap-card">
                <strong>{hussain_pass_count}</strong>
                <h3>Hussain Sagar Sentinel-2 passes</h3>
                <p>Cached observations from {hussain_start} to {hussain_end}.</p>
            </article>
            <article class="ap-card">
                <strong>{cached_lake_count}/{registry_lake_count}</strong>
                <h3>Lakes with offline CSV cache</h3>
                <p>Hyderabad registry includes Osman Sagar, Himayat Sagar, Durgam Cheruvu, Saroornagar, Mir Alam Tank, and Shamirpet.</p>
            </article>
            <article class="ap-card">
                <strong>CSV</strong>
                <h3>Reproducible export</h3>
                <p>Each lake view downloads the fused NDCI, NDTI, weather-lag, and risk-score table used on screen.</p>
            </article>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 5. Live Telemetry
# ---------------------------------------------------------------------------
st.markdown(
    """
    <section class="ap-section" aria-labelledby="telemetry-title">
        <h2 id="telemetry">Live Telemetry</h2>
        <p class="sub">Select a water body and satellite pass, inspect inflow context, then export the same table the risk model used.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.8, 0.8])
with ctrl1:
    lake_options = {lk["id"]: f"{lk['name']} ({lk['zone']})" for lk in available_lakes}
    chosen_id = st.selectbox(
        "Select water body",
        options=list(lake_options.keys()),
        index=list(lake_options.keys()).index(selected_lake["id"]),
        format_func=lambda x: lake_options[x],
    )
    if chosen_id != st.session_state.selected_lake_id:
        st.session_state.selected_lake_id = chosen_id
        st.session_state.pass_idx = 0
        st.rerun()

with ctrl2:
    new_idx = st.slider(
        "Select satellite pass",
        min_value=0,
        max_value=len(df) - 1,
        value=st.session_state.pass_idx,
        format="Pass #%d",
    )
    if new_idx != st.session_state.pass_idx:
        st.session_state.pass_idx = new_idx
        st.rerun()

with ctrl3:
    st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
    st.download_button(
        "Export CSV dataset",
        data=df.to_csv(index=False),
        file_name=f"{selected_lake['id']}_telemetry.csv",
        mime="text/csv",
        use_container_width=True,
    )

st.markdown(
    f"""
    <div class="ap-advisory" role="status">
        <b>{selected_lake['name']} · {selected_date_str}</b> —
        risk score <b>{row['risk_score']:.2f}</b> ({row['risk_level']}).
        NDCI P90 <b>{row['NDCI_p90']:.3f}</b> ({row['ndci_change_pct']:+.1f}% vs prior pass),
        NDTI P90 <b>{row['NDTI_p90']:.3f}</b>,
        3-day rain <b>{row['rain_3d']:.1f} mm</b>,
        5-day mean temperature <b>{row['temp_5d']:.1f} °C</b>.
    </div>
    """,
    unsafe_allow_html=True,
)

col_map, col_chart = st.columns([1, 1.35])

with col_map:
    st.markdown("**Inspection zones and inflow hotspots**")
    marker_color = {"High": "#DC2626", "Moderate": "#D97706", "Low": "#3B82F6"}.get(
        str(row["risk_level"]), "#3B82F6"
    )
    m = folium.Map(
        location=[selected_lake["lat"], selected_lake["lon"]],
        zoom_start=13,
        tiles=None,
    )
    folium.TileLayer(
        tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr="&copy; OpenStreetMap contributors",
        name="OpenStreetMap",
        max_zoom=19,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Satellite Imagery",
        max_zoom=18,
    ).add_to(m)
    folium.CircleMarker(
        location=[selected_lake["lat"], selected_lake["lon"]],
        radius=12,
        color=marker_color,
        fill=True,
        fill_color=marker_color,
        fill_opacity=0.75,
        popup=f"{selected_lake['name']} — {row['risk_level']} Risk ({row['risk_score']:.2f})",
    ).add_to(m)
    for inlet in selected_lake.get("inlets") or []:
        folium.CircleMarker(
            location=[inlet["lat"], inlet["lon"]],
            radius=7,
            color="#93C5FD",
            fill=True,
            fill_color="#3B82F6",
            fill_opacity=0.85,
            popup=inlet.get("name", "Inlet"),
        ).add_to(m)
    folium.LayerControl().add_to(m)
    st_folium(m, width=None, height=380, use_container_width=True)

with col_chart:
    st.markdown("**Multi-sensor series (NDCI, NDTI, rainfall)**")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_median"],
            name="NDCI median",
            line=dict(color="#64748B", width=1.8),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_p90"],
            name="NDCI 90th %ile",
            line=dict(color="#3B82F6", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDTI_p90"],
            name="NDTI 90th %ile",
            line=dict(color="#93C5FD", width=2),
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["date"],
            y=df["rain_3d"] / 100.0,
            name="3-day rain / 100",
            marker_color="rgba(59, 130, 246, 0.22)",
        )
    )
    fig.add_vline(x=row["date"], line_dash="dash", line_color="#F8FAFC")
    fig.update_layout(
        height=370,
        margin=dict(l=10, r=10, t=10, b=10),
        template="plotly_dark",
        paper_bgcolor="#151B2B",
        plot_bgcolor="#0B0F19",
        font=dict(color="#94A3B8"),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# 6. Methodology, B2G, FAQ, Contact, Footer
# ---------------------------------------------------------------------------
st.markdown(
    """
    <section class="ap-section" id="methodology" aria-labelledby="method-title">
        <h2 id="method-title">Methodology &amp; Data</h2>
        <p class="sub">Four-step pipeline: Copernicus Sentinel-2 Surface Reflectance proxies, MNDWI water mask, Open-Meteo lags, composite risk.</p>
        <div class="ap-grid-4">
            <article class="ap-card">
                <div class="ap-step-num">STEP 01</div>
                <h3>Water mask</h3>
                <p>Isolate lake pixels from Sentinel-2 Surface Reflectance using MNDWI before any index is computed.</p>
            </article>
            <article class="ap-card">
                <div class="ap-step-num">STEP 02</div>
                <h3>Spectral proxies</h3>
                <p>NDCI (B5/B4) for chlorophyll; NDTI (B4/B3) for turbidity. Report 90th percentile to retain inlet hotspots.</p>
            </article>
            <article class="ap-card">
                <div class="ap-step-num">STEP 03</div>
                <h3>Weather lags</h3>
                <p>Fuse Open-Meteo 3-day rainfall, 5-day mean temperature, and 3-day maximum wind speed.</p>
            </article>
            <article class="ap-card">
                <div class="ap-step-num">STEP 04</div>
                <h3>Composite risk</h3>
                <p>0–1 score, then Low / Moderate / High. Processing via Google Earth Engine and Python; results cached as CSV.</p>
            </article>
        </div>
        <article class="ap-card" style="margin-top:1rem;">
            <h3>Risk model</h3>
            <p>
                <code>0.35·NDCI_p90 + 0.25·NDTI_p90 + 0.20·Rain_3d + 0.10·Temp_5d + 0.10·CalmWind_3d</code>.
                Primary calibration lake: Hussain Sagar, Hyderabad. Offline CSV cache keeps the dashboard usable without live Earth Engine.
            </p>
        </article>
    </section>

    <section class="ap-section" id="b2g-scale" aria-labelledby="b2g-title">
        <h2 id="b2g-title">B2G &amp; Scalability</h2>
        <p class="sub">Low-cost early-warning and sampling-prioritization service for governments and aquaculture operators. No pricing is claimed here.</p>
        <div class="ap-grid-3">
            <article class="ap-card">
                <h3>Municipal corporations &amp; water boards</h3>
                <p>Rank lakes and inlets so field crews sample high-risk nala zones first after a warm, wet, low-wind window.</p>
            </article>
            <article class="ap-card">
                <h3>Aquaculture operators</h3>
                <p>Watch chlorophyll and turbidity proxies alongside weather lags that often precede oxygen-stress events.</p>
            </article>
            <article class="ap-card">
                <h3>Future field calibration</h3>
                <p>Architecture allows optional low-cost in-situ IoT buoy pairing. Commercial tier: [Insert Tier Pricing].</p>
            </article>
        </div>
    </section>

    <section class="ap-section" id="faq" aria-labelledby="faq-title">
        <h2 id="faq-title">FAQ</h2>
        <p class="sub">Plain-language notes for students reproducing the method and officers reading a pass snapshot.</p>
        <details class="ap-faq">
            <summary>What is NDCI?</summary>
            <p>Normalized Difference Chlorophyll Index from Sentinel-2 bands B5 and B4. Higher NDCI indicates more surface chlorophyll / algal biomass in the water mask.</p>
        </details>
        <details class="ap-faq">
            <summary>What is NDTI?</summary>
            <p>Normalized Difference Turbidity Index from bands B4 and B3. It tracks suspended sediment and turbidity, often elevated near inlets after rain.</p>
        </details>
        <details class="ap-faq">
            <summary>How is the risk score categorized?</summary>
            <p>The weighted 0–1 composite is labeled Low, Moderate, or High. The 90th percentile is used so a small bloom patch or nala plume is not hidden by a lake-wide mean.</p>
        </details>
        <details class="ap-faq">
            <summary>How does offline resilience work?</summary>
            <p>Each lake’s fused satellite and weather table is stored as CSV under <code>data/</code>. The dashboard, charts, and export work from that cache if Earth Engine or Open-Meteo are unavailable.</p>
        </details>
    </section>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="ap-section" id="contact" aria-labelledby="contact-title">
        <h2 id="contact-title">Contact / Pilot Inquiry</h2>
        <p class="sub">For a municipal or aquaculture evaluation. Routing address is a placeholder until a public inbox is published.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

with st.form("pilot_inquiry"):
    c1, c2 = st.columns(2)
    with c1:
        st.text_input("Name")
        st.text_input("Organization")
    with c2:
        st.text_input("Work email")
        st.selectbox(
            "Role",
            [
                "University student / researcher",
                "Municipal corporation / water board",
                "Aquaculture operator",
                "Other",
            ],
        )
    st.text_area("What lake or decision would you like to evaluate?")
    submitted = st.form_submit_button("Submit inquiry")

if submitted:
    st.info(
        "Inquiry stored in this session only. Delivery inbox: **[Insert Municipal Pilot Contact / Team Email]**. "
        "This form does not send email yet."
    )

st.markdown(
    f"""
    <footer class="ap-footer">
        <div>
            <h4>AquaPulse</h4>
            <p style="margin:0; line-height:1.55;">
                Academic environmental monitoring and low-cost B2G early-warning dashboard
                for urban lake eutrophication and harmful algal blooms.
            </p>
        </div>
        <div>
            <h4>Navigate</h4>
            <p style="margin:0; line-height:1.75;">
                <a href="#overview">Overview</a><br>
                <a href="#telemetry">Live Telemetry</a><br>
                <a href="#methodology">Methodology &amp; Data</a><br>
                <a href="#b2g-scale">B2G &amp; Scalability</a><br>
                <a href="#contact">Contact / Pilot</a>
            </p>
        </div>
        <div>
            <h4>Data sources</h4>
            <p style="margin:0; line-height:1.75;">
                Copernicus Sentinel-2 SR<br>
                Open-Meteo historical weather<br>
                Google Earth Engine + Python<br>
                Offline CSV cache
            </p>
        </div>
        <div>
            <h4>Contact</h4>
            <p style="margin:0; line-height:1.75;">
                [Insert Municipal Pilot Contact / Team Email]<br>
                Viewing {selected_lake['name']} · {cached_lake_count} cached lakes
            </p>
        </div>
    </footer>
    """,
    unsafe_allow_html=True,
)
