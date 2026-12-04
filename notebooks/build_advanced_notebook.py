"""Calculate advanced analytics outputs and construct the notebook."""
from pathlib import Path
import base64
import sys

import nbformat
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))
sys.path.insert(0, str(ROOT))
from advanced_analytics import (  # noqa: E402
    KEY_FUNDS,
    calculate_var_cvar,
    export_advanced,
    investor_cohorts,
    load_sources,
    make_rolling_sharpe_chart,
    rolling_sharpe_series,
    sector_hhi,
    sip_continuity,
)
from recommender import recommend_funds  # noqa: E402

data = load_sources(ROOT)
funds, nav, returns = data["funds"], data["nav_observed"], data["daily_returns"]
transactions, holdings = data["transactions"], data["holdings"]
var_cvar = calculate_var_cvar(returns, funds)
rolling = rolling_sharpe_series(returns)
cohorts, tx_with_cohort = investor_cohorts(transactions, funds)
continuity = sip_continuity(transactions)
hhi = sector_hhi(funds, holdings)
export_advanced(ROOT, var_cvar, cohorts, continuity, hhi)

reports = ROOT / "reports"
key_codes = list(KEY_FUNDS.values())
missing_key_funds = sorted(set(key_codes) - set(funds.amfi_code))
if missing_key_funds:
    raise ValueError(f"Key fund AMFI codes missing from the fund master: {missing_key_funds}")
rolling_path = reports / "rolling_sharpe_chart.png"
rolling_fig = make_rolling_sharpe_chart(rolling, funds, key_codes, rolling_path)
import matplotlib.pyplot as plt
plt.close(rolling_fig)

worst_var = var_cvar.sort_values("var_95_return_pct").iloc[0]
largest_cohort_invested = cohorts.sort_values("total_invested_inr").iloc[-1]
largest_cohort_sip = cohorts.sort_values("avg_sip_amount_inr").iloc[-1]
eligible_count = len(continuity)
assessed_count = int(continuity.at_risk.notna().sum())
at_risk_count = int(continuity.at_risk.eq(True).sum()) if eligible_count else 0
continuity_rate = 1 - at_risk_count / assessed_count if assessed_count else float("nan")
most_concentrated = hhi.dropna(subset=["sector_hhi_0_1"]).iloc[0]

nb = nbformat.v4.new_notebook()
nb.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}
nb.cells = [
    nbformat.v4.new_markdown_cell("""# Mutual Fund Analytics — Advanced Analytics & Risk Metrics

This notebook computes 95% historical VaR/CVaR from observed NAV returns, 90-observation rolling Sharpe-style ratios, investor cohorts, SIP continuity, a Sharpe-based risk-appetite recommender, and sector concentration HHI.

## Method and data notes

- Calendar-filled NAV rows marked `is_imputed=True` are excluded from all daily-return calculations. VaR is the 5th percentile of each scheme's observed daily returns; CVaR is the mean of returns at or below that threshold. Return columns are signed (losses negative); separate loss columns are positive magnitudes.
- Rolling values follow the requested formula exactly: 90-observation rolling mean / sample standard deviation × √252, with no risk-free subtraction.
- Investor cohorts use the year of each investor's first recorded transaction. “Total invested” counts SIP and Lumpsum purchases and excludes Redemption rows. Fund preference is the most frequent purchase scheme in that cohort.
- The transaction file is a demonstration sample covering Jan 2024–May 2025. The 2025 first-transaction cohort is only observed through May, so its cumulative amount is based on a shorter window and is not directly comparable with a full-year cohort total.
- Continuity eligibility requires at least six SIP transaction rows. Average gaps use distinct SIP dates, and an average gap above 35 days is flagged at-risk; continuity rate is the share of eligible investors not flagged.
- Sector HHI first sums holdings into sectors, normalizes observed sector weights to 100%, and computes Σ(share²). HHI is reported on both 0–1 and 0–10,000 scales. Missing holdings remain blank for that equity fund.
- The recommender maps Low → Low; Moderate → Moderate; High → Moderately High, High, and Very High risk grades. It ranks matching funds by the project Sharpe ratio; it is a demonstration, not personal investment advice."""),
    nbformat.v4.new_markdown_cell("## 1. Load observed NAV, investor, fund, and holding datasets"),
    nbformat.v4.new_code_cell("""from pathlib import Path
import sys
import pandas as pd
from IPython.display import display
import matplotlib.pyplot as plt

ROOT = Path.cwd()
if not (ROOT / 'data' / 'processed').exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / 'notebooks'))
sys.path.insert(0, str(ROOT))
from advanced_analytics import (KEY_FUNDS, load_sources, calculate_var_cvar,
    rolling_sharpe_series, investor_cohorts, sip_continuity, sector_hhi,
    make_rolling_sharpe_chart, export_advanced)
from recommender import recommend_funds

data = load_sources(ROOT)
funds, nav_observed, daily_returns = data['funds'], data['nav_observed'], data['daily_returns']
transactions, holdings = data['transactions'], data['holdings']
print(f\"Observed NAV: {nav_observed.date.min():%Y-%m-%d} to {nav_observed.date.max():%Y-%m-%d}; {funds.amfi_code.nunique()} schemes\")
print(f\"Daily return rows: {len(daily_returns):,}; investor IDs: {transactions.investor_id.nunique():,}; equity holdings schemes: {holdings.amfi_code.nunique():,}\")"""),
    nbformat.v4.new_markdown_cell("## 2. Historical 95% VaR and CVaR"),
    nbformat.v4.new_code_cell("""var_cvar_report = calculate_var_cvar(daily_returns, funds)
display(var_cvar_report.sort_values('var_95_return_pct').reset_index(drop=True))
var_cvar_report.to_csv(ROOT / 'reports' / 'var_cvar_report.csv', index=False)"""),
    nbformat.v4.new_markdown_cell("The report contains all 40 schemes. `var_95_return_pct` is the signed fifth-percentile return (typically negative); `var_95_loss_pct` is the corresponding positive loss magnitude. CVaR is the average signed return within the empirical tail at or below VaR."),
    nbformat.v4.new_markdown_cell("## 3. Rolling 90-observation Sharpe-style ratio"),
    nbformat.v4.new_code_cell("""rolling = rolling_sharpe_series(daily_returns, window=90)
key_codes = list(KEY_FUNDS.values())
rolling_chart = make_rolling_sharpe_chart(rolling, funds, key_codes,
    ROOT / 'reports' / 'rolling_sharpe_chart.png')
display(rolling_chart)
plt.close(rolling_chart)"""),
    nbformat.v4.new_markdown_cell("## 4. Investor cohorts by first transaction year"),
    nbformat.v4.new_code_cell("""cohort_summary, transactions_with_cohort = investor_cohorts(transactions, funds)
display(cohort_summary)
cohort_summary.to_csv(ROOT / 'reports' / 'investor_cohorts.csv', index=False)"""),
    nbformat.v4.new_markdown_cell("## 5. SIP continuity and at-risk investors"),
    nbformat.v4.new_code_cell("""continuity = sip_continuity(transactions, min_transactions=6, at_risk_gap_days=35)
eligible_count = len(continuity)
assessed_count = int(continuity.at_risk.notna().sum())
at_risk_count = int(continuity.at_risk.eq(True).sum()) if eligible_count else 0
continuity_rate = 1 - at_risk_count / assessed_count if assessed_count else float('nan')
display(continuity.sort_values('average_gap_days', ascending=False))
print(f'Eligible investors: {eligible_count:,} | Assessed gaps: {assessed_count:,} | At-risk: {at_risk_count:,} | Continuity rate: {continuity_rate:.1%}')
continuity.to_csv(ROOT / 'reports' / 'sip_continuity.csv', index=False)"""),
    nbformat.v4.new_markdown_cell("## 6. Simple risk-appetite recommender"),
    nbformat.v4.new_code_cell("""recommendations = pd.concat([
    recommend_funds('Low', root=ROOT).assign(risk_appetite='Low'),
    recommend_funds('Moderate', root=ROOT).assign(risk_appetite='Moderate'),
    recommend_funds('High', root=ROOT).assign(risk_appetite='High'),
], ignore_index=True)
display(recommendations)
recommendations.to_csv(ROOT / 'reports' / 'fund_recommendations.csv', index=False)"""),
    nbformat.v4.new_markdown_cell("## 7. Equity scheme sector concentration (HHI)"),
    nbformat.v4.new_code_cell("""hhi_report = sector_hhi(funds, holdings)
display(hhi_report.sort_values('sector_hhi_0_1', ascending=False))
hhi_report.to_csv(ROOT / 'reports' / 'equity_sector_hhi.csv', index=False)"""),
    nbformat.v4.new_markdown_cell("## 8. Export all advanced analysis outputs"),
    nbformat.v4.new_code_cell("""export_advanced(ROOT, var_cvar_report, cohort_summary, continuity, hhi_report)
print('VaR/CVaR, investor cohort, SIP continuity, and sector HHI CSVs saved under reports/.')"""),
    nbformat.v4.new_markdown_cell("## Key findings"),
]
findings = [
    f"**Tail risk:** {worst_var.scheme_name} has the most negative historical 95% VaR at {worst_var.var_95_return_pct:.2f}% per observed day (CVaR {worst_var.cvar_95_return_pct:.2f}%); see `var_cvar_report.csv`.",
    f"**Cohort investment:** investors first observed in {int(largest_cohort_invested.cohort_year)} account for the largest total SIP-plus-lumpsum amount at ₹{largest_cohort_invested.total_invested_crore:,.2f} crore.",
    f"**Average SIP ticket:** the {int(largest_cohort_sip.cohort_year)} first-transaction cohort has the highest average SIP transaction of ₹{largest_cohort_sip.avg_sip_amount_inr:,.0f}.",
    f"**SIP continuity:** {at_risk_count:,} of {eligible_count:,} investors with at least six SIP transactions have average gaps above 35 days; the eligible-investor continuity rate is {continuity_rate:.1%}.",
    f"**Sector concentration:** {most_concentrated.scheme_name} has the highest observed sector HHI ({most_concentrated.sector_hhi_0_10000:.0f} on the 0–10,000 scale), led by {most_concentrated.largest_sector} at {most_concentrated.largest_sector_share_pct:.1f}% of its observed sector weights.",
]
for i, finding in enumerate(findings, 1):
    nb.cells.append(nbformat.v4.new_markdown_cell(f"### Finding {i}\n\n{finding}"))

recommendations = pd.concat([
    recommend_funds("Low", root=ROOT).assign(risk_appetite="Low"),
    recommend_funds("Moderate", root=ROOT).assign(risk_appetite="Moderate"),
    recommend_funds("High", root=ROOT).assign(risk_appetite="High"),
], ignore_index=True)
recommendations.to_csv(reports / "fund_recommendations.csv", index=False)

chart_index = next(i for i, cell in enumerate(nb.cells) if cell.cell_type == "code" and "rolling_chart =" in cell.source)
encoded = base64.b64encode(rolling_path.read_bytes()).decode("ascii")
nb.cells[chart_index].outputs = [nbformat.v4.new_output(
    "display_data", data={"image/png": encoded}, metadata={"image/png": {"width": 1000}}
)]

out = ROOT / "notebooks" / "Advanced_Analytics.ipynb"
nbformat.write(nb, out)
print(f"Wrote {out}")
print(f"VaR rows: {len(var_cvar)}; eligible SIP investors: {eligible_count}; equity HHI coverage: {hhi.sector_hhi_0_1.notna().sum()}/{len(hhi)}")
