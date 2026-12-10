import json
import os
import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from ai_agent import run_lake_agent

st.set_page_config(
    page_title="AquaPulse — Urban Lake Early Warning",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 1. Data Loading Helpers (Multi-lake + Single-lake backward compatibility)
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

# ---------------------------------------------------------------------------
# 2. Design System CSS (Light Mode, Plus Jakarta Sans + Inter, Right Hover Drawer)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

    :root {
        --bg-page: #050507;
        --bg-card: #0D1117;
        --bg-elevated: #161B22;
        --brand-teal: #22D3EE;
        --brand-teal-soft: rgba(34, 211, 238, 0.12);
        --accent-blue: #3B82F6;
        --accent-blue-hover: #2563EB;
        --text-primary: #F8FAFC;
        --text-secondary: #94A3B8;
        --border-subtle: #1E293B;
    }

    html, body, [class*="css"], .stApp {
        background-color: var(--bg-page) !important;
        color: var(--text-primary) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    h1, h2, h3, h4, .ap-heading {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        color: var(--text-primary) !important;
        letter-spacing: -0.02em;
    }

    /* Hide default Streamlit chrome & rainbow decoration */
    header[data-testid="stHeader"],
    div[data-testid="stDecoration"],
    #MainMenu,
    footer {
        display: none !important;
    }

    .block-container {
        max-width: 100% !important;
        padding-top: 1.25rem !important;
        padding-bottom: 3rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }

    /* Sticky Top Navbar */
    .ap-navbar {
        position: sticky;
        top: 0;
        z-index: 990;
        background: rgba(13, 17, 23, 0.92);
        backdrop-filter: blur(12px);
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        padding: 0.85rem 1.5rem;
        margin-bottom: 1.5rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.5);
    }
    .ap-brand {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-weight: 800;
        font-size: 1.2rem;
        color: var(--brand-teal);
        display: flex;
        align-items: center;
        gap: 0.5rem;
        text-decoration: none;
    }
    .ap-nav-links {
        display: flex;
        align-items: center;
        gap: 1.75rem;
    }
    .ap-nav-links a {
        color: var(--text-secondary);
        text-decoration: none;
        font-size: 0.92rem;
        font-weight: 500;
    }
    .ap-nav-links a:hover {
        color: var(--brand-teal);
    }
    .ap-nav-cta {
        background-color: var(--accent-blue);
        color: #FFFFFF !important;
        padding: 0.55rem 1.1rem;
        border-radius: 9px;
        font-weight: 600;
        font-size: 0.88rem;
        text-decoration: none;
        display: inline-block;
    }
    .ap-nav-cta:hover {
        background-color: var(--accent-blue-hover);
    }

    /* Hero Card */
    .ap-hero-card {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 20px;
        padding: 2.5rem;
        box-shadow: 0 4px 20px rgba(15, 23, 42, 0.04);
        display: grid;
        grid-template-columns: 1.15fr 1fr;
        gap: 2.25rem;
        align-items: center;
        margin-bottom: 1.5rem;
    }
    .ap-pill {
        display: inline-block;
        background: var(--brand-teal-soft);
        color: var(--brand-teal);
        border: 1px solid rgba(34, 211, 238, 0.35);
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        padding: 0.35rem 0.85rem;
        border-radius: 999px;
        margin-bottom: 1.1rem;
        text-transform: uppercase;
    }
    .ap-hero-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 2.45rem;
        font-weight: 800;
        line-height: 1.15;
        color: var(--text-primary);
        margin: 0 0 1rem 0;
    }
    .ap-hero-sub {
        font-size: 1.02rem;
        line-height: 1.6;
        color: var(--text-secondary);
        margin: 0 0 1.65rem 0;
        max-width: 500px;
    }
    .ap-primary-btn {
        background-color: var(--accent-blue);
        color: #FFFFFF !important;
        padding: 0.78rem 1.45rem;
        border-radius: 10px;
        font-weight: 600;
        font-size: 0.95rem;
        text-decoration: none;
        display: inline-block;
        box-shadow: 0 2px 8px rgba(37, 99, 235, 0.22);
    }
    .ap-primary-btn:hover {
        background-color: var(--accent-blue-hover);
    }

    /* Selected Pass Snapshot Box inside Hero */
    .ap-snapshot-box {
        background: var(--bg-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        padding: 1.35rem;
    }
    .ap-snapshot-label {
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        color: var(--brand-teal);
        text-transform: uppercase;
        margin-bottom: 0.9rem;
    }
    .ap-kpi-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0.85rem;
    }
    .ap-kpi-item {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 1rem 1.1rem;
    }
    .ap-kpi-title {
        font-size: 0.78rem;
        color: var(--text-secondary);
        margin-bottom: 0.3rem;
        font-weight: 500;
    }
    .ap-kpi-val {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.55rem;
        font-weight: 700;
        color: var(--brand-teal);
        line-height: 1.2;
    }

    /* 3-Column Cards */
    .ap-grid-3 {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 1.25rem;
        margin-bottom: 2.25rem;
    }
    .ap-info-card {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        padding: 1.5rem 1.6rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .ap-info-card:hover {
        border-color: rgba(34, 211, 238, 0.45);
        transform: translateY(-2px);
    }
    .ap-card-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.22rem;
        font-weight: 700;
        color: var(--brand-teal);
        margin-bottom: 0.55rem;
    }
    .ap-card-text {
        font-size: 0.92rem;
        line-height: 1.55;
        color: var(--text-secondary);
        margin: 0;
    }

    .ap-section-heading {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.55rem;
        font-weight: 800;
        color: var(--text-primary);
        margin: 0.5rem 0 1rem 0;
    }

    /* Clean Streamlit Inputs & Buttons */
    div.stButton > button {
        background-color: var(--accent-blue) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.1rem !important;
    }
    div.stButton > button:hover {
        background-color: var(--accent-blue-hover) !important;
    }
    div.stDownloadButton > button {
        background-color: var(--bg-elevated) !important;
        color: var(--brand-teal) !important;
        border: 1px solid var(--brand-teal) !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
    }

    /* Footer */
    .ap-footer {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        padding: 2rem;
        margin-top: 2.5rem;
        display: grid;
        grid-template-columns: 1.4fr 1fr 1fr;
        gap: 2rem;
        font-size: 0.9rem;
        color: var(--text-secondary);
    }
    .ap-footer h4 {
        font-size: 0.95rem;
        font-weight: 700;
        margin: 0 0 0.65rem 0;
        color: var(--text-primary);
    }

    /* -----------------------------------------------------------------------
       Fixed Right-Side Dark-Theme AI Assistant Panel
       ----------------------------------------------------------------------- */
    section[data-testid="stSidebar"] {
        position: fixed !important;
        left: auto !important;
        right: 0 !important;
        top: 0 !important;
        height: 100vh !important;
        width: 380px !important;
        max-width: 90vw !important;
        background: linear-gradient(180deg, #090D16 0%, #05070B 100%) !important;
        color: #F8FAFC !important;
        border-left: 1px solid rgba(34, 211, 238, 0.22) !important;
        box-shadow: -12px 0 36px rgba(0, 0, 0, 0.65) !important;
        transform: translateX(0) !important;
        z-index: 1000 !important;
    }

    section[data-testid="stSidebar"] > div:first-child {
        padding: 1.25rem 1.15rem !important;
        height: 100% !important;
        overflow-y: auto !important;
    }

    /* Keep main content clear of the fixed right-side panel on desktop */
    @media (min-width: 901px) {
        div[data-testid="stAppViewContainer"] {
            padding-right: 380px !important;
            box-sizing: border-box !important;
        }
        section[data-testid="stMain"],
        div[data-testid="stMain"] {
            width: 100% !important;
            margin-right: 0 !important;
            overflow-x: hidden !important;
        }
    }

    /* Bright text & headings inside dark sidebar */
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown {
        color: #F8FAFC !important;
    }

    section[data-testid="stSidebar"] .stCaption,
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #38BDF8 !important;
    }

    /* Bright high-contrast pill buttons inside dark sidebar */
    section[data-testid="stSidebar"] button {
        background: rgba(34, 211, 238, 0.1) !important;
        color: #22D3EE !important;
        border: 1px solid rgba(34, 211, 238, 0.35) !important;
        font-weight: 600 !important;
        font-size: 0.82rem !important;
        border-radius: 999px !important;
        padding: 0.45rem 0.85rem !important;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25) !important;
        transition: all 0.2s ease !important;
    }
    section[data-testid="stSidebar"] button:hover {
        background: linear-gradient(135deg, #06B6D4, #3B82F6) !important;
        color: #FFFFFF !important;
        border-color: transparent !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 16px rgba(34, 211, 238, 0.4) !important;
    }
    section[data-testid="stSidebar"] button p {
        color: inherit !important;
    }

    /* Glassmorphic chat container & messages */
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(15, 23, 42, 0.45) !important;
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-radius: 14px !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatMessage"] {
        background: rgba(30, 41, 59, 0.65) !important;
        border: 1px solid rgba(148, 163, 184, 0.15) !important;
        border-radius: 12px !important;
        padding: 0.75rem 0.9rem !important;
        color: #F8FAFC !important;
    }

    /* Sleek dark chat input with cyan glow */
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] {
        background-color: #0F172A !important;
        border: 1px solid rgba(34, 211, 238, 0.35) !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35) !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] textarea {
        color: #F8FAFC !important;
        caret-color: #22D3EE !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] textarea::placeholder {
        color: #94A3B8 !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatInput"] button {
        background: #22D3EE !important;
        color: #0B1120 !important;
    }

    /* Hide default left sidebar collapse button */
    button[kind="headerNoPadding"],
    div[data-testid="stSidebarCollapseButton"] {
        display: none !important;
    }

    /* Responsive adjustments */
    @media (max-width: 900px) {
        .ap-hero-card {
            grid-template-columns: 1fr;
            padding: 1.5rem;
        }
        .ap-grid-3, .ap-footer {
            grid-template-columns: 1fr;
        }
        .ap-nav-links {
            display: none;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 3. Fixed Right-Side Panel: Agentic AI Chatbot
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        f"""
        <div style="
            background: rgba(34, 211, 238, 0.06);
            border: 1px solid rgba(34, 211, 238, 0.2);
            border-radius: 14px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.85rem;
        ">
            <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:0.3rem;">
                <span style="font-family:'Plus Jakarta Sans',sans-serif; font-weight:800; font-size:1.05rem; color:#F8FAFC;">
                    AquaPulse AI
                </span>
                <span style="font-size:0.72rem; font-weight:600; color:#22D3EE; background:rgba(34,211,238,0.12); padding:2px 8px; border-radius:999px;">
                    ● Online
                </span>
            </div>
            <div style="font-size:0.78rem; color:#94A3B8; line-height:1.4;">
                Inspecting <strong style="color:#E2E8F0;">{selected_lake['name']}</strong> · {selected_date_str}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = [
            {
                "role": "assistant",
                "content": (
                    f"Hi! I'm inspecting **{selected_lake['name']}** on **{selected_date_str}** "
                    f"(Risk: **{row['risk_level']}**, NDCI P90: **{row['NDCI_p90']:.3f}**). "
                    "Ask me what any index means or where field teams should sample."
                ),
            }
        ]

    # Quick starter question buttons for students
    q_col1, q_col2 = st.columns(2)
    quick_q = None
    if q_col1.button("Explain this score", use_container_width=True):
        quick_q = "Explain the current risk score, NDCI, and NDTI in simple words."
    if q_col2.button("Where to sample?", use_container_width=True):
        quick_q = "Where should a field team sample first and what parameters should they test?"

    chat_container = st.container(height=420)
    with chat_container:
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    user_input = st.chat_input("Ask a question in simple words...")
    active_prompt = quick_q or user_input

    if active_prompt:
        st.session_state.chat_messages.append({"role": "user", "content": active_prompt})
        answer = run_lake_agent(
            lake_id=selected_lake["id"],
            lake_name=selected_lake["name"],
            zone=selected_lake["zone"],
            df=df,
            selected_idx=st.session_state.pass_idx,
            user_question=active_prompt,
        )
        st.session_state.chat_messages.append({"role": "assistant", "content": answer})
        st.rerun()

# ---------------------------------------------------------------------------
# 4. Sticky Top Navigation Bar (Max 4 Links + 1 High-Contrast CTA)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="ap-navbar">
        <a href="#overview" class="ap-brand">AquaPulse</a>
        <div class="ap-nav-links">
            <a href="#overview">Overview</a>
            <a href="#features">What You Can Find</a>
            <a href="#telemetry">Live Telemetry</a>
            <a href="#b2g-scale">B2G &amp; Scale</a>
        </div>
        <a href="#telemetry" class="ap-nav-cta">Inspect Lake Data</a>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 5. Hero Section (Matches Reference Layout & Selected Pass Snapshot)
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div id="overview" class="ap-hero-card">
        <div>
            <div class="ap-pill">FOR STUDENTS &amp; RESEARCHERS</div>
            <h1 class="ap-hero-title">Urban Lake Eutrophication &amp; Algal Bloom Early Warning</h1>
            <p class="ap-hero-sub">
                Explore Sentinel-2 water quality indices (NDCI, NDTI) fused with Open-Meteo
                weather telemetry for {selected_lake['name']}, Hyderabad.
            </p>
            <a href="#telemetry" class="ap-primary-btn">Explore Live Telemetry &rarr;</a>
        </div>
        <div class="ap-snapshot-box">
            <div class="ap-snapshot-label">SELECTED PASS SNAPSHOT ({selected_date_str})</div>
            <div class="ap-kpi-grid">
                <div class="ap-kpi-item">
                    <div class="ap-kpi-title">Bloom Risk Tier</div>
                    <div class="ap-kpi-val">{row['risk_level']}</div>
                </div>
                <div class="ap-kpi-item">
                    <div class="ap-kpi-title">NDCI 90th %ile</div>
                    <div class="ap-kpi-val">{row['NDCI_p90']:.3f}</div>
                </div>
                <div class="ap-kpi-item">
                    <div class="ap-kpi-title">NDTI 90th %ile</div>
                    <div class="ap-kpi-val">{row['NDTI_p90']:.3f}</div>
                </div>
                <div class="ap-kpi-item">
                    <div class="ap-kpi-title">3-Day Rainfall</div>
                    <div class="ap-kpi-val">{row['rain_3d']:.1f} mm</div>
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 6. Social Proof / Credibility Strip (3 Cards)
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="ap-grid-3">
        <div class="ap-info-card">
            <div class="ap-card-title">{len(df)} Satellite Passes</div>
            <p class="ap-card-text">
                Curated Sentinel-2 observations from {start_date_str} to {end_date_str}.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">Multi-Sensor Fusion</div>
            <p class="ap-card-text">
                Combines spectral chlorophyll and turbidity indices with 3-day rainfall and 5-day temperature.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">Reproducible CSV Export</div>
            <p class="ap-card-text">
                Download the complete time-series dataset for academic modeling and lab validation.
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 7. "What You Can Find Here" + Interactive Telemetry Explorer
# ---------------------------------------------------------------------------
st.markdown('<h2 id="features" class="ap-section-heading">What You Can Find Here</h2>', unsafe_allow_html=True)

st.markdown(
    """
    <div class="ap-grid-3">
        <div class="ap-info-card">
            <div class="ap-card-title">Inlet Hotspot Detection</div>
            <p class="ap-card-text">
                Tracks 90th-percentile NDCI and NDTI values to flag localized algal buildup near nala inflows.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">Weather Lag Attribution</div>
            <p class="ap-card-text">
                Links post-rain nutrient runoff, warm surface temperatures, and calm winds to bloom risk scores.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">Hover AI Study Guide</div>
            <p class="ap-card-text">
                Move your cursor to the right edge of the screen anytime to ask plain-language questions about the data.
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown('<h2 id="telemetry" class="ap-section-heading">Interactive Telemetry &amp; Spatial Explorer</h2>', unsafe_allow_html=True)

ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.8, 0.8])
with ctrl1:
    lake_options = {lk["id"]: f"{lk['name']} ({lk['zone']})" for lk in available_lakes}
    chosen_id = st.selectbox(
        "Select Water Body",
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
        "Select Satellite Pass Date",
        min_value=0,
        max_value=len(df) - 1,
        value=st.session_state.pass_idx,
        format=f"Pass #%d",
    )
    if new_idx != st.session_state.pass_idx:
        st.session_state.pass_idx = new_idx
        st.rerun()

with ctrl3:
    st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
    st.download_button(
        "Download CSV",
        data=df.to_csv(index=False),
        file_name=f"{selected_lake['id']}_telemetry.csv",
        mime="text/csv",
        use_container_width=True,
    )

st.info(
    f"**Advisory Summary ({selected_date_str} — Risk Score {row['risk_score']:.2f}):** "
    f"NDCI P90 is **{row['NDCI_p90']:.3f}** ({row['ndci_change_pct']:+.1f}% vs. prior pass), "
    f"NDTI P90 is **{row['NDTI_p90']:.3f}**, 3-day rainfall is **{row['rain_3d']:.1f} mm**, "
    f"and 5-day average temperature is **{row['temp_5d']:.1f} °C**."
)

col_map, col_chart = st.columns([1, 1.35])

with col_map:
    st.markdown("**Inspection Zones & Inflow Hotspots**")
    marker_color = {"High": "#DC2626", "Moderate": "#D97706", "Low": "#0F766E"}.get(
        str(row["risk_level"]), "#2563EB"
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
    folium.LayerControl().add_to(m)
    st_folium(m, width=None, height=380, use_container_width=True)

with col_chart:
    st.markdown("**Multi-Sensor Time Series (NDCI, NDTI & Rainfall)**")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_median"],
            name="NDCI Median",
            line=dict(color="#64748B", width=1.8),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_p90"],
            name="NDCI 90th %ile",
            line=dict(color="#0F766E", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDTI_p90"],
            name="NDTI 90th %ile",
            line=dict(color="#2563EB", width=2),
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["date"],
            y=df["rain_3d"] / 100.0,
            name="3-Day Rain / 100",
            marker_color="rgba(37, 99, 235, 0.22)",
        )
    )
    fig.add_vline(x=row["date"], line_dash="dash", line_color="#DC2626")
    fig.update_layout(
        height=370,
        margin=dict(l=10, r=10, t=10, b=10),
        template="plotly_dark",
        paper_bgcolor="#0D1117",
        plot_bgcolor="#090D16",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# 8. Core Offerings / B2G & Scalability Grid + Footer
# ---------------------------------------------------------------------------
st.markdown('<h2 id="b2g-scale" class="ap-section-heading">Deployment &amp; Scalability Roadmap</h2>', unsafe_allow_html=True)

st.markdown(
    """
    <div class="ap-grid-3">
        <div class="ap-info-card">
            <div class="ap-card-title">Municipal Water Boards</div>
            <p class="ap-card-text">
                Prioritizes field sampling routes across urban lakes so teams inspect high-risk inlets first.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">Aquaculture Operations</div>
            <p class="ap-card-text">
                Provides early warning of warm, low-wind algal spikes that threaten dissolved oxygen levels.
            </p>
        </div>
        <div class="ap-info-card">
            <div class="ap-card-title">IoT Buoy Calibration</div>
            <p class="ap-card-text">
                Designed to pair satellite passes with low-cost in-situ sensors for continuous local calibration.
            </p>
        </div>
    </div>
    <div class="ap-footer">
        <div>
            <h4>AquaPulse Environmental Monitoring</h4>
            <p style="margin:0; line-height:1.6;">
                Low-cost satellite and weather early-warning platform built for students, researchers,
                municipal corporations, and water boards.
            </p>
        </div>
        <div>
            <h4>Data Sources</h4>
            <p style="margin:0; line-height:1.7;">
                Copernicus Sentinel-2 SR<br>
                Open-Meteo Historical Weather<br>
                Google Earth Engine
            </p>
        </div>
        <div>
            <h4>Quick Links</h4>
            <p style="margin:0; line-height:1.7;">
                <a href="#overview" style="color:#0F766E; text-decoration:none;">Overview</a><br>
                <a href="#telemetry" style="color:#0F766E; text-decoration:none;">Live Telemetry</a><br>
                <a href="#b2g-scale" style="color:#0F766E; text-decoration:none;">B2G Deployment</a>
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)