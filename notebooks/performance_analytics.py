"""Calculations and exports for the mutual fund performance analytics notebook."""
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import linregress


FILES = {
    "funds": "01_fund_master.csv",
    "nav": "02_nav_history.csv",
    "performance": "07_scheme_performance.csv",
    "benchmarks": "10_benchmark_indices.csv",
}
TRADING_DAYS = 252
RISK_FREE_ANNUAL = 0.065


def load_data(root: Path):
    """Load sources and return metadata plus NAV/benchmark valuation series."""
    folder = Path(root) / "data" / "processed"
    d = {key: pd.read_csv(folder / name) for key, name in FILES.items()}
    for key, col in (("nav", "date"), ("benchmarks", "date")):
        d[key][col] = pd.to_datetime(d[key][col])
    for key in ("nav", "funds", "performance"):
        d[key]["amfi_code"] = d[key]["amfi_code"].astype(str)
    d["funds"]["expense_ratio_pct"] = pd.to_numeric(d["funds"]["expense_ratio_pct"], errors="coerce")
    d["nav"]["nav"] = pd.to_numeric(d["nav"]["nav"], errors="coerce")
    d["benchmarks"]["close_value"] = pd.to_numeric(d["benchmarks"]["close_value"], errors="coerce")
    # Calendar expansion in the ETL carries prices over weekends/holidays. Remove
    # those synthetic rows before calculating daily returns or annualized risk.
    observed = ~d["nav"]["is_imputed"].astype(str).str.lower().isin(["true", "1"])
    d["nav_observed"] = d["nav"].loc[observed].dropna(subset=["nav"]).copy()
    d["nav_observed"] = d["nav_observed"].query("nav > 0").sort_values(["amfi_code", "date"])
    return d


def benchmark_returns(benchmarks: pd.DataFrame) -> pd.DataFrame:
    """Return daily index returns in wide form, without filling missing dates."""
    prices = benchmarks.pivot(index="date", columns="index_name", values="close_value").sort_index()
    return prices.pct_change(fill_method=None)


def daily_returns(nav_observed: pd.DataFrame) -> pd.DataFrame:
    """Calculate per-scheme daily returns using observed NAV observations only."""
    out = nav_observed.sort_values(["amfi_code", "date"]).copy()
    out["daily_return"] = out.groupby("amfi_code", sort=False)["nav"].pct_change(fill_method=None)
    return out.dropna(subset=["daily_return"])


def return_distribution(returns: pd.DataFrame, funds: pd.DataFrame) -> pd.DataFrame:
    """Summarize observed daily return distributions by fund."""
    stats = returns.groupby("amfi_code").daily_return.agg(
        observation_count="count", mean="mean", median="median", std="std", min="min", max="max"
    )
    q = returns.groupby("amfi_code").daily_return.quantile([0.01, 0.99]).unstack()
    q.columns = ["p01", "p99"]
    stats = stats.join(q).reset_index().merge(
        funds[["amfi_code", "scheme_name", "fund_house"]], on="amfi_code", how="left"
    )
    return stats[["amfi_code", "scheme_name", "fund_house", "observation_count", "mean", "median", "std", "p01", "p99", "min", "max"]]


def cagr_comparison(nav_observed: pd.DataFrame, funds: pd.DataFrame, performance: pd.DataFrame) -> pd.DataFrame:
    """Compute trailing 1/3/5-year CAGR when the NAV window supports it."""
    rows = []
    for code, group in nav_observed.groupby("amfi_code", sort=False):
        group = group.sort_values("date")
        end_date, end_nav = group.date.iloc[-1], group.nav.iloc[-1]
        row = {"amfi_code": code, "latest_nav_date": end_date, "latest_nav": end_nav}
        for years in (1, 3, 5):
            target = end_date - pd.DateOffset(years=years)
            eligible = group[group.date <= target]
            if eligible.empty:
                row[f"cagr_{years}yr_pct"] = np.nan
                row[f"{years}yr_start_date"] = pd.NaT
                row[f"{years}yr_start_nav"] = np.nan
            else:
                start = eligible.iloc[-1]
                row[f"cagr_{years}yr_pct"] = ((end_nav / start.nav) ** (1 / years) - 1) * 100
                row[f"{years}yr_start_date"] = start.date
                row[f"{years}yr_start_nav"] = start.nav
        rows.append(row)
    cagr = pd.DataFrame(rows).merge(
        funds[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "expense_ratio_pct"]],
        on="amfi_code", how="left"
    )
    source_5yr = performance[["amfi_code", "return_5yr_pct"]].rename(columns={"return_5yr_pct": "source_reported_5yr_return_pct"})
    cagr = cagr.merge(source_5yr, on="amfi_code", how="left")
    columns = ["amfi_code", "scheme_name", "fund_house", "category", "sub_category",
               "latest_nav_date", "latest_nav", "1yr_start_date", "1yr_start_nav", "cagr_1yr_pct",
               "3yr_start_date", "3yr_start_nav", "cagr_3yr_pct", "5yr_start_date", "5yr_start_nav",
               "cagr_5yr_pct", "source_reported_5yr_return_pct", "expense_ratio_pct"]
    return cagr[columns].sort_values("cagr_3yr_pct", ascending=False)


def risk_metrics(returns: pd.DataFrame, funds: pd.DataFrame) -> pd.DataFrame:
    """Calculate annualized Sharpe and Sortino ratios from daily returns."""
    rf_daily = RISK_FREE_ANNUAL / TRADING_DAYS
    rows = []
    for code, group in returns.groupby("amfi_code", sort=False):
        r = group.daily_return.dropna()
        downside = r[r < 0]
        daily_std = r.std(ddof=1)
        downside_std = downside.std(ddof=1) if len(downside) > 1 else np.nan
        rows.append({
            "amfi_code": code,
            "daily_return_mean_pct": r.mean() * 100,
            "annualized_volatility_pct": daily_std * np.sqrt(TRADING_DAYS) * 100,
            "downside_daily_std_pct": downside_std * 100,
            "sharpe_ratio": ((r.mean() - rf_daily) / daily_std * np.sqrt(TRADING_DAYS)) if daily_std > 0 else np.nan,
            "sortino_ratio": ((r.mean() - rf_daily) / downside_std * np.sqrt(TRADING_DAYS)) if downside_std > 0 else np.nan,
            "daily_return_count": len(r),
        })
    return pd.DataFrame(rows).merge(funds[["amfi_code", "scheme_name", "fund_house"]], on="amfi_code", how="left")


def alpha_beta_and_tracking_error(returns: pd.DataFrame, benchmarks: pd.DataFrame) -> pd.DataFrame:
    """OLS alpha/beta vs Nifty 100 plus trailing three-year tracking errors."""
    bret = benchmark_returns(benchmarks)
    if "NIFTY100" not in bret:
        raise ValueError("NIFTY100 benchmark series is required")
    all_rows = []
    latest_date = returns.date.max()
    three_year_start = latest_date - pd.DateOffset(years=3)
    for code, group in returns.groupby("amfi_code", sort=False):
        fund = group.set_index("date").daily_return.rename("fund_return")
        joined = pd.concat([fund, bret["NIFTY100"].rename("nifty100_return")], axis=1).dropna()
        regression = linregress(joined.nifty100_return, joined.fund_return)
        window = group[group.date >= three_year_start].set_index("date").daily_return
        row = {
            "amfi_code": code,
            "alpha_annualized_pct": regression.intercept * TRADING_DAYS * 100,
            "beta_vs_nifty100": regression.slope,
            "r_squared": regression.rvalue ** 2,
            "regression_observations": len(joined),
            "regression_start_date": joined.index.min(),
            "regression_end_date": joined.index.max(),
        }
        for idx in ("NIFTY50", "NIFTY100"):
            active = pd.concat([window.rename("fund"), bret[idx].rename("benchmark")], axis=1).dropna()
            row[f"tracking_error_{idx.lower()}_3yr_pct"] = (
                active.fund.sub(active.benchmark).std(ddof=1) * np.sqrt(TRADING_DAYS) * 100
                if len(active) > 1 else np.nan
            )
            if idx == "NIFTY100":
                row["tracking_error_start_date"] = active.index.min() if not active.empty else pd.NaT
                row["tracking_error_end_date"] = active.index.max() if not active.empty else pd.NaT
                row["tracking_error_observations"] = len(active)
        all_rows.append(row)
    return pd.DataFrame(all_rows)


def max_drawdowns(nav_observed: pd.DataFrame, funds: pd.DataFrame) -> pd.DataFrame:
    """Return worst peak-to-trough drawdown and its peak/trough dates per scheme."""
    rows = []
    for code, group in nav_observed.groupby("amfi_code", sort=False):
        group = group.sort_values("date").reset_index(drop=True)
        running_max = group.nav.cummax()
        dd = group.nav / running_max - 1
        trough_i = int(dd.idxmin())
        peak_i = int(group.loc[:trough_i, "nav"].idxmax())
        rows.append({
            "amfi_code": code,
            "max_drawdown_pct": dd.iloc[trough_i] * 100,
            "drawdown_peak_date": group.loc[peak_i, "date"],
            "drawdown_trough_date": group.loc[trough_i, "date"],
            "drawdown_peak_nav": group.loc[peak_i, "nav"],
            "drawdown_trough_nav": group.loc[trough_i, "nav"],
        })
    return pd.DataFrame(rows).merge(funds[["amfi_code", "scheme_name", "fund_house"]], on="amfi_code", how="left")


def scorecard(cagr: pd.DataFrame, risk: pd.DataFrame, alpha_beta: pd.DataFrame, drawdowns: pd.DataFrame) -> pd.DataFrame:
    """Build the requested weighted 0–100 percentile-rank scorecard."""
    base = cagr[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "cagr_3yr_pct", "expense_ratio_pct"]]
    out = base.merge(risk[["amfi_code", "sharpe_ratio", "sortino_ratio", "annualized_volatility_pct"]], on="amfi_code")
    out = out.merge(alpha_beta[["amfi_code", "alpha_annualized_pct", "beta_vs_nifty100"]], on="amfi_code")
    out = out.merge(drawdowns[["amfi_code", "max_drawdown_pct", "drawdown_peak_date", "drawdown_trough_date"]], on="amfi_code")
    # Higher percentile = better. For cost, a smaller expense ratio earns a higher score;
    # for max drawdown, values closer to zero rank above more severe negative values.
    out["score_3yr_return"] = out.cagr_3yr_pct.rank(pct=True, ascending=True) * 100
    out["score_sharpe"] = out.sharpe_ratio.rank(pct=True, ascending=True) * 100
    out["score_alpha"] = out.alpha_annualized_pct.rank(pct=True, ascending=True) * 100
    out["score_expense_ratio"] = out.expense_ratio_pct.rank(pct=True, ascending=False) * 100
    out["score_max_drawdown"] = out.max_drawdown_pct.rank(pct=True, ascending=True) * 100
    out["fund_score_0_100"] = (
        0.30 * out.score_3yr_return + 0.25 * out.score_sharpe + 0.20 * out.score_alpha
        + 0.15 * out.score_expense_ratio + 0.10 * out.score_max_drawdown
    )
    return out.sort_values("fund_score_0_100", ascending=False).reset_index(drop=True)


def create_benchmark_chart(nav_observed: pd.DataFrame, benchmarks: pd.DataFrame, funds: pd.DataFrame, top5_codes, out_path: Path):
    """Plot top-five scorecard funds against Nifty 50/100, rebased to 100."""
    end = nav_observed.date.max()
    start = end - pd.DateOffset(years=3)
    fig, ax = plt.subplots(figsize=(15, 8))
    names = funds.set_index("amfi_code").scheme_name.to_dict()
    palette = sns.color_palette("viridis", len(top5_codes))
    for code, color in zip(top5_codes, palette):
        g = nav_observed[(nav_observed.amfi_code == code) & (nav_observed.date >= start)].sort_values("date")
        if g.empty:
            continue
        name = names.get(code, str(code))
        ax.plot(g.date, g.nav / g.nav.iloc[0] * 100, label=name, color=color, lw=1.55)
    for index_name, color, style in (("NIFTY50", "#d62728", "--"), ("NIFTY100", "#111111", ":")):
        g = benchmarks[(benchmarks.index_name == index_name) & (benchmarks.date >= start)].sort_values("date")
        if not g.empty:
            ax.plot(g.date, g.close_value / g.close_value.iloc[0] * 100, label=index_name, color=color, ls=style, lw=2.2)
    ax.axhline(100, color="gray", lw=.8, alpha=.6)
    ax.set(title=f"Top 5 funds vs supplied Nifty 50 / Nifty 100 series — trailing 3 years\n{start:%d %b %Y} to {end:%d %b %Y}",
           xlabel="Date", ylabel="Growth of ₹100 (index = 100 at first observation)")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(alpha=.22)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=True, fontsize=8)
    fig.tight_layout()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180, bbox_inches="tight", facecolor="white")
    return fig


def export_artifacts(root: Path, returns: pd.DataFrame, distribution: pd.DataFrame, cagr: pd.DataFrame,
                     risk: pd.DataFrame, alpha_beta: pd.DataFrame, drawdowns: pd.DataFrame, score: pd.DataFrame):
    """Write performance tables and chart assets into reports/."""
    reports = Path(root) / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    returns[["date", "amfi_code", "nav", "daily_return"]].to_csv(reports / "fund_daily_returns.csv", index=False)
    distribution.to_csv(reports / "daily_return_distribution.csv", index=False)
    cagr.to_csv(reports / "fund_cagr_comparison.csv", index=False)
    risk.to_csv(reports / "fund_risk_metrics.csv", index=False)
    alpha_beta.to_csv(reports / "alpha_beta.csv", index=False)
    drawdowns.to_csv(reports / "fund_max_drawdowns.csv", index=False)
    score.to_csv(reports / "fund_scorecard.csv", index=False)

