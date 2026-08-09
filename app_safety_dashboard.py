"""
Safety Command Center
======================
An HSE (Health, Safety, Environment) incident-monitoring dashboard built with
Streamlit + Plotly.

Purpose
-------
Gives an HSE manager a single screen to:
  1. Filter incident history by site, date range, and incident type.
  2. See headline KPIs (volume, average severity, critical-incident count)
     with a trend indicator vs. the prior period.
  3. Get an automatic red/green alert when critical (Sev >= 4) incidents
     exceed a user-configurable safety threshold.
  4. Spot patterns over time, by category, and spatially/temporally
     (a map when GPS data exists, otherwise a day-of-week x shift heatmap).
  5. Export whatever slice of data is currently on screen as a CSV.

The app runs standalone with a simulated dataset if no CSV is uploaded, so it
can be demoed or graded without any external file.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from datetime import timedelta
from pathlib import Path

# --- PAGE CONFIG ---
# Wide layout gives KPI cards and side-by-side charts room to breathe.
st.set_page_config(layout="wide", page_title="Safety Command Center", page_icon="🦺")

# Provided HSE dataset (Capstone safety data), loaded by default so the
# dashboard shows real data on first run without requiring an upload.
ROOT = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = ROOT / "data" / "safety_incidents_kenya.csv"

# A colorblind-safe, fixed-order qualitative palette. Using ONE named palette
# everywhere (instead of letting each chart pick its own default colorway)
# means "Slip/Trip/Fall" or "Refinery North" reads as the same color no matter
# which chart it appears in.
CATEGORICAL_PALETTE = px.colors.qualitative.Safe
# Sequential (single-hue) scale for anything representing MAGNITUDE (density,
# incident counts in a heatmap). A single hue ramp is used -- never a rainbow
# scale -- because rainbow scales imply category boundaries that aren't there.
SEQUENTIAL_SCALE = "YlOrRd"
# Reserved status colors for the alert banner / KPI deltas. These are never
# reused as categorical colors so "red" always means "bad" on this page.
STATUS_GOOD = "#2E7D32"
STATUS_BAD = "#C62828"

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHIFT_ORDER = ["Day (06:00-14:00)", "Evening (14:00-22:00)", "Night (22:00-06:00)"]


# --- DATA GENERATION (fallback when no CSV is uploaded) ---
def _assign_shift(hour: int) -> str:
    """Bucket an hour-of-day into one of three 8-hour operating shifts."""
    if 6 <= hour < 14:
        return "Day (06:00-14:00)"
    elif 14 <= hour < 22:
        return "Evening (14:00-22:00)"
    else:
        return "Night (22:00-06:00)"


def _generate_simulated_data(n_rows: int = 750, seed: int = 42) -> pd.DataFrame:
    """Build a realistic-looking simulated HSE incident log.

    Site coordinates are fixed per site (with small jitter) so the map view
    has something meaningful to plot, and incident types / severities are
    drawn from weighted distributions rather than uniformly -- most real HSE
    logs are dominated by minor near-misses and slips, with critical events
    being comparatively rare.
    """
    rng = np.random.default_rng(seed)

    sites = {
        "Refinery North": (29.7604, -95.3698),
        "Refinery South": (29.5000, -95.1000),
        "Offshore Platform Alpha": (28.9000, -90.5000),
        "Chemical Plant East": (29.8000, -94.9000),
        "Logistics Hub West": (30.1000, -95.6000),
    }

    incident_types = {
        "Slip/Trip/Fall": 0.26,
        "Near Miss": 0.22,
        "Equipment Malfunction": 0.15,
        "Manual Handling Injury": 0.10,
        "Vehicle Incident": 0.09,
        "Chemical Exposure": 0.09,
        "Fire/Explosion Hazard": 0.05,
        "Confined Space Incident": 0.04,
    }

    site_names = list(sites.keys())
    site_choice = rng.choice(site_names, size=n_rows, p=[0.28, 0.22, 0.18, 0.17, 0.15])

    type_names = list(incident_types.keys())
    type_probs = list(incident_types.values())
    type_choice = rng.choice(type_names, size=n_rows, p=type_probs)

    # Severity skewed toward minor incidents (1-2), critical (4-5) is the tail.
    severity = rng.choice([1, 2, 3, 4, 5], size=n_rows, p=[0.35, 0.28, 0.20, 0.12, 0.05])

    # Spread incidents over the trailing 365 days, with hour-of-day weighted
    # toward daytime/evening operating hours (fewer incidents logged at 3am).
    days_ago = rng.integers(0, 365, size=n_rows)
    base_date = pd.Timestamp.today().normalize() - pd.to_timedelta(days_ago, unit="D")
    hour_weights = np.array(
        [1, 1, 1, 1, 1, 2, 4, 6, 7, 7, 6, 6, 6, 6, 6, 6, 7, 6, 4, 3, 2, 2, 1, 1], dtype=float
    )
    hour_weights /= hour_weights.sum()
    hours = rng.choice(np.arange(24), size=n_rows, p=hour_weights)
    dates = base_date + pd.to_timedelta(hours, unit="h")

    lat_base = np.array([sites[s][0] for s in site_choice])
    lon_base = np.array([sites[s][1] for s in site_choice])
    lat = lat_base + rng.normal(0, 0.03, size=n_rows)
    lon = lon_base + rng.normal(0, 0.03, size=n_rows)

    df = pd.DataFrame(
        {
            "date": dates,
            "site": site_choice,
            "incident_type": type_choice,
            "severity": severity,
            "latitude": lat,
            "longitude": lon,
        }
    ).sort_values("date").reset_index(drop=True)
    return df


# `@st.cache_data` hashes the function's inputs (here: the uploaded file's
# bytes / the default data path, or neither) and caches the returned
# DataFrame. Without this, Streamlit would re-read the CSV / regenerate 750
# simulated rows on *every* widget interaction (every filter change triggers
# a full script rerun), which is wasteful and would make the sliders and
# multiselects feel laggy.
@st.cache_data
def load_data(uploaded_file, default_path: Path) -> pd.DataFrame:
    """Load incidents, in priority order:

    1. A CSV uploaded via the sidebar (user override).
    2. The provided HSE dataset shipped in `data/` (Capstone safety data).
    3. A simulated dataset, only if neither of the above is available, so the
       dashboard still runs standalone for a demo/grading environment.
    """
    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
    elif default_path.exists():
        df = pd.read_csv(default_path)
    else:
        df = _generate_simulated_data()

    # Normalize to a single `date` column: the provided dataset splits date
    # and time into `incident_date` / `incident_time` instead of one `date`
    # field, so combine them here rather than pushing that quirk downstream.
    if "date" not in df.columns and "incident_date" in df.columns:
        if "incident_time" in df.columns:
            df["date"] = pd.to_datetime(
                df["incident_date"].astype(str) + " " + df["incident_time"].astype(str),
                errors="coerce",
            )
        else:
            df["date"] = pd.to_datetime(df["incident_date"])
    else:
        df["date"] = pd.to_datetime(df["date"])

    # Derive time-based helper columns if the source CSV didn't include them,
    # so downstream charts can rely on these columns always being present.
    if "hour" not in df.columns:
        df["hour"] = df["date"].dt.hour
    if "day_of_week" not in df.columns:
        df["day_of_week"] = df["date"].dt.day_name()
    if "shift" not in df.columns:
        df["shift"] = df["hour"].apply(_assign_shift)

    return df


# --- SIDEBAR ---
st.sidebar.header("🦺 Safety Command Center")
st.sidebar.caption("Upload your own incident log or explore with simulated data.")

uploaded_file = st.sidebar.file_uploader(
    "Upload HSE incident CSV (optional)", type=["csv"], key="uploader"
)
df = load_data(uploaded_file, DEFAULT_DATA_PATH)

if uploaded_file is not None:
    st.sidebar.success("Showing uploaded incident log.")
elif DEFAULT_DATA_PATH.exists():
    st.sidebar.info(f"Showing provided dataset: {DEFAULT_DATA_PATH.name}")
else:
    st.sidebar.warning("No dataset found — showing simulated demo data.")

st.sidebar.markdown("### Filters")

# All three filters default to "everything selected" so the dashboard shows
# the full dataset on first load, and only narrows down once the user acts.
site_options = sorted(df["site"].dropna().unique())
selected_sites = st.sidebar.multiselect(
    "Site / Location", options=site_options, default=site_options, key="site_filter"
)

min_date, max_date = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input(
    "Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
    key="date_filter",
)
# st.date_input returns a single date while the user has only picked the
# start of the range -- guard against that instead of crashing on unpacking.
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    single = date_range[0] if isinstance(date_range, (tuple, list)) else date_range
    start_date, end_date = single, single

type_options = sorted(df["incident_type"].dropna().unique())
selected_types = st.sidebar.multiselect(
    "Incident Type", options=type_options, default=type_options, key="type_filter"
)

st.sidebar.markdown("### Alert Settings")
# The "safe" threshold for critical incidents is exposed as a slider rather
# than a hard-coded constant because what counts as acceptable risk varies by
# site, audit period, and company risk appetite -- letting the user tune it
# live keeps the same alert logic reusable across teams without touching code.
critical_threshold = st.sidebar.slider(
    "Critical Alert Threshold (Sev ≥ 4 count)",
    min_value=0,
    max_value=100,
    value=20,
    step=1,
    key="threshold_slider",
    help="If the number of severity-4+ incidents in the filtered view exceeds this, a warning is raised.",
)

# --- APPLY FILTERS ONCE ---
# The mask below is built a single time. Every KPI and every chart on the
# page reads from `filtered_df` (or the `prev_df` comparison window computed
# from it) rather than re-filtering `df` independently. This guarantees the
# numbers on screen are always mutually consistent, and means adding a new
# chart later never risks it using a stale or differently-filtered slice.
mask = (
    df["site"].isin(selected_sites)
    & df["incident_type"].isin(selected_types)
    & (df["date"].dt.date >= start_date)
    & (df["date"].dt.date <= end_date)
)
filtered_df = df[mask].copy()

st.title("🦺 Safety Command Center")
st.caption(f"Showing {len(filtered_df):,} incidents from {start_date} to {end_date}")

# Handle the empty-result edge case up front so nothing below has to guard
# against it individually.
if filtered_df.empty:
    st.info("No incidents match the current filters. Try widening the date range or selecting more sites/types.")
    st.stop()

# --- COMPARISON WINDOW (for KPI deltas) ---
# Compare the filtered period against an equal-length window immediately
# preceding it (same sites/types) so the KPI deltas reflect a real trend
# rather than an arbitrary fixed baseline.
period_days = (end_date - start_date).days + 1
prev_end = start_date - timedelta(days=1)
prev_start = prev_end - timedelta(days=period_days - 1)
prev_mask = (
    df["site"].isin(selected_sites)
    & df["incident_type"].isin(selected_types)
    & (df["date"].dt.date >= prev_start)
    & (df["date"].dt.date <= prev_end)
)
prev_df = df[prev_mask]

# --- KPIs ---
total_incidents = len(filtered_df)
avg_severity = filtered_df["severity"].mean()
critical_count = int((filtered_df["severity"] >= 4).sum())

prev_total = len(prev_df) if not prev_df.empty else None
prev_avg_severity = prev_df["severity"].mean() if not prev_df.empty else None
prev_critical = int((prev_df["severity"] >= 4).sum()) if not prev_df.empty else None

kpi1, kpi2, kpi3 = st.columns(3)
with kpi1:
    st.metric(
        "Total Incidents",
        f"{total_incidents:,}",
        # delta_color="inverse" paints an increase red and a decrease green,
        # because for every metric here, going UP is the bad direction.
        delta=f"{total_incidents - prev_total:+d} vs prior period" if prev_total is not None else None,
        delta_color="inverse",
    )
with kpi2:
    st.metric(
        "Average Severity",
        f"{avg_severity:.1f}",
        delta=f"{avg_severity - prev_avg_severity:+.1f} vs prior period" if prev_avg_severity is not None else None,
        delta_color="inverse",
    )
with kpi3:
    st.metric(
        "Critical Incidents (Sev ≥ 4)",
        f"{critical_count:,}",
        delta=f"{critical_count - prev_critical:+d} vs prior period" if prev_critical is not None else None,
        delta_color="inverse",
    )

# --- ALERT BANNER ---
if critical_count > critical_threshold:
    st.warning("⚠️ Critical incident count exceeds safe threshold — review Sev 4+ incidents immediately.")
else:
    st.success(
        f"✅ Critical incident count ({critical_count}) is within the safe threshold ({critical_threshold})."
    )

st.divider()

# --- CHARTS: TIME SERIES ---
# For long date ranges, a daily line is too noisy to read, so it's
# auto-aggregated to weekly once the window exceeds ~90 days. This keeps the
# chart legible without adding another control the user has to think about.
span_days = (end_date - start_date).days
freq, freq_label = ("W", "Week") if span_days > 90 else ("D", "Day")
ts = (
    filtered_df.set_index("date")
    .resample(freq)
    .size()
    .reset_index(name="Incidents")
)
fig_ts = px.line(
    ts,
    x="date",
    y="Incidents",
    markers=(freq == "D"),
    title=f"Incidents Over Time ({freq_label}ly)",
)
# Single-series line: a distinct accent color is enough, no legend needed.
fig_ts.update_traces(line_color=CATEGORICAL_PALETTE[0])
fig_ts.update_layout(xaxis_title="Date", yaxis_title="Incident Count", hovermode="x unified")
st.plotly_chart(fig_ts, use_container_width=True, key="chart_timeseries")

# --- CHARTS: CATEGORICAL BREAKDOWN ---
col_type, col_site = st.columns(2)

with col_type:
    # Horizontal bar chosen over pie for incident TYPE: there can be more
    # than 5 categories and long labels, and bars make magnitude comparisons
    # across many categories far easier to read than pie slices.
    type_counts = (
        filtered_df["incident_type"].value_counts().reset_index()
    )
    type_counts.columns = ["incident_type", "count"]
    fig_type = px.bar(
        type_counts.sort_values("count"),
        x="count",
        y="incident_type",
        orientation="h",
        color="incident_type",
        color_discrete_sequence=CATEGORICAL_PALETTE,
        title="Incidents by Type",
    )
    fig_type.update_layout(showlegend=False, xaxis_title="Incident Count", yaxis_title="")
    st.plotly_chart(fig_type, use_container_width=True, key="chart_type")

with col_site:
    # Pie chosen here since sites are few (typically <=6) -- a donut works
    # well for a small part-to-whole comparison like "share of incidents per
    # site" without the label-crowding pie charts suffer from at scale.
    site_counts = filtered_df["site"].value_counts().reset_index()
    site_counts.columns = ["site", "count"]
    fig_site = px.pie(
        site_counts,
        names="site",
        values="count",
        color="site",
        color_discrete_sequence=CATEGORICAL_PALETTE,
        hole=0.45,
        title="Incidents by Site",
    )
    fig_site.update_traces(textinfo="percent+label")
    st.plotly_chart(fig_site, use_container_width=True, key="chart_site")

# --- CHARTS: SPATIAL OR TEMPORAL PATTERN ---
has_geo = (
    {"latitude", "longitude"}.issubset(filtered_df.columns)
    and filtered_df["latitude"].notna().any()
    and filtered_df["longitude"].notna().any()
)

if has_geo:
    # Density map weighted by severity: geographic clustering of *severe*
    # incidents is more actionable than raw incident location alone.
    fig_map = px.density_mapbox(
        filtered_df.dropna(subset=["latitude", "longitude"]),
        lat="latitude",
        lon="longitude",
        z="severity",
        radius=25,
        center=dict(lat=filtered_df["latitude"].mean(), lon=filtered_df["longitude"].mean()),
        zoom=5,
        mapbox_style="carto-positron",
        color_continuous_scale=SEQUENTIAL_SCALE,
        title="Incident Density Map (weighted by severity)",
    )
    fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig_map, use_container_width=True, key="chart_map")
else:
    # No coordinates: fall back to a day-of-week x shift heatmap, which
    # surfaces *when* incidents cluster instead of *where*. A single-hue
    # sequential scale is used (never a rainbow) since this encodes count,
    # a pure magnitude, with no natural midpoint.
    pivot = (
        filtered_df.pivot_table(
            index="day_of_week", columns="shift", values="incident_type", aggfunc="count", fill_value=0
        )
        .reindex(index=DAY_ORDER)
        .reindex(columns=[s for s in SHIFT_ORDER if s in filtered_df["shift"].unique()])
    )
    fig_heat = px.imshow(
        pivot,
        text_auto=True,
        color_continuous_scale=SEQUENTIAL_SCALE,
        aspect="auto",
        title="Incident Hotspots: Day of Week × Shift",
        labels=dict(color="Incidents"),
    )
    fig_heat.update_layout(xaxis_title="Shift", yaxis_title="Day of Week")
    st.plotly_chart(fig_heat, use_container_width=True, key="chart_heatmap")

st.divider()

# --- EXPORT ---
st.subheader("Export")
csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="📥 Download Filtered Data (CSV)",
    data=csv_bytes,
    file_name=f"hse_incidents_{start_date}_{end_date}.csv",
    mime="text/csv",
    key="download_btn",
)
