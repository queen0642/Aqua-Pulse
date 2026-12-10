import os
import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="AquaPulse — Urban Lake Early Warning",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_FILE = "aquapulse_cached.csv"

# --- Custom Styling & Sliding Animations ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

    :root {
        --primary: #0F766E;
        --primary-dark: #115E59;
        --accent: #0284C7;
        --accent-hover: #0369A1;
        --bg-page: #F8FAFC;
        --bg-surface: #FFFFFF;
        --text-main: #0F172A;
        --text-muted: #475569;
        --border-subtle: #E2E8F0;
    }

    html {
        scroll-behavior: smooth;
    }

    .stApp {
        background-color: var(--bg-page);
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: var(--text-main);
    }

    h1, h2, h3, .ap-heading {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        letter-spacing: -0.02em;
    }

    .block-container {
        padding-top: 1rem;
        padding-bottom: 3rem;
        max-width: 1320px;
    }

    /* Sliding Animations */
    @keyframes slideUpFade {
        from {
            opacity: 0;
            transform: translateY(22px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    @keyframes slideInLeft {
        from {
            opacity: 0;
            transform: translateX(-24px);
        }
        to {
            opacity: 1;
            transform: translateX(0);
        }
    }

    @keyframes slideInRight {
        from {
            opacity: 0;
            transform: translateX(24px);
        }
        to {
            opacity: 1;
            transform: translateX(0);
        }
    }

    .anim-slide-up {
        animation: slideUpFade 0.65s cubic-bezier(0.16, 1, 0.3, 1) both;
    }
    .anim-slide-left {
        animation: slideInLeft 0.65s cubic-bezier(0.16, 1, 0.3, 1) both;
    }
    .anim-slide-right {
        animation: slideInRight 0.65s cubic-bezier(0.16, 1, 0.3, 1) 0.1s both;
    }
    .delay-1 { animation-delay: 0.08s; }
    .delay-2 { animation-delay: 0.16s; }
    .delay-3 { animation-delay: 0.24s; }

    @media (prefers-reduced-motion: reduce) {
        .anim-slide-up, .anim-slide-left, .anim-slide-right {
            animation: none !important;
        }
    }

    /* Sticky Top Navigation */
    .ap-navbar {
        position: sticky;
        top: 0;
        z-index: 999;
        background: rgba(255, 255, 255, 0.92);
        backdrop-filter: blur(10px);
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        padding: 0.75rem 1.5rem;
        margin-bottom: 2rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
    }

    .ap-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-weight: 800;
        font-size: 1.2rem;
        color: var(--primary);
        text-decoration: none;
    }

    .ap-nav-links {
        display: flex;
        align-items: center;
        gap: 1.75rem;
    }

    .ap-nav-links a {
        color: var(--text-muted);
        text-decoration: none;
        font-size: 0.92rem;
        font-weight: 500;
        transition: color 0.2s ease;
    }

    .ap-nav-links a:hover {
        color: var(--primary);
    }

    .ap-cta-btn {
        display: inline-block;
        background-color: var(--accent);
        color: #FFFFFF !important;
        font-weight: 600;
        font-size: 0.9rem;
        padding: 0.55rem 1.15rem;
        border-radius: 8px;
        text-decoration: none;
        transition: background-color 0.2s ease, transform 0.2s ease;
    }

    .ap-cta-btn:hover {
        background-color: var(--accent-hover);
        transform: translateY(-1px);
    }

    /* Hero Section */
    .ap-hero {
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 18px;
        padding: 2.75rem 2.5rem;
        margin-bottom: 2rem;
        display: grid;
        grid-template-columns: 1.25fr 0.95fr;
        gap: 2.5rem;
        align-items: center;
        box-shadow: 0 4px 20px rgba(15, 23, 42, 0.03);
    }

    .ap-hero-badge {
        display: inline-block;
        background: #F0FDFA;
        color: var(--primary);
        border: 1px solid #CCFBF1;
        font-size: 0.78rem;
        font-weight: 600;
        padding: 0.3rem 0.75rem;
        border-radius: 999px;
        margin-bottom: 1rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .ap-hero h1 {
        font-size: 2.35rem;
        font-weight: 800;
        line-height: 1.18;
        color: var(--text-main);
        margin: 0 0 1rem 0;
    }

    .ap-hero p {
        font-size: 1.05rem;
        line-height: 1.65;
        color: var(--text-muted);
        margin: 0 0 1.5rem 0;
        max-width: 540px;
    }

    .ap-hero-preview {
        background: var(--bg-page);
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        padding: 1.5rem;
    }

    .ap-preview-label {
        font-size: 0.75rem;
        font-weight: 600;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.75rem;
    }

    .ap-preview-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0.85rem;
    }

    .ap-preview-stat {
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 0.85rem 1rem;
    }

    .ap-preview-stat span {
        display: block;
        font-size: 0.78rem;
        color: var(--text-muted);
    }

    .ap-preview-stat strong {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.25rem;
        color: var(--primary);
    }

    /* Social Proof / Research Metrics */
    .ap-proof-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 1.25rem;
        margin-bottom: 2.25rem;
    }

    .ap-proof-card {
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }

    .ap-proof-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.05);
    }

    .ap-proof-card strong {
        display: block;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.35rem;
        color: var(--primary);
        margin-bottom: 0.25rem;
    }

    .ap-proof-card p {
        font-size: 0.9rem;
        color: var(--text-muted);
        margin: 0;
        line-height: 1.5;
    }

    /* Core Offerings 3-Column Grid */
    .ap-section-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.45rem;
        font-weight: 700;
        color: var(--text-main);
        margin: 0.5rem 0 1rem 0;
    }

    .ap-offerings-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 1.25rem;
        margin-bottom: 2.5rem;
    }

    .ap-offering-card {
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        padding: 1.5rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
    }

    .ap-offering-card:hover {
        transform: translateY(-3px);
        border-color: #99F6E4;
        box-shadow: 0 10px 24px rgba(15, 118, 110, 0.08);
    }

    .ap-offering-icon {
        font-size: 1.5rem;
        margin-bottom: 0.75rem;
    }

    .ap-offering-card h3 {
        font-size: 1.05rem;
        font-weight: 700;
        margin: 0 0 0.5rem 0;
        color: var(--text-main);
    }

    .ap-offering-card p {
        font-size: 0.92rem;
        line-height: 1.55;
        color: var(--text-muted);
        margin: 0;
    }

    /* Metric cards */
    div[data-testid="stMetric"] {
        background-color: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 14px 18px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        transition: transform 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
    }
    div[data-testid="stMetric"] label {
        font-size: 0.8rem;
        font-weight: 600;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.55rem;
        font-weight: 700;
        color: var(--text-main);
    }

    /* Advisory banner */
    .advisory-card {
        border-radius: 12px;
        padding: 18px 22px;
        margin: 1rem 0 1.5rem 0;
        border-left: 5px solid;
        line-height: 1.6;
        animation: slideUpFade 0.5s ease both;
    }
    .advisory-high {
        background-color: #FEF2F2;
        border-color: #DC2626;
        color: #7F1D1D;
    }
    .advisory-moderate {
        background-color: #FFFBEB;
        border-color: #D97706;
        color: #78350F;
    }
    .advisory-low {
        background-color: #ECFDF5;
        border-color: #059669;
        color: #064E3B;
    }
    .advisory-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.05rem;
        font-weight: 700;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .advisory-body {
        font-size: 0.94rem;
        margin-bottom: 4px;
    }

    .section-header {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 1.08rem;
        font-weight: 700;
        color: var(--text-main);
        margin-bottom: 0.65rem;
    }

    /* Footer */
    .ap-footer {
        margin-top: 3.5rem;
        padding: 2.25rem 2rem;
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        border-radius: 16px;
        display: grid;
        grid-template-columns: 1.5fr 1fr 1fr;
        gap: 2rem;
    }

    .ap-footer h4 {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.95rem;
        font-weight: 700;
        color: var(--text-main);
        margin: 0 0 0.75rem 0;
    }

    .ap-footer p, .ap-footer a {
        font-size: 0.88rem;
        color: var(--text-muted);
        line-height: 1.6;
        text-decoration: none;
        display: block;
        margin-bottom: 0.35rem;
    }

    .ap-footer a:hover {
        color: var(--primary);
    }

    /* Hide default Streamlit footer */
    footer {visibility: hidden;}

    /* Responsive Breakpoints */
    @media (max-width: 960px) {
        .ap-hero {
            grid-template-columns: 1fr;
            padding: 1.75rem 1.5rem;
        }
        .ap-proof-grid, .ap-offerings-grid, .ap-footer {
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

if not os.path.exists(DATA_FILE):
    st.error("Run `python prepare_data.py` first to generate `aquapulse_cached.csv`.")
    st.stop()

df = pd.read_csv(DATA_FILE)
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)
date_labels = df["date"].dt.strftime("%Y-%m-%d").tolist()

# --- Sidebar ---
with st.sidebar:
    st.header("Inspection Controls")
    st.markdown(
        f"""
        <div style="background:#F1F5F9; padding:12px 14px; border-radius:10px; margin-bottom:14px; font-size:0.9rem; border:1px solid #E2E8F0;">
            <strong>Lake:</strong> Hussain Sagar, Hyderabad<br>
            <strong>Passes:</strong> {len(df)} observations<br>
            <strong>Range:</strong> {date_labels[0]} → {date_labels[-1]}
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected_date_str = st.select_slider(
        "Satellite Pass Date",
        options=date_labels,
        value=date_labels[-1],
    )
    idx = date_labels.index(selected_date_str)
    row = df.iloc[idx]

    st.divider()
    st.subheader("Chart Layers")
    show_median = st.checkbox("Show NDCI Median", value=True)
    show_rain = st.checkbox("Show 3-Day Rainfall", value=True)

    st.divider()
    st.subheader("Risk Tier Legend")
    st.markdown(
        "🟢 **Low** — Routine tracking\n\n"
        "🟠 **Moderate** — Visual & inflow checks\n\n"
        "🔴 **High** — Urgent field sampling (24–48h)"
    )

    st.divider()
    st.download_button(
        "⬇️ Download Advisory CSV",
        data=df.to_csv(index=False),
        file_name="aquapulse_advisory.csv",
        mime="text/csv",
        use_container_width=True,
    )

# --- 1. Sticky Navigation ---
st.markdown(
    """
    <nav class="ap-navbar anim-slide-up">
        <a href="#overview" class="ap-brand">🌊 AquaPulse</a>
        <div class="ap-nav-links">
            <a href="#overview">Overview</a>
            <a href="#offerings">What You'll Find</a>
            <a href="#dashboard">Live Dashboard</a>
            <a href="#data-section">Data &amp; Maps</a>
        </div>
        <a href="#dashboard" class="ap-cta-btn">Inspect Latest Pass</a>
    </nav>
    """,
    unsafe_allow_html=True,
)

# --- 2. Hero Section ---
st.markdown(
    f"""
    <section id="overview" class="ap-hero">
        <div class="anim-slide-left">
            <span class="ap-hero-badge">For Students &amp; Researchers</span>
            <h1>Urban Lake Eutrophication &amp; Algal Bloom Early Warning</h1>
            <p>
                Explore Sentinel-2 water quality indices (NDCI, NDTI) fused with Open-Meteo weather telemetry for Hussain Sagar, Hyderabad.
            </p>
            <a href="#dashboard" class="ap-cta-btn">Explore Live Telemetry →</a>
        </div>
        <div class="ap-hero-preview anim-slide-right">
            <div class="ap-preview-label">Selected Pass Snapshot ({row['date'].strftime('%Y-%m-%d')})</div>
            <div class="ap-preview-grid">
                <div class="ap-preview-stat">
                    <span>Bloom Risk Tier</span>
                    <strong>{row['risk_level']}</strong>
                </div>
                <div class="ap-preview-stat">
                    <span>NDCI 90th %ile</span>
                    <strong>{row['NDCI_p90']:.3f}</strong>
                </div>
                <div class="ap-preview-stat">
                    <span>NDTI 90th %ile</span>
                    <strong>{row['NDTI_p90']:.3f}</strong>
                </div>
                <div class="ap-preview-stat">
                    <span>3-Day Rainfall</span>
                    <strong>{row['rain_3d']:.1f} mm</strong>
                </div>
            </div>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

# --- 3. Social Proof / Research Credibility ---
st.markdown(
    f"""
    <section class="ap-proof-grid">
        <div class="ap-proof-card anim-slide-up delay-1">
            <strong>{len(df)} Satellite Passes</strong>
            <p>Curated Sentinel-2 observations from {date_labels[0]} to {date_labels[-1]}.</p>
        </div>
        <div class="ap-proof-card anim-slide-up delay-2">
            <strong>Multi-Sensor Fusion</strong>
            <p>Combines spectral chlorophyll/turbidity indices with 3-day rainfall and 5-day temperature.</p>
        </div>
        <div class="ap-proof-card anim-slide-up delay-3">
            <strong>Reproducible CSV Export</strong>
            <p>Download the complete time-series dataset for academic modeling and lab validation.</p>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

# --- 4. Core Offerings (3-Column Grid) ---
st.markdown('<div id="offerings" class="ap-section-title">What You Can Find Here</div>', unsafe_allow_html=True)
st.markdown(
    """
    <section class="ap-offerings-grid">
        <div class="ap-offering-card anim-slide-up delay-1">
            <div class="ap-offering-icon">🛰️</div>
            <h3>Spatial Risk Mapping</h3>
            <p>Inspect northern inflow and western nala hotspot zones on an interactive Folium map.</p>
        </div>
        <div class="ap-offering-card anim-slide-up delay-2">
            <div class="ap-offering-icon">📈</div>
            <h3>Time-Series Telemetry</h3>
            <p>Compare NDCI P90, NDCI Median, NDTI turbidity, and 3-day rainfall across every pass.</p>
        </div>
        <div class="ap-offering-card anim-slide-up delay-3">
            <div class="ap-offering-icon">📋</div>
            <h3>Field Advisories &amp; Data</h3>
            <p>Review plain-English sampling guidance and export the full observation table as CSV.</p>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

# --- 5. Interactive Dashboard ---
st.markdown('<div id="dashboard" class="ap-section-title">Interactive Telemetry Dashboard</div>', unsafe_allow_html=True)

# Top 4 KPI Cards
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Observation Date",
    row["date"].strftime("%Y-%m-%d"),
    delta=f"Pass {idx + 1} of {len(df)}",
    delta_color="off",
)
c2.metric(
    "Bloom Risk Tier",
    row["risk_level"],
    delta=f"Score: {row['risk_score']:.2f}",
    delta_color="off",
)
c3.metric(
    "NDCI 90th %ile (Algae)",
    f"{row['NDCI_p90']:.3f}",
    delta=f"{row['ndci_change_pct']:+.1f}% vs prior",
    delta_color="inverse",
)
c4.metric(
    "NDTI 90th %ile (Turbidity)",
    f"{row['NDTI_p90']:.3f}",
    delta=f"Rain 3d: {row['rain_3d']:.1f} mm",
    delta_color="off",
)

# Plain-English Advisory Card
why_html = (
    f"<strong>Why:</strong> NDCI P90 = <strong>{row['NDCI_p90']:.3f}</strong> "
    f"({row['ndci_change_pct']:+.1f}% vs. prior pass), "
    f"NDTI P90 = <strong>{row['NDTI_p90']:.3f}</strong>, "
    f"3-day rain = <strong>{row['rain_3d']:.1f} mm</strong>, "
    f"5-day avg temp = <strong>{row['temp_5d']:.1f} °C</strong>, "
    f"3-day max wind = <strong>{row['wind_3d']:.1f} km/h</strong>."
)

if row["risk_level"] == "High":
    card_cls = "advisory-high"
    title_txt = "🔴 HIGH BLOOM-RISK TREND"
    action_txt = (
        "Prioritize field inspection near northern/western nala inlets and sheltered shorelines; "
        "collect chlorophyll-a, turbidity, dissolved oxygen, and cyanotoxin samples within 24–48 hours."
    )
elif row["risk_level"] == "Moderate":
    card_cls = "advisory-moderate"
    title_txt = "🟠 MODERATE RISK TREND"
    action_txt = (
        "Increase visual shoreline checks, inspect stormwater inflow screens, "
        "and schedule routine water sampling."
    )
else:
    card_cls = "advisory-low"
    title_txt = "🟢 LOW RISK"
    action_txt = "Continue routine satellite tracking and scheduled baseline sampling."

st.markdown(
    f"""
    <div class="advisory-card {card_cls}">
        <div class="advisory-title">{title_txt}</div>
        <div class="advisory-body">{why_html}</div>
        <div class="advisory-body"><strong>Recommended Action:</strong> {action_txt}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Main Map + Trend Chart
col_map, col_chart = st.columns([1, 1.45], gap="large")

with col_map:
    st.markdown('<div class="section-header">📍 Hussain Sagar Inspection Zones</div>', unsafe_allow_html=True)
    badge_color = {"Low": "#059669", "Moderate": "#D97706", "High": "#DC2626"}.get(row["risk_level"], "#0284C7")
    m = folium.Map(location=[17.4239, 78.4738], zoom_start=13, tiles="OpenStreetMap")
    folium.CircleMarker(
        location=[17.4315, 78.4730],
        radius=13,
        color=badge_color,
        fill=True,
        fill_color=badge_color,
        fill_opacity=0.65,
        tooltip=f"Northern Inflow Zone ({row['risk_level']})",
        popup=f"<b>Northern Inflow Zone</b><br>Risk: {row['risk_level']}<br>NDCI P90: {row['NDCI_p90']:.3f}",
    ).add_to(m)
    folium.CircleMarker(
        location=[17.4220, 78.4675],
        radius=11,
        color=badge_color,
        fill=True,
        fill_color=badge_color,
        fill_opacity=0.55,
        tooltip="Western Nala Inlet",
        popup=f"<b>Western Nala Inlet</b><br>NDTI P90: {row['NDTI_p90']:.3f}",
    ).add_to(m)
    st_folium(m, height=380, use_container_width=True)

with col_chart:
    st.markdown('<div class="section-header">📈 NDCI, NDTI &amp; Rainfall Over Time</div>', unsafe_allow_html=True)
    fig = go.Figure()
    if show_median:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["NDCI_median"],
                name="NDCI Median",
                line=dict(color="#14B8A6", width=2, dash="dot"),
            )
        )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_p90"],
            name="NDCI P90 (Hotspot)",
            line=dict(color="#0F766E", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDTI_p90"],
            name="NDTI P90 (Turbidity)",
            line=dict(color="#F59E0B", width=2),
        )
    )
    if show_rain:
        fig.add_trace(
            go.Bar(
                x=df["date"],
                y=df["rain_3d"] / 100.0,
                name="3-Day Rain (/100)",
                marker_color="rgba(2, 132, 199, 0.35)",
            )
        )
    fig.add_vline(x=row["date"], line_dash="dash", line_color="#DC2626", line_width=2)
    fig.update_layout(
        template="plotly_white",
        height=380,
        hovermode="x unified",
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis_title=None,
        yaxis_title="Index / Scaled Rain",
    )
    st.plotly_chart(fig, use_container_width=True)

# Secondary Tabs: Spatial Map & Data Table
st.markdown('<div id="data-section"></div>', unsafe_allow_html=True)
tab_spatial, tab_data = st.tabs(["🛰️ Sentinel-2 NDCI Spatial Map", "📊 Observation Data Table"])

with tab_spatial:
    if os.path.exists("ndci_map.png"):
        st.image("ndci_map.png", use_container_width=True)
    else:
        st.info("No `ndci_map.png` found in the workspace.")

with tab_data:
    st.dataframe(df, use_container_width=True, hide_index=True)

# --- 6. Clean Multi-Column Footer ---
st.markdown(
    """
    <footer class="ap-footer">
        <div>
            <h4>🌊 AquaPulse</h4>
            <p>Open urban lake eutrophication and algal bloom early-warning prototype for students and researchers.</p>
        </div>
        <div>
            <h4>Navigation</h4>
            <a href="#overview">Overview</a>
            <a href="#offerings">What You'll Find</a>
            <a href="#dashboard">Live Dashboard</a>
            <a href="#data-section">Data &amp; Maps</a>
        </div>
        <div>
            <h4>Data Sources</h4>
            <p>Sentinel-2 (NDCI &amp; NDTI)</p>
            <p>Open-Meteo Weather API</p>
            <p>Hussain Sagar, Hyderabad</p>
        </div>
    </footer>
    """,
    unsafe_allow_html=True,
)
