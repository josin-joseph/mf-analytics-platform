"""Advanced risk, investor cohort, SIP continuity, and sector concentration analysis."""
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

TRADING_DAYS = 252
ROLLING_WINDOW = 90
KEY_FUNDS = {
    "SBI Bluechip (119551)": "119551",
    "ICICI Bluechip (120503)": "120503",
    "Nippon Large Cap (118632)": "118632",
    "Axis Bluechip (119092)": "119092",
    "Kotak Bluechip (120841)": "120841",
}


def load_sources(root: Path):
    """Load cleaned transactions, returns, fund metadata and holdings."""
    root = Path(root)
    data = {
        "funds": pd.read_csv(root / "data/processed/01_fund_master.csv"),
        "nav": pd.read_csv(root / "data/processed/02_nav_history.csv"),
        "transactions": pd.read_csv(root / "data/processed/08_investor_transactions.csv"),
        "holdings": pd.read_csv(root / "data/processed/09_portfolio_holdings.csv"),
    }
    data["funds"]["amfi_code"] = data["funds"].amfi_code.astype(str)
    for key in ("nav", "transactions", "holdings"):
        data[key]["amfi_code"] = data[key].amfi_code.astype(str)
    data["nav"]["date"] = pd.to_datetime(data["nav"].date)
    data["transactions"]["transaction_date"] = pd.to_datetime(data["transactions"].transaction_date)
    if "portfolio_date" in data["holdings"]:
        data["holdings"]["portfolio_date"] = pd.to_datetime(data["holdings"].portfolio_date)
    data["nav"]["nav"] = pd.to_numeric(data["nav"].nav, errors="coerce")
    data["transactions"]["amount_inr"] = pd.to_numeric(data["transactions"].amount_inr, errors="coerce")
    data["holdings"]["weight_pct"] = pd.to_numeric(data["holdings"].weight_pct, errors="coerce")
    observed = ~data["nav"].is_imputed.astype(str).str.lower().isin(["true", "1"])
    data["nav_observed"] = data["nav"].loc[observed].dropna(subset=["nav"]).query("nav > 0").copy()
    data["nav_observed"] = data["nav_observed"].sort_values(["amfi_code", "date"])
    data["nav_observed"]["daily_return"] = data["nav_observed"].groupby("amfi_code").nav.pct_change(fill_method=None)
    data["daily_returns"] = data["nav_observed"].dropna(subset=["daily_return"]).copy()
    return data


def calculate_var_cvar(daily_returns: pd.DataFrame, funds: pd.DataFrame, confidence: float = 0.95):
    """Historical lower-tail quantile and conditional mean for each fund."""
    tail_q = 1 - confidence
    rows = []
    for code, group in daily_returns.groupby("amfi_code", sort=False):
        r = group.daily_return.dropna()
        var_return = r.quantile(tail_q)
        tail = r[r <= var_return]
        rows.append({
            "amfi_code": code,
            "daily_observations": len(r),
            "window_start": group.date.min(),
            "window_end": group.date.max(),
            "var_95_return_pct": var_return * 100,
            "var_95_loss_pct": -var_return * 100,
            "cvar_95_return_pct": tail.mean() * 100,
            "cvar_95_loss_pct": -tail.mean() * 100,
            "tail_observations": len(tail),
            "daily_mean_pct": r.mean() * 100,
            "daily_std_pct": r.std() * 100,
            "daily_min_pct": r.min() * 100,
            "daily_max_pct": r.max() * 100,
        })
    return pd.DataFrame(rows).merge(
        funds[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "risk_category"]],
        on="amfi_code", how="right",
    ).sort_values("var_95_return_pct").reset_index(drop=True)


def rolling_sharpe_series(daily_returns: pd.DataFrame, window: int = ROLLING_WINDOW):
    """Compute the requested rolling mean/std × √252 ratio (zero daily hurdle)."""
    pieces = []
    for code, group in daily_returns.groupby("amfi_code", sort=False):
        g = group.sort_values("date")[["date", "daily_return"]].copy()
        rolling_mean = g.daily_return.rolling(window, min_periods=window).mean()
        rolling_std = g.daily_return.rolling(window, min_periods=window).std(ddof=1)
        g["rolling_sharpe_90d"] = rolling_mean.div(rolling_std).mul(np.sqrt(TRADING_DAYS))
        g["amfi_code"] = code
        pieces.append(g)
    if not pieces:
        return pd.DataFrame(columns=["date", "daily_return", "rolling_sharpe_90d", "amfi_code"])
    return pd.concat(pieces, ignore_index=True)


def investor_cohorts(transactions: pd.DataFrame, funds: pd.DataFrame):
    """Summarize cohorts by year of first recorded transaction."""
    tx = transactions.copy()
    first = tx.groupby("investor_id").transaction_date.min().rename("first_transaction_date")
    tx = tx.join(first, on="investor_id")
    tx["cohort_year"] = tx.first_transaction_date.dt.year
    buy_types = {"SIP", "Lumpsum"}
    buys = tx[tx.transaction_type.isin(buy_types)].copy()
    cohort = tx.groupby("cohort_year").agg(
        investor_count=("investor_id", "nunique"),
        first_cohort_transaction=("first_transaction_date", "min"),
    )
    invested = buys.groupby("cohort_year").agg(
        total_invested_inr=("amount_inr", "sum"),
        investment_transactions=("transaction_id", "count"),
    )
    sip_average = tx[tx.transaction_type.eq("SIP")].groupby("cohort_year").amount_inr.mean().rename("avg_sip_amount_inr")
    cohort = cohort.join(invested).join(sip_average)

    preference = (buys.groupby(["cohort_year", "amfi_code"]).size().rename("buy_transaction_count").reset_index())
    preference = preference.sort_values(["cohort_year", "buy_transaction_count", "amfi_code"], ascending=[True, False, True])
    preference = preference.drop_duplicates("cohort_year").merge(
        funds[["amfi_code", "scheme_name"]], on="amfi_code", how="left"
    ).set_index("cohort_year")[["scheme_name", "buy_transaction_count"]].rename(
        columns={"scheme_name": "top_fund_preference", "buy_transaction_count": "top_fund_buy_transactions"}
    )
    cohort = cohort.join(preference).reset_index()
    cohort["total_invested_crore"] = cohort.total_invested_inr / 1e7
    return cohort.sort_values("cohort_year"), tx


def sip_continuity(transactions: pd.DataFrame, min_transactions: int = 6, at_risk_gap_days: int = 35):
    """Assess average gaps between distinct SIP dates for eligible investors."""
    sip = transactions[transactions.transaction_type.eq("SIP")].copy()
    sip = sip.dropna(subset=["investor_id", "transaction_date"])
    rows = []
    for investor, group in sip.groupby("investor_id", sort=False):
        txn_count = len(group)
        if txn_count < min_transactions:
            continue
        dates = pd.Series(group.transaction_date.drop_duplicates().sort_values().to_numpy())
        gaps = dates.diff().dt.days.dropna()
        avg_gap = gaps.mean() if len(gaps) else np.nan
        rows.append({
            "investor_id": investor,
            "sip_transaction_count": txn_count,
            "distinct_sip_dates": len(dates),
            "average_gap_days": avg_gap,
            "median_gap_days": gaps.median() if len(gaps) else np.nan,
            "max_gap_days": gaps.max() if len(gaps) else np.nan,
            "first_sip_date": dates.min() if len(dates) else pd.NaT,
            "last_sip_date": dates.max() if len(dates) else pd.NaT,
            "at_risk": bool(avg_gap > at_risk_gap_days) if pd.notna(avg_gap) else pd.NA,
        })
    return pd.DataFrame(rows)


def sector_hhi(funds: pd.DataFrame, holdings: pd.DataFrame):
    """Compute HHI from each equity fund's aggregated, normalized sector weights."""
    equity = funds[funds.category.astype(str).str.casefold().eq("equity")].copy()
    h = holdings.merge(equity[["amfi_code"]], on="amfi_code", how="inner").dropna(subset=["sector", "weight_pct"])
    sector_weights = h.groupby(["amfi_code", "sector"], as_index=False).weight_pct.sum()
    totals = sector_weights.groupby("amfi_code").weight_pct.sum().rename("observed_sector_weight_pct")
    sector_weights = sector_weights.join(totals, on="amfi_code")
    sector_weights["sector_share"] = sector_weights.weight_pct / sector_weights.observed_sector_weight_pct
    calc = sector_weights.groupby("amfi_code").agg(
        sector_hhi_0_1=("sector_share", lambda s: (s ** 2).sum()),
        sector_count=("sector", "nunique"),
        observed_sector_weight_pct=("observed_sector_weight_pct", "first"),
    )
    calc["sector_hhi_0_10000"] = calc.sector_hhi_0_1 * 10000
    top_sector = sector_weights.sort_values(["amfi_code", "sector_share"], ascending=[True, False]).drop_duplicates("amfi_code").set_index("amfi_code")
    calc["largest_sector"] = top_sector.sector
    calc["largest_sector_share_pct"] = top_sector.sector_share * 100
    result = equity.set_index("amfi_code").join(calc).reset_index()
    return result.sort_values("sector_hhi_0_1", ascending=False)


def make_rolling_sharpe_chart(rolling: pd.DataFrame, funds: pd.DataFrame, selected_codes, out_path: Path):
    """Plot 90-observation rolling Sharpe series for selected schemes."""
    labels = funds.set_index("amfi_code").scheme_name.to_dict()
    fig, ax = plt.subplots(figsize=(14, 7))
    colors = sns.color_palette("tab10", len(selected_codes))
    for code, color in zip(selected_codes, colors):
        g = rolling[rolling.amfi_code.eq(code)].dropna(subset=["rolling_sharpe_90d"])
        if not g.empty:
            ax.plot(g.date, g.rolling_sharpe_90d, label=labels.get(code, code), color=color, lw=1.4)
    ax.axhline(0, color="black", lw=.8)
    ax.set(title="90-observation rolling Sharpe-style ratio — five key schemes",
           xlabel="Date", ylabel="Rolling mean / standard deviation × √252")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(alpha=.22)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
    fig.tight_layout()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180, bbox_inches="tight", facecolor="white")
    return fig


def export_advanced(root: Path, var_cvar: pd.DataFrame, cohorts: pd.DataFrame,
                    continuity: pd.DataFrame, hhi: pd.DataFrame):
    """Save advanced analytics tables under the reports directory."""
    reports = Path(root) / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    var_cvar.to_csv(reports / "var_cvar_report.csv", index=False)
    cohorts.to_csv(reports / "investor_cohorts.csv", index=False)
    continuity.to_csv(reports / "sip_continuity.csv", index=False)
    hhi.to_csv(reports / "equity_sector_hhi.csv", index=False)
