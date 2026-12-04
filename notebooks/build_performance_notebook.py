"""Calculate artifacts and build the Fund Performance Analytics notebook."""
from pathlib import Path
import base64
import sys

import matplotlib.pyplot as plt
import nbformat
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))
from performance_analytics import (  # noqa: E402
    alpha_beta_and_tracking_error,
    cagr_comparison,
    create_benchmark_chart,
    daily_returns,
    export_artifacts,
    load_data,
    max_drawdowns,
    return_distribution,
    risk_metrics,
    scorecard,
)

d = load_data(ROOT)
funds, nav, benchmarks, performance = d["funds"], d["nav_observed"], d["benchmarks"], d["performance"]
returns = daily_returns(nav)
distribution = return_distribution(returns, funds)
cagr = cagr_comparison(nav, funds, performance)
risk = risk_metrics(returns, funds)
alpha_beta = alpha_beta_and_tracking_error(returns, benchmarks)
drawdowns = max_drawdowns(nav, funds)
score = scorecard(cagr, risk, alpha_beta, drawdowns)
export_artifacts(ROOT, returns, distribution, cagr, risk, alpha_beta, drawdowns, score)

reports = ROOT / "reports"
fig, ax = plt.subplots(figsize=(12, 6))
sns.histplot(returns.daily_return * 100, bins=100, stat="density", kde=True, color="#176b87", ax=ax)
ax.axvline(0, color="black", lw=.9)
ax.set(title="Distribution of observed daily NAV returns across 40 schemes", xlabel="Daily return (%)", ylabel="Density")
ax.set_xlim(returns.daily_return.quantile(.002) * 100, returns.daily_return.quantile(.998) * 100)
fig.tight_layout()
fig.savefig(reports / "daily_return_distribution.png", dpi=180, bbox_inches="tight", facecolor="white")
plt.close(fig)
benchmark_fig = create_benchmark_chart(nav, benchmarks, funds, score.head(5).amfi_code.tolist(), reports / "benchmark_comparison_top5.png")
plt.close(benchmark_fig)

start, end = nav.date.min(), nav.date.max()
coverage_years = (end - start).days / 365.25
five_year_unavailable = int(cagr.cagr_5yr_pct.isna().sum())
comparison_start = end - pd.DateOffset(years=3)
benchmark_window = benchmarks[benchmarks.date.between(comparison_start, end)].sort_values("date")
benchmark_start_end = benchmark_window.groupby("index_name").close_value.agg(["first", "last"])
benchmark_returns_3yr = (benchmark_start_end["last"] / benchmark_start_end["first"] - 1) * 100
nifty50_three_year = benchmark_returns_3yr.get("NIFTY50", float("nan"))
nifty100_three_year = benchmark_returns_3yr.get("NIFTY100", float("nan"))
top_fund = score.iloc[0]
worst_dd = drawdowns.sort_values("max_drawdown_pct").iloc[0]
nav_anomaly = distribution[(distribution["min"] < -.35) | (distribution["max"] > .35)]

nb = nbformat.v4.new_notebook()
nb.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}
nb.cells = [
    nbformat.v4.new_markdown_cell("""# Mutual Fund Analytics — Fund Performance

This notebook calculates observed daily returns, trailing NAV CAGRs, annualized Sharpe and Sortino ratios, OLS alpha/beta versus Nifty 100, peak-to-trough maximum drawdowns, a weighted 0–100 fund scorecard, and three-year tracking error versus Nifty 50 and Nifty 100.

## Method and coverage notes

- NAV data in this workspace spans **2022-01-03 through 2026-05-29**. The five-year NAV history is unavailable for all schemes, so `cagr_5yr_pct` is blank rather than extrapolated; the table separately carries the source-provided five-year return for reference.
- The ETL calendar-expanded NAV rows marked `is_imputed=True` are excluded. Daily observations represent available NAV valuation dates; missing holidays are not filled for return or regression calculations.
- Sharpe uses a 6.5% annual risk-free proxy converted to a daily rate and 252-day annualization. Sortino uses the sample standard deviation of negative daily returns, also annualized by √252.
- Alpha is the OLS daily intercept × 252, in percent per year; beta is the OLS slope against the supplied Nifty 100 daily returns. Tracking error uses the standard deviation of daily active returns × √252 over the trailing three-year window.
- Score components are percentile ranks from 0 to 100, with higher values indicating better relative performance. Expense ratio is ranked inversely; max drawdown ranks values nearer zero higher. The requested weights are applied to those component scores.
- These are historical measures from the supplied dataset and do not predict future returns."""),
    nbformat.v4.new_markdown_cell("## 1. Load sources and prepare observed valuation dates"),
    nbformat.v4.new_code_cell("""from pathlib import Path
import sys
import numpy as np
import pandas as pd
from IPython.display import display
import matplotlib.pyplot as plt

ROOT = Path.cwd()
if not (ROOT / 'data' / 'processed').exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / 'notebooks'))
from performance_analytics import (load_data, daily_returns, return_distribution,
    cagr_comparison, risk_metrics, alpha_beta_and_tracking_error,
    max_drawdowns, scorecard, export_artifacts, create_benchmark_chart)

data = load_data(ROOT)
funds = data['funds']
nav_observed = data['nav_observed']
benchmarks = data['benchmarks']
performance = data['performance']
print(f\"Schemes: {nav_observed.amfi_code.nunique()} | NAV dates: {nav_observed.date.min():%Y-%m-%d} to {nav_observed.date.max():%Y-%m-%d}\")
print(f\"Rows excluded as calendar-imputed: {int(data['nav'].is_imputed.astype(str).str.lower().isin(['true','1']).sum()):,}\")"""),
    nbformat.v4.new_markdown_cell("## 2. Daily returns and distribution check"),
    nbformat.v4.new_code_cell("""returns = daily_returns(nav_observed)
return_distribution_table = return_distribution(returns, funds)
display(return_distribution_table.describe(include='all').T)
print('Schemes with observed daily returns outside ±35%:', int(((return_distribution_table['min'] < -.35) | (return_distribution_table['max'] > .35)).sum()))
returns.head()"""),
    nbformat.v4.new_markdown_cell("Daily return is calculated as NAVₜ / NAVₜ₋₁ − 1 within each AMFI code after sorting the observed valuation dates. The chart trims its displayed x-axis to the 0.2th–99.8th percentiles so the central distribution remains readable; the CSV retains every return."""),
    nbformat.v4.new_code_cell("""from IPython.display import Image, display
display(Image(filename=str(ROOT / 'reports' / 'daily_return_distribution.png')))"""),
    nbformat.v4.new_markdown_cell("## 3. Trailing CAGR comparison"),
    nbformat.v4.new_code_cell("""cagr_table = cagr_comparison(nav_observed, funds, performance)
display(cagr_table.sort_values('cagr_3yr_pct', ascending=False).reset_index(drop=True))"""),
    nbformat.v4.new_markdown_cell("The five-year NAV CAGR is unavailable because the supplied NAV observations do not reach back five years from the latest date. `source_reported_5yr_return_pct` is kept in its own column and is not mixed into the NAV-derived CAGR."),
    nbformat.v4.new_markdown_cell("## 4. Annualized Sharpe and Sortino ratios"),
    nbformat.v4.new_code_cell("""risk_table = risk_metrics(returns, funds)
display(risk_table.sort_values('sharpe_ratio', ascending=False).reset_index(drop=True))"""),
    nbformat.v4.new_markdown_cell("## 5. OLS alpha, beta, and tracking error"),
    nbformat.v4.new_code_cell("""alpha_beta_table = alpha_beta_and_tracking_error(returns, benchmarks)
display(alpha_beta_table.sort_values('alpha_annualized_pct', ascending=False).reset_index(drop=True))"""),
    nbformat.v4.new_markdown_cell("## 6. Maximum drawdown and date range"),
    nbformat.v4.new_code_cell("""drawdown_table = max_drawdowns(nav_observed, funds)
display(drawdown_table.sort_values('max_drawdown_pct').reset_index(drop=True))"""),
    nbformat.v4.new_markdown_cell("## 7. Weighted fund scorecard"),
    nbformat.v4.new_code_cell("""scorecard_table = scorecard(cagr_table, risk_table, alpha_beta_table, drawdown_table)
display(scorecard_table)"""),
    nbformat.v4.new_markdown_cell("## 8. Top five vs Nifty 50 and Nifty 100"),
    nbformat.v4.new_code_cell("""chart = create_benchmark_chart(nav_observed, benchmarks, funds,
    scorecard_table.head(5).amfi_code.tolist(), ROOT / 'reports' / 'benchmark_comparison_top5.png')
display(chart)
plt.close(chart)"""),
    nbformat.v4.new_markdown_cell("## 9. Export files"),
    nbformat.v4.new_code_cell("""export_artifacts(ROOT, returns, return_distribution_table, cagr_table,
    risk_table, alpha_beta_table, drawdown_table, scorecard_table)
print('CSV outputs written to reports/')
print('Benchmark chart: reports/benchmark_comparison_top5.png')"""),
    nbformat.v4.new_markdown_cell(f"""## Summary observations

- The highest composite score is **{top_fund.scheme_name}** at **{top_fund.fund_score_0_100:.1f}/100** using the requested weighting scheme.
- The most severe observed peak-to-trough drawdown is **{worst_dd.max_drawdown_pct:.1f}%** for **{worst_dd.scheme_name}**, from {pd.to_datetime(worst_dd.drawdown_peak_date):%d %b %Y} to {pd.to_datetime(worst_dd.drawdown_trough_date):%d %b %Y}.
- Computed NAV history spans about **{coverage_years:.2f} years**, so five-year NAV CAGRs are unavailable for {five_year_unavailable} schemes.
- {len(nav_anomaly)} schemes have at least one observed daily return beyond ±35%; inspect those rows in `daily_return_distribution.csv` before treating them as ordinary market moves."""),
]
nb.cells.insert(20, nbformat.v4.new_markdown_cell(
    f"**Benchmark input quality note:** in the supplied file, NIFTY50 changes {nifty50_three_year:.1f}% over the trailing three-year window while NIFTY100 changes {nifty100_three_year:.1f}%. The NIFTY50 series moves in the opposite direction to the other supplied equity indices, so this comparison describes the provided close values and should be source-checked before making market-performance claims."
))

# Store chart previews in the notebook so charts remain visible when opened before execution.
for cell_index, file_name in ((6, "daily_return_distribution.png"), (19, "benchmark_comparison_top5.png")):
    png = reports / file_name
    encoded = base64.b64encode(png.read_bytes()).decode("ascii")
    nb.cells[cell_index].outputs = [nbformat.v4.new_output(
        "display_data", data={"image/png": encoded}, metadata={"image/png": {"width": 1000}}
    )]

out_path = ROOT / "notebooks" / "Performance_Analytics.ipynb"
nbformat.write(nb, out_path)
print(f"Wrote {out_path}")
print(f"Daily return distribution min/max: {returns.daily_return.min():.3%} / {returns.daily_return.max():.3%}")
print(f"Five-year NAV CAGR available: {int(cagr.cagr_5yr_pct.notna().sum())}/{len(cagr)}")
