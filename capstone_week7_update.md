# Capstone Progress Check — Week 7

**Team:** NULL_TERMINATORS (KPC Cohort, Inuka Fellowship, Power Learn Project)
**Capstone:** Predictive Maintenance for KPC Pipeline Pump Infrastructure
**Submitted by:** Eugene Obunde — Storytelling and ROI Lead
**Date:** 2026-08-10

## Did you start building your Capstone dashboard?

Not yet. Per our Implementation Rollout plan (Section 6 of the Capstone Proposal), we are currently in **Phase 1 — Discovery and Data Assessment**, within the Weeks 7–12 delivery window that runs up to the Capstone Showcase. The team's effort so far has gone into the proposal itself, the Week 6 model validation (94.2% classification accuracy, 84.3% failure-detection sensitivity, 2.4% false alarm rate, 105.9-hour RUL MAE on the synthetic 24-pump/4-depot dataset), and scoping what the dashboard needs to show — not yet into building it.

## What library are you using?

We're planning to go with web dev tooling rather than Streamlit/Plotly Dash — **Next.js** — for the dashboard, since it gives us more control over the stakeholder-facing UI Ingrid is designing and fits better with how we intend to eventually deploy this for KPC. Implementation is still Ingrid Miriam's workstream (Dashboard and Visualisation Lead) and hasn't started.

## One challenge anticipated in visualizing our specific Capstone data

Even at the planning stage, one challenge is already visible: our data is a **synthetic dataset of only 24 pumps across 4 depots**, generated to simulate vibration, temperature, pressure, and motor-current sensor readings plus derived rolling-window features. Designing visualizations that will later hold up against real KPC sensor/SCADA data (Section 7's data request) — rather than just looking clean on a small synthetic sample — means we have to be deliberate now about chart choices that scale, e.g., per-pump risk trends and Remaining-Useful-Life estimates with uncertainty, without over-fitting the dashboard design to quirks of the synthetic data.

## Next milestone

Complete Phase 1 discovery/data assessment, then begin Phase 2 (Environment Integration) and initial dashboard scaffolding.
