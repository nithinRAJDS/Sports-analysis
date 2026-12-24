# Bundesliga Match Intelligence: runnable starter project

Based on the supplied capstone specification. This is a **functional starter**, not a completed rubric-compliant capstone. No live data, model accuracy, or SQL performance numbers are fabricated.

## Setup
1. Install Python 3.10+ and Docker.
2. `python -m venv .venv` and activate it.
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env`.
5. `docker compose up -d`
6. `python -m src.pipeline --mode full`
7. `streamlit run app.py`
8. `pytest -q`

Rebuild using cached raw data: `python -m src.pipeline --mode full --offline`.
Incremental refresh: `python -m src.pipeline --mode incremental`.

## Architecture
OpenLigaDB -> cached JSON -> parser -> PostgreSQL -> Elo & Monte Carlo -> SQL-only Streamlit.

## Important limitations / remaining work
- Model parameters (K=20, home bonus=65, Poisson goal means) are **illustrative and not fitted**. Predictions are not calibrated or validated for real-world use.
- The PDF requires 7+ additional normalized tables, including goal, venue, official table validation and richer simulation snapshots. This starter implements a smaller schema.
- The PDF requires 18 SQL analyses, ground-truth reconciliation, 12 substantive data-quality rules, robust incremental matchday fetching, fitted parameters, calibration, baseline comparisons and performance evidence. These are **not yet complete**.
- This pipeline refreshes full current-season JSON rather than individual matchdays. It does not store every API response or official tables.
- The current simulator uses latest ratings even when simulating older seasons: **historical simulation is retrospective and not leakage-safe**. It is an exploratory display, not a trustworthy historical forecast. It also does not simulate all past matchday snapshots.
- Elo backtesting uses chronological matches, but 2010-2018 parameters are not tuned; tune on training only before reporting test accuracy.
- No actual API data or PostgreSQL database is bundled. Live download and database are required.
- Raw API fields and results can change; inspect actual payloads and confirm resultTypeID before production deployment.
- SQL index timing requires a real database and must not be invented.

## Suggested next steps
Complete schema and ground-truth validation first, then train/tune Elo and Poisson on 2010-2018, save pre-match snapshots, run genuinely as-of simulations, calibrate on held-out seasons, and only then deploy.
