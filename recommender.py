"""Risk-appetite fund recommender ranked by the project's Sharpe ratios.

Usage:
    python recommender.py --risk Moderate

Mapping: Low -> Low; Moderate -> Moderate; High -> Moderately High, High, and Very High.
The High mapping groups the two explicitly high grades and the intermediate grade.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RISK_GRADE_MAP = {
    "low": ["Low"],
    "moderate": ["Moderate"],
    "high": ["Moderately High", "High", "Very High"],
}


def _load_sharpe(root: Path) -> pd.DataFrame:
    """Use Day 4 risk metrics when present; otherwise calculate from observed NAV."""
    report = root / "reports" / "fund_risk_metrics.csv"
    if report.exists():
        risk = pd.read_csv(report, dtype={"amfi_code": str})
        return risk[["amfi_code", "sharpe_ratio"]]

    nav = pd.read_csv(root / "data" / "processed" / "02_nav_history.csv", dtype={"amfi_code": str})
    observed = ~nav.is_imputed.astype(str).str.lower().isin(["true", "1"])
    nav = nav.loc[observed].copy()
    nav["date"] = pd.to_datetime(nav.date)
    nav = nav.sort_values(["amfi_code", "date"])
    nav["daily_return"] = nav.groupby("amfi_code").nav.pct_change(fill_method=None)
    rf_daily = 0.065 / 252
    rows = []
    for code, group in nav.groupby("amfi_code"):
        returns = group.daily_return.dropna()
        std = returns.std(ddof=1)
        sharpe = ((returns.mean() - rf_daily) / std * 252**0.5) if std > 0 else float("nan")
        rows.append({"amfi_code": code, "sharpe_ratio": sharpe})
    return pd.DataFrame(rows)


def recommend_funds(risk_appetite: str, top_n: int = 3, root: Path = ROOT) -> pd.DataFrame:
    """Return the top *top_n* funds for Low, Moderate, or High risk appetite."""
    root = Path(root)
    appetite = risk_appetite.strip().casefold()
    if appetite not in RISK_GRADE_MAP:
        raise ValueError("Risk appetite must be Low, Moderate, or High.")
    funds = pd.read_csv(root / "data" / "processed" / "01_fund_master.csv", dtype={"amfi_code": str})
    risk = _load_sharpe(root)
    candidates = funds.merge(risk, on="amfi_code", how="inner")
    candidates = candidates[candidates.risk_category.isin(RISK_GRADE_MAP[appetite])]
    candidates = candidates.dropna(subset=["sharpe_ratio"]).sort_values("sharpe_ratio", ascending=False)
    if candidates.empty:
        raise ValueError(f"No funds with Sharpe scores match the {risk_appetite.title()} appetite group.")
    candidates.insert(0, "rank", range(1, len(candidates) + 1))
    result = candidates.head(top_n)[[
        "rank", "scheme_name", "fund_house", "risk_category", "category", "sub_category", "sharpe_ratio", "expense_ratio_pct"
    ]].reset_index(drop=True)
    return result


def main():
    """Print Sharpe-ranked scheme suggestions for the selected risk group."""
    parser = argparse.ArgumentParser(description="Rank mutual funds by Sharpe ratio within a risk appetite group.")
    parser.add_argument("--risk", choices=["Low", "Moderate", "High"], help="Risk appetite (prompts if omitted).")
    parser.add_argument("--top", type=int, default=3, help="Number of recommendations (default: 3).")
    args = parser.parse_args()
    appetite = args.risk or input("Risk appetite (Low / Moderate / High): ").strip()
    print(f"\nTop {args.top} funds for {appetite.title()} risk appetite")
    print(recommend_funds(appetite, top_n=args.top).to_string(index=False, formatters={"sharpe_ratio": "{:.3f}".format}))


if __name__ == "__main__":
    main()
