# Safety Command Center — HSE Incident Monitoring Dashboard

A Streamlit + Plotly dashboard for monitoring Health, Safety, and Environment (HSE) incidents: filterable KPIs, a critical-incident alert threshold, and time/category/spatial breakdowns over an HSE incident log. (Originally built for the Week 7 lab.)

## Files

- `data/safety_incidents_kenya.csv`: Provided HSE dataset (Capstone safety data) — 445 incidents with site, department, shift, incident type, severity, coordinates, and control/training metrics.
- `app_safety_dashboard.py`: Streamlit + Plotly dashboard for HSE incident monitoring — sidebar filters (site, date range, incident type), headline KPIs with trend deltas vs. the prior period, a configurable critical-incident alert banner, time-series/categorical/spatial-or-temporal charts, and a CSV export of the filtered view.

### Data loading

`load_data()` (decorated with `@st.cache_data` so filter interactions don't re-read/regenerate data on every rerun) resolves the dataset in priority order:

1. A CSV uploaded via the sidebar file uploader, if provided.
2. `data/safety_incidents_kenya.csv` (the provided dataset above), loaded by default.
3. A simulated fallback dataset, only if neither of the above is present — keeps the app runnable standalone for a demo/grading environment with no data files.

## Run

```powershell
python -m pip install -r requirements.txt
streamlit run app_safety_dashboard.py
```
