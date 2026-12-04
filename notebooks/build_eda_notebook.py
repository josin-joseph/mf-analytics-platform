"""Build the rendered EDA notebook with data-backed finding cells."""
from pathlib import Path

import nbformat
import pandas as pd
import base64

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"


def load(name):
    """Load one processed CSV from the project data directory."""
    return pd.read_csv(DATA / name)


tx = load("08_investor_transactions.csv")
sip_tx = tx[tx.transaction_type.eq("SIP")]
investors = tx.drop_duplicates("investor_id")
aum = load("03_aum_by_fund_house.csv")
aum["date"] = pd.to_datetime(aum.date)
aum["year"] = aum.date.dt.year
aum_annual = aum.sort_values("date").groupby(["year", "fund_house"], as_index=False).tail(1)
leader = aum_annual[aum_annual.year.eq(2025)].sort_values("aum_lakh_crore").iloc[-1]
sip = load("04_monthly_sip_inflows.csv")
sip["month"] = pd.to_datetime(sip.month)
sip = sip.sort_values("month")
first_sip, last_sip = sip.iloc[0], sip.iloc[-1]
max_sip = sip.loc[sip.sip_inflow_crore.idxmax()]
category = load("05_category_inflows.csv")
cat_totals = category.groupby("category").net_inflow_crore.sum()
top_category = cat_totals.idxmax()
age_counts = investors.age_group.value_counts()
top_age = age_counts.idxmax()
gender_counts = investors.gender.value_counts(normalize=True)
female_share = gender_counts.get("Female", 0)
age_sip_medians = sip_tx.groupby("age_group").amount_inr.median()
median_age = age_sip_medians.idxmax()
state_totals = sip_tx.groupby("state").amount_inr.sum()
top_state = state_totals.idxmax()
tier_totals = sip_tx.groupby("city_tier").amount_inr.sum()
b30_share = tier_totals.get("B30", 0) / tier_totals.sum()
folios = load("06_industry_folio_count.csv").sort_values("month")
folio_start, folio_end = folios.iloc[0], folios.iloc[-1]
folio_growth = (folio_end.total_folios_crore / folio_start.total_folios_crore - 1) * 100
nav = load("02_nav_history.csv")
nav_start, nav_end = pd.to_datetime(nav.date).min(), pd.to_datetime(nav.date).max()

findings = [
    f"The supplied NAV panel covers {nav.amfi_code.nunique()} schemes from {nav_start:%d %b %Y} through {nav_end:%d %b %Y}; see Chart 1.",
    f"{leader.fund_house} leads the latest 2025 AUM snapshot at ₹{leader.aum_lakh_crore:.2f} lakh crore; see Chart 4.",
    f"Monthly SIP inflow rose from ₹{first_sip.sip_inflow_crore:,.0f} crore in {first_sip.month:%b %Y} to ₹{last_sip.sip_inflow_crore:,.0f} crore in {last_sip.month:%b %Y}, with an observed high of ₹{max_sip.sip_inflow_crore:,.0f} crore in {pd.to_datetime(max_sip.month):%b %Y}; see Chart 5.",
    f"{top_category} has the largest cumulative net inflow across the supplied category window; see Chart 8.",
    f"The largest distinct-investor age band in the transaction sample is {top_age} ({age_counts[top_age]:,} investor IDs); see Chart 9.",
    f"Female investors represent {female_share:.1%} of distinct investor IDs in this sample; see Chart 11.",
    f"The highest median SIP ticket amount belongs to age group {median_age} (₹{age_sip_medians[median_age]:,.0f}); see Chart 10.",
    f"{top_state} contributes the highest summed SIP transaction value in the supplied transaction sample; see Chart 13.",
    f"B30 cities account for {b30_share:.1%} of SIP transaction value in the supplied sample; see Chart 14.",
    f"Industry folios increased from {folio_start.total_folios_crore:.2f} crore in {folio_start.month} to {folio_end.total_folios_crore:.2f} crore in {folio_end.month} ({folio_growth:.1f}%); see Chart 15.",
]

nb = nbformat.v4.new_notebook()
nb.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}
nb.cells = [
    nbformat.v4.new_markdown_cell("""# Mutual Fund Analytics — Exploratory Data Analysis

This notebook explores all ten cleaned datasets in `data/processed/`. It creates 25 charts, including interactive Plotly views for scheme NAV and monthly SIP inflows, and exports report-ready PNGs to `reports/eda_charts/`.

## Coverage and interpretation

The source files have different observation windows: NAV and benchmarks extend from 2022 into 2026; AUM snapshots cover 2022–2025; SIP totals cover Jan 2022–Dec 2025; category inflows cover Apr 2024–Mar 2025; and the transaction file is a synthetic investor demonstration sample covering Jan 2024–May 2025. Demographic and state findings describe that sample only. Calendar-filled NAV rows are excluded from daily-return correlation to avoid treating imputed non-trading days as observed returns. AUM by year uses each fund house's latest supplied observation in that year."""),
    nbformat.v4.new_code_cell("""from pathlib import Path
import sys
from IPython.display import display
import matplotlib.pyplot as plt

ROOT = Path.cwd()
if not (ROOT / 'data' / 'processed').exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / 'notebooks'))
from eda_charts import create_figures

CHART_DIR = ROOT / 'reports' / 'eda_charts'
figures = create_figures(ROOT, CHART_DIR)
print(f'{len(figures)} charts created; PNG files saved to {CHART_DIR}')"""),
    nbformat.v4.new_markdown_cell("## Charts"),
]
# Render charts in individual cells so every visualization is a visible notebook output.
for i in range(25):
    nb.cells.append(nbformat.v4.new_code_cell(
        f"display(figures[{i}][1])\nif hasattr(figures[{i}][1], 'savefig'):\n    plt.close(figures[{i}][1])",
        metadata={"tags": ["eda-chart"]},
    ))
nb.cells.append(nbformat.v4.new_markdown_cell("## Key findings"))
for i, finding in enumerate(findings, 1):
    nb.cells.append(nbformat.v4.new_markdown_cell(f"### Finding {i}\n\n{finding}"))
nb.cells.append(nbformat.v4.new_markdown_cell("""## Data limitations

- The 2024 correction highlight is the largest drawdown computed from the supplied NIFTY50 series; it is not an independently verified market event annotation.
- Category inflows span only the months provided (Apr 2024–Mar 2025), so cumulative category rankings apply to that window.
- Transaction records represent a demonstration dataset. They should not be presented as actual customer-level Bluestock data.
- NAV, AUM, holdings, and SIP series have different source cadences and endpoints; comparisons should respect each chart's stated date window.
- Sector allocation gives each included equity scheme equal weight after normalizing its holdings weights. It is not portfolio AUM-weighted."""))

out = ROOT / "notebooks" / "EDA_Analysis.ipynb"
chart_dir = ROOT / "reports" / "eda_charts"
for i, cell in enumerate(nb.cells[3:28], start=1):
    image_path = chart_dir / f"{i:02d}_*.png"
    matches = list(chart_dir.glob(image_path.name))
    if matches:
        encoded = base64.b64encode(matches[0].read_bytes()).decode("ascii")
        cell.execution_count = None
        cell.outputs = [nbformat.v4.new_output(
            "display_data", data={"image/png": encoded}, metadata={"image/png": {"width": 900}}
        )]
nbformat.write(nb, out)
print(f"Wrote {out}")
