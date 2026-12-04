"""Inspect the supplied mutual-fund CSVs and write a data quality summary."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "reports" / "data_quality_summary.md"

FILES = [
    "01_fund_master.csv",
    "02_nav_history.csv",
    "03_aum_by_fund_house.csv",
    "04_monthly_sip_inflows.csv",
    "05_category_inflows.csv",
    "06_industry_folio_count.csv",
    "07_scheme_performance.csv",
    "08_investor_transactions.csv",
    "09_portfolio_holdings.csv",
    "10_benchmark_indices.csv",
]


def normalize_code(values: pd.Series) -> pd.Series:
    """Normalize numeric-looking AMFI codes without losing string codes."""
    return values.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)


def main() -> None:
    """Profile the ten supplied CSV files and write a quality summary."""
    frames: dict[str, pd.DataFrame] = {}
    report_lines = ["# Day 1 data quality summary", ""]

    for filename in FILES:
        path = RAW / filename
        frame = pd.read_csv(path)
        frames[filename] = frame
        print(f"\n## {filename}")
        print("shape:", frame.shape)
        print("dtypes:\n", frame.dtypes.to_string())
        print("head:\n", frame.head().to_string(index=False))

        null_counts = frame.isna().sum()
        null_columns = null_counts[null_counts > 0]
        duplicate_rows = int(frame.duplicated().sum())
        report_lines.append(f"## {filename}")
        report_lines.append(f"- Shape: {frame.shape[0]:,} rows × {frame.shape[1]} columns")
        report_lines.append(f"- Duplicate rows: {duplicate_rows:,}")
        report_lines.append(
            "- Nulls: "
            + (
                ", ".join(f"`{column}` {count:,}" for column, count in null_columns.items())
                if not null_columns.empty
                else "none"
            )
        )
        report_lines.append("")

    master = frames["01_fund_master.csv"]
    nav = frames["02_nav_history.csv"]
    print("\n## Fund master exploration")
    for column in ("fund_house", "category", "sub_category", "risk_category"):
        values = sorted(master[column].dropna().astype(str).unique().tolist())
        print(f"{column} ({len(values)}): {values}")

    master_codes = set(normalize_code(master["amfi_code"]).dropna())
    nav_codes = set(normalize_code(nav["amfi_code"]).dropna())
    missing_nav = sorted(master_codes - nav_codes)
    nav_only = sorted(nav_codes - master_codes)
    code_series = normalize_code(master["amfi_code"]).dropna()
    numeric_codes = code_series.str.fullmatch(r"\d+")
    code_lengths = sorted(code_series[numeric_codes].str.len().unique().tolist())

    print("\n## AMFI code validation")
    print(f"Fund master codes: {len(master_codes)}")
    print(f"Codes present in NAV history: {len(master_codes - set(missing_nav))}/{len(master_codes)}")
    print(f"Master codes missing from NAV history: {missing_nav}")
    print(f"NAV codes not in fund master: {nav_only}")
    print(f"Numeric code lengths observed in fund master: {code_lengths}")

    report_lines.extend(
        [
            "## AMFI scheme code validation",
            f"- Distinct fund master codes: {len(master_codes)}",
            f"- Present in NAV history: {len(master_codes) - len(missing_nav)} of {len(master_codes)}",
            f"- Master codes missing from NAV: {missing_nav or 'none'}",
            f"- NAV codes absent from fund master: {nav_only or 'none'}",
            f"- Numeric code lengths observed: {code_lengths}",
            "- Interpretation: `amfi_code` is used as an identifier/key in these files. The numeric code is not parsed into AMC or category fields; those attributes come from the fund master.",
            "",
            "## Anomalies and notes",
            "- `04_monthly_sip_inflows.csv` has 12 null `yoy_growth_pct` values in its first 12 months (2022); these are consistent with the absence of a prior-year comparison period.",
            "- All other provided CSV fields have no nulls, and none of the 10 provided files contains duplicate rows.",
            "- Pandas infers dtypes from the CSV values. Date-like columns are read as strings and should be parsed explicitly in downstream ETL.",
            "",
        ]
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"\nWrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
