# MF Analytics Platform

An individual Bluestock Fintech capstone that turns ten mutual-fund datasets into a cleaned SQLite model, exploratory and performance analysis, risk outputs, and a four-page interactive dashboard.

## Project layout

| Path | Contents |
|---|---|
| `data/raw/` | Ten supplied source CSVs and six mfapi.in NAV exports |
| `data/processed/` | Cleaned and normalized CSVs used by analytics and BI |
| `notebooks/` | EDA, fund performance and advanced analytics notebooks, plus their builders |
| `sql/` | SQLite schema and ten analytical SQL queries |
| `bluestock_mf.db` | SQLite star schema built from processed data |
| `dashboard/` | Interactive HTML dashboard, four page images, and a four-page PDF export |
| `reports/` | Data quality notes, chart exports, analytical CSVs, final report and presentation |

## Setup

Python 3.10 or newer is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run the pipeline

Run the offline pipeline from the project root:

```powershell
.\.venv\Scripts\python.exe run_pipeline.py
```

This profiles the supplied inputs, cleans and loads the SQLite database, rebuilds the three notebooks and their analytics outputs, generates the interactive dashboard and page exports, then refreshes the final report. The command stops if any step fails.

To refresh the six mfapi.in NAV exports before processing:

```powershell
.\.venv\Scripts\python.exe run_pipeline.py --with-live-nav
```

The API refresh requires internet access. It writes raw scheme NAV snapshots to `data/raw/`; it does not silently merge them into the supplied 40-scheme NAV history.

Run individual components when needed:

```powershell
.\.venv\Scripts\python.exe data_ingestion.py
.\.venv\Scripts\python.exe day2_pipeline.py
.\.venv\Scripts\python.exe notebooks\build_eda_notebook.py
.\.venv\Scripts\python.exe notebooks\build_performance_notebook.py
.\.venv\Scripts\python.exe notebooks\build_advanced_notebook.py
.\.venv\Scripts\python.exe dashboard\build_dashboard.py
.\.venv\Scripts\python.exe reports\build_final_report.py
```

## Open the dashboard

Open `dashboard/bluestock_mf_dashboard.html` in a current desktop browser. It has four pages with filters, interactive Plotly charts, a sortable fund scorecard and NAV drill-through. The PNG page exports are in `dashboard/pages/`, and `dashboard/Dashboard.pdf` contains static page views.

The dashboard is supplied as HTML because Power BI Desktop was unavailable when this capstone was assembled. The project does not include a native `.pbix` file or a published Power BI Service/Tableau Public URL. `dashboard/model_relationships.md` and `dashboard/dashboard_measures.dax` document the intended BI relationships and measures.

## Data and coverage

The ten numbered source files cover fund master, daily NAV, AMC AUM, SIP inflows, category inflows, folio count, scheme performance, investor transactions, portfolio holdings and benchmark indices. Their column definitions and source mappings are in `data_dictionary.md`.

- Fund master: 40 schemes across 10 AMCs.
- NAV: January 2022 through May 2026. Calendar-expanded dates mark carried-forward values in `is_imputed`.
- AMC AUM and SIP: supplied observations through December 2025.
- Category inflows: April 2024 through March 2025.
- Transactions: 32,778 demonstration rows across 5,000 investors in 12 states, January 2024 through May 2025.
- Holdings and benchmark observations use the coverage and labels in their respective source files.

The project brief's industry AUM anchor (₹81 lakh crore) and scheme count (1,908) refer to a broader universe than the ten AMC observations and 40 schemes in the supplied files. The ten-AMC latest AUM subtotal is ₹62.74 lakh crore. The dashboard labels these scopes separately.

## Analytics and final files

- `notebooks/EDA_Analysis.ipynb` contains 25 EDA charts and ten written findings.
- `notebooks/Performance_Analytics.ipynb` computes daily returns, available CAGR windows, Sharpe/Sortino, alpha/beta, drawdown, tracking error and the composite scorecard.
- `notebooks/Advanced_Analytics.ipynb` covers historical VaR/CVaR, rolling Sharpe, investor cohorts, SIP continuity, risk-based recommendations and sector HHI.
- `reports/Final_Report.pdf` summarizes data sources, ETL, findings, methods, dashboard views, limitations and recommendations.
- `reports/presentation_output/Bluestock_MF_Presentation.pptx` is the 12-slide presentation.
- `reports/fund_scorecard.csv`, `reports/alpha_beta.csv`, `reports/var_cvar_report.csv` and the other report CSVs hold the detailed result tables.

## Interpretation notes

Investor attributes and transaction behavior describe a synthetic/demo dataset and are not representative customer insights. The supplied NIFTY 50 series moves opposite to the supplied NIFTY 100 over the trailing three-year comparison; benchmark comparisons should be source-checked before use. The NAV history is shorter than five years, so five-year NAV-based CAGR is unavailable. Risk and scorecard outputs are historical demonstrations, not personalized investment advice.
