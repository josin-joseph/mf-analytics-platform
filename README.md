# MF Analytics Platform

Day 1 capstone workspace for mutual fund data ingestion and inspection.

## Project layout

- `data/raw/` — supplied public and demonstration CSV inputs, plus fetched mfapi.in NAV exports
- `data/processed/` — cleaned datasets produced by later ETL steps
- `notebooks/` — exploratory and analytics notebooks
- `sql/` — relational schema and SQL assets
- `dashboard/` — Power BI or Tableau deliverables
- `reports/` — project reports and data quality notes

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Day 1 commands

```powershell
python data_ingestion.py
python live_nav_fetch.py
python day2_pipeline.py
```

`data_ingestion.py` prints each CSV's shape, inferred dtypes, and first five rows, then writes `reports/data_quality_summary.md`. `live_nav_fetch.py` downloads NAV history for HDFC Top 100 Direct and the five requested key schemes into `data/raw/`.

`day2_pipeline.py` cleans the ten supplied datasets into `data/processed/`, creates and loads `bluestock_mf.db`, and regenerates `data_dictionary.md` and `reports/day2_load_summary.md`. The NAV output is calendar-expanded and marks carried-forward dates in `is_imputed`.
