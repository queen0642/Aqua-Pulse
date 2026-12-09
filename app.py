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

# --- Custom Styling ---
st.markdown(
    """
    <style>
    /* Clean page padding and typography */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }
    /* Metric cards */
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 18px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetric"] label {
        font-size: 0.82rem;
        font-weight: 600;
        color: #475569;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-size: 1.55rem;
        font-weight: 700;
        color: #0f172a;
    }
    /* Advisory banner */
    .advisory-card {
        border-radius: 12px;
        padding: 16px 20px;
        margin: 0.75rem 0 1.25rem 0;
        border-left: 5px solid;
        line-height: 1.55;
    }
    .advisory-high {
        background-color: #fef2f2;
        border-color: #dc2626;
        color: #7f1d1d;
    }
    .advisory-moderate {
        background-color: #fffbeb;
        border-color: #d97706;
        color: #78350f;
    }
    .advisory-low {
        background-color: #ecfdf5;
        border-color: #059669;
        color: #064e3b;
    }
    .advisory-title {
        font-size: 1.02rem;
        font-weight: 700;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .advisory-body {
        font-size: 0.93rem;
        margin-bottom: 4px;
    }
    /* Section headers */
    .section-header {
        font-size: 1.08rem;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 0.5rem;
    }
    /* Hide footer */
    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

# --- Header ---
st.title("🌊 AquaPulse")
st.caption(
    "Urban Lake Eutrophication & Algal Bloom Early Warning • Sentinel-2 (NDCI, NDTI) + Open-Meteo Weather"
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
        """
        <div style="background:#f1f5f9; padding:10px 14px; border-radius:10px; margin-bottom:14px; font-size:0.9rem;">
            <strong>Lake:</strong> Hussain Sagar, Hyderabad<br>
            <strong>Passes:</strong> {n} observations<br>
            <strong>Range:</strong> {start} → {end}
        </div>
        """.format(n=len(df), start=date_labels[0], end=date_labels[-1]),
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

# --- Top 4 KPI Cards ---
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

# --- Plain-English Advisory Card ---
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

# --- Main Map + Trend Chart ---
col_map, col_chart = st.columns([1, 1.45], gap="large")

with col_map:
    st.markdown('<div class="section-header">📍 Hussain Sagar Inspection Zones</div>', unsafe_allow_html=True)
    badge_color = {"Low": "#059669", "Moderate": "#d97706", "High": "#dc2626"}.get(row["risk_level"], "#2563eb")
    m = folium.Map(location=[17.4239, 78.4738], zoom_start=13, tiles="CartoDB positron")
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
    st.markdown('<div class="section-header">📈 NDCI, NDTI & Rainfall Over Time</div>', unsafe_allow_html=True)
    fig = go.Figure()
    if show_median:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["NDCI_median"],
                name="NDCI Median",
                line=dict(color="#14b8a6", width=2, dash="dot"),
            )
        )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDCI_p90"],
            name="NDCI P90 (Hotspot)",
            line=dict(color="#0f766e", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["NDTI_p90"],
            name="NDTI P90 (Turbidity)",
            line=dict(color="#f59e0b", width=2),
        )
    )
    if show_rain:
        fig.add_trace(
            go.Bar(
                x=df["date"],
                y=df["rain_3d"] / 100.0,
                name="3-Day Rain (/100)",
                marker_color="rgba(59, 130, 246, 0.35)",
            )
        )
    fig.add_vline(x=row["date"], line_dash="dash", line_color="#dc2626", line_width=2)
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

# --- Secondary Tabs: Spatial Map & Data Table ---
tab_spatial, tab_data = st.tabs(["🛰️ Sentinel-2 NDCI Spatial Map", "📊 Observation Data Table"])

with tab_spatial:
    if os.path.exists("ndci_map.png"):
        st.image("ndci_map.png", use_container_width=True)
    else:
        st.info("No `ndci_map.png` found in the workspace.")

with tab_data:
    st.dataframe(df, use_container_width=True, hide_index=True)
