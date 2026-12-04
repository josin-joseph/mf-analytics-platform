"""Clean the ten Day 1 source CSVs and load them into a SQLite star schema."""

from __future__ import annotations

from pathlib import Path
import json

import pandas as pd
from sqlalchemy import create_engine, event, text


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DB_PATH = ROOT / "bluestock_mf.db"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"
REPORT_PATH = ROOT / "reports" / "day2_load_summary.md"

SOURCES = {
    "fund_master": "01_fund_master.csv",
    "nav_history": "02_nav_history.csv",
    "aum_by_fund_house": "03_aum_by_fund_house.csv",
    "monthly_sip_inflows": "04_monthly_sip_inflows.csv",
    "category_inflows": "05_category_inflows.csv",
    "industry_folio_count": "06_industry_folio_count.csv",
    "scheme_performance": "07_scheme_performance.csv",
    "investor_transactions": "08_investor_transactions.csv",
    "portfolio_holdings": "09_portfolio_holdings.csv",
    "benchmark_indices": "10_benchmark_indices.csv",
}
KEYS = {
    "fund_master": ["amfi_code"],
    "nav_history": ["amfi_code", "date"],
    "aum_by_fund_house": ["date", "fund_house"],
    "monthly_sip_inflows": ["month"],
    "category_inflows": ["month", "category"],
    "industry_folio_count": ["month"],
    "scheme_performance": ["amfi_code"],
    "investor_transactions": None,  # No source transaction key; exact duplicate rows are removed.
    "portfolio_holdings": ["amfi_code", "stock_symbol", "portfolio_date"],
    "benchmark_indices": ["date", "index_name"],
}

NUMERIC_COLUMNS = {
    "fund_master": ["expense_ratio_pct", "exit_load_pct", "min_sip_amount", "min_lumpsum_amount"],
    "nav_history": ["nav"],
    "aum_by_fund_house": ["aum_lakh_crore", "aum_crore", "num_schemes"],
    "monthly_sip_inflows": ["sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"],
    "category_inflows": ["net_inflow_crore"],
    "industry_folio_count": ["total_folios_crore", "equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"],
    "scheme_performance": ["return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct", "max_drawdown_pct", "aum_crore", "expense_ratio_pct", "morningstar_rating"],
    "investor_transactions": ["amount_inr", "annual_income_lakh"],
    "portfolio_holdings": ["weight_pct", "market_value_cr", "current_price_inr"],
    "benchmark_indices": ["close_value"],
}


def _date_strings(series: pd.Series, month_only: bool = False) -> pd.Series:
    """Parse source dates and return normalized ISO date strings."""
    dates = pd.to_datetime(series, errors="coerce")
    if month_only:
        dates = dates.dt.to_period("M").dt.to_timestamp()
    return dates.dt.strftime("%Y-%m-%d")


def clean_sources() -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Read, standardize and validate the ten raw data sources."""
    PROCESSED.mkdir(parents=True, exist_ok=True)
    cleaned: dict[str, pd.DataFrame] = {}
    notes: list[str] = []

    for key, filename in SOURCES.items():
        frame = pd.read_csv(RAW / filename)
        source_rows = len(frame)
        frame.columns = [column.strip() for column in frame.columns]
        if "amfi_code" in frame:
            frame["amfi_code"] = frame["amfi_code"].astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
        for column in NUMERIC_COLUMNS[key]:
            bad_values = frame[column].notna() & pd.to_numeric(frame[column], errors="coerce").isna()
            if bad_values.any():
                notes.append(f"{filename}: {int(bad_values.sum())} non-numeric value(s) in `{column}` coerced to null.")
            frame[column] = pd.to_numeric(frame[column], errors="coerce")

        for column in ("date", "transaction_date", "portfolio_date"):
            if column in frame:
                parsed = pd.to_datetime(frame[column], errors="coerce")
                invalid = int(parsed.isna().sum())
                if invalid:
                    notes.append(f"{filename}: {invalid} invalid date value(s) in `{column}` removed.")
                frame = frame.loc[parsed.notna()].copy()
                frame[column] = parsed.loc[parsed.notna()].dt.strftime("%Y-%m-%d")
        if "month" in frame:
            parsed_month = pd.to_datetime(frame["month"].astype("string").str.slice(0, 7), format="%Y-%m", errors="coerce")
            invalid = int(parsed_month.isna().sum())
            if invalid:
                notes.append(f"{filename}: {invalid} invalid month value(s) removed.")
            frame = frame.loc[parsed_month.notna()].copy()
            frame["month"] = parsed_month.loc[parsed_month.notna()].dt.strftime("%Y-%m-%d")

        if key == "nav_history":
            frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d")
            frame = frame.sort_values(["amfi_code", "date"])
            before = len(frame)
            frame = frame.drop_duplicates(subset=KEYS[key], keep="last")
            duplicate_count = before - len(frame)
            if duplicate_count:
                notes.append(f"{filename}: removed {duplicate_count} duplicate `(amfi_code, date)` row(s).")
            invalid_nav = frame["nav"].isna() | (frame["nav"] <= 0)
            invalid_count = int(invalid_nav.sum())
            if invalid_count:
                notes.append(f"{filename}: removed {invalid_count} null/non-positive NAV row(s).")
                frame = frame.loc[~invalid_nav].copy()

            daily_groups: list[pd.DataFrame] = []
            for amfi_code, group in frame.groupby("amfi_code", sort=False):
                group = group.set_index("date").sort_index()
                all_days = pd.date_range(group.index.min(), group.index.max(), freq="D")
                daily = group.reindex(all_days)
                daily["amfi_code"] = amfi_code
                daily["is_imputed"] = daily["nav"].isna()
                daily["nav"] = daily["nav"].ffill()
                daily.index.name = "date"
                daily_groups.append(daily.reset_index())
            frame = pd.concat(daily_groups, ignore_index=True)
            frame["date"] = frame["date"].dt.strftime("%Y-%m-%d")
            imputed = int(frame["is_imputed"].sum())
            notes.append(
                f"{filename}: calendar-expanded and forward-filled {imputed:,} non-trading-day NAV row(s); `is_imputed` marks them."
            )
        elif key == "investor_transactions":
            aliases = {
                "sip": "SIP", "systematic investment plan": "SIP",
                "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "lump-sum": "Lumpsum",
                "redemption": "Redemption",
            }
            values = frame["transaction_type"].astype("string").str.strip().str.casefold()
            standardized = values.map(aliases)
            unknown = int(standardized.isna().sum())
            if unknown:
                notes.append(f"{filename}: dropped {unknown} transaction row(s) with unsupported transaction_type.")
                frame = frame.loc[standardized.notna()].copy()
                standardized = standardized.loc[standardized.notna()]
            frame["transaction_type"] = standardized.to_numpy()
            invalid_amount = frame["amount_inr"].isna() | (frame["amount_inr"] <= 0)
            invalid_count = int(invalid_amount.sum())
            if invalid_count:
                notes.append(f"{filename}: dropped {invalid_count} transaction row(s) with amount_inr <= 0 or invalid amount.")
                frame = frame.loc[~invalid_amount].copy()
            kyc_values = frame["kyc_status"].astype("string").str.strip().str.casefold()
            kyc_aliases = {"verified": "Verified", "pending": "Pending", "rejected": "Rejected", "failed": "Rejected"}
            standardized_kyc = kyc_values.map(kyc_aliases)
            unknown_kyc = int(standardized_kyc.isna().sum())
            if unknown_kyc:
                notes.append(f"{filename}: mapped {unknown_kyc} unrecognized KYC status value(s) to `Unknown`.")
            frame["kyc_status"] = standardized_kyc.fillna("Unknown").to_numpy()
            notes.append(f"{filename}: standardized transaction types={sorted(frame['transaction_type'].dropna().unique().tolist())}; KYC statuses={sorted(frame['kyc_status'].dropna().unique().tolist())}.")
            frame.insert(0, "transaction_id", range(1, len(frame) + 1))
        elif key == "scheme_performance":
            return_cols = ["return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct", "alpha"]
            missing_return_row = frame[return_cols].isna().any(axis=1)
            if missing_return_row.any():
                notes.append(f"{filename}: {int(missing_return_row.sum())} row(s) have at least one missing/non-numeric return or alpha value.")
            expense_out = frame["expense_ratio_pct"].isna() | ~frame["expense_ratio_pct"].between(0.1, 2.5, inclusive="both")
            if expense_out.any():
                notes.append(f"{filename}: {int(expense_out.sum())} expense ratio value(s) fall outside 0.1%–2.5% or are missing.")
            else:
                notes.append(f"{filename}: expense ratios span {frame['expense_ratio_pct'].min():.2f}%–{frame['expense_ratio_pct'].max():.2f}%, within the 0.1%–2.5% check range.")
            frame["anomaly_flags"] = [
                ";".join(flag for flag in flags if flag)
                for flags in zip(
                    ["return_value_missing" if flagged else "" for flagged in missing_return_row],
                    ["expense_ratio_out_of_range" if flagged else "" for flagged in expense_out],
                )
            ]

        if key not in {"nav_history", "investor_transactions"}:
            subset = KEYS[key]
            before = len(frame)
            frame = frame.drop_duplicates(subset=subset, keep="last")
            duplicate_count = before - len(frame)
            if duplicate_count:
                notes.append(f"{filename}: removed {duplicate_count} duplicate key row(s) on {subset}.")

        if key == "investor_transactions":
            before = len(frame)
            frame = frame.drop_duplicates(subset=frame.columns.difference(["transaction_id"]).tolist(), keep="first")
            duplicate_count = before - len(frame)
            frame["transaction_id"] = range(1, len(frame) + 1)
            if duplicate_count:
                notes.append(f"{filename}: removed {duplicate_count} exact duplicate transaction row(s).")

        if "amfi_code" in frame:
            frame["amfi_code"] = frame["amfi_code"].astype("string")
        output_name = filename
        frame.to_csv(PROCESSED / output_name, index=False)
        cleaned[key] = frame
        notes.append(f"{filename}: {source_rows:,} source rows → {len(frame):,} cleaned rows.")

    return cleaned, notes


def make_date_dimension(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build a calendar dimension covering every fact date."""
    date_columns = {
        "nav_history": "date", "aum_by_fund_house": "date", "monthly_sip_inflows": "month",
        "category_inflows": "month", "industry_folio_count": "month",
        "investor_transactions": "transaction_date", "portfolio_holdings": "portfolio_date",
        "benchmark_indices": "date",
    }
    all_dates = pd.concat(
        [pd.to_datetime(frames[name][column], errors="coerce").dropna() for name, column in date_columns.items()],
        ignore_index=True,
    )
    full_range = pd.date_range(all_dates.min().normalize(), all_dates.max().normalize(), freq="D")
    dim_date = pd.DataFrame({"date": full_range.strftime("%Y-%m-%d")})
    date_values = pd.to_datetime(dim_date["date"])
    dim_date["year"] = date_values.dt.year
    dim_date["month"] = date_values.dt.month
    dim_date["month_name"] = date_values.dt.month_name()
    dim_date["quarter"] = date_values.dt.quarter
    dim_date["day_of_month"] = date_values.dt.day
    dim_date["day_of_week"] = date_values.dt.day_of_week
    dim_date["is_weekend"] = (date_values.dt.day_of_week >= 5).astype(int)
    return dim_date


def build_load_frames(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Prepare normalized dimension and fact frames for SQLite loading."""
    fund = frames["fund_master"]
    perf = frames["scheme_performance"]
    aum = frames["aum_by_fund_house"]
    holdings = frames["portfolio_holdings"]
    benchmarks = frames["benchmark_indices"]

    dim_fund = fund.copy()
    dim_fund_house = pd.DataFrame({"fund_house": sorted(set(fund["fund_house"].dropna()) | set(aum["fund_house"].dropna()))})
    category_values = set(frames["category_inflows"]["category"].dropna()) | set(fund["category"].dropna()) | set(fund["sub_category"].dropna())
    dim_category = pd.DataFrame({"category_name": sorted(category_values)})
    benchmark_values = set(benchmarks["index_name"].dropna()) | set(fund["benchmark"].dropna())
    dim_benchmark = pd.DataFrame({"benchmark_name": sorted(benchmark_values)})
    dim_stock = holdings[["stock_symbol", "stock_name", "sector"]].drop_duplicates("stock_symbol").sort_values("stock_symbol").reset_index(drop=True)

    transactions = frames["investor_transactions"].copy()

    return {
        "dim_fund": dim_fund,
        "dim_fund_house": dim_fund_house,
        "dim_category": dim_category,
        "dim_benchmark": dim_benchmark,
        "dim_stock": dim_stock,
        "dim_date": make_date_dimension(frames),
        "fact_nav": frames["nav_history"],
        "fact_transactions": transactions,
        "fact_performance": perf,
        "fact_aum": aum,
        "fact_sip": frames["monthly_sip_inflows"],
        "fact_category_inflows": frames["category_inflows"],
        "fact_folio_count": frames["industry_folio_count"],
        "fact_holdings": holdings[["amfi_code", "stock_symbol", "portfolio_date", "weight_pct", "market_value_cr", "current_price_inr"]],
        "fact_benchmark": benchmarks,
    }


COLUMN_DEFINITIONS = {
    "amfi_code": "AMFI scheme identifier; joins fund-level records to `dim_fund`.",
    "fund_house": "Asset management company name.",
    "scheme_name": "Mutual fund scheme display name.",
    "category": "Broad scheme or inflow category.",
    "sub_category": "More specific SEBI-style scheme classification.",
    "plan": "Investment plan variant, such as Regular or Direct.",
    "launch_date": "Scheme launch date.",
    "benchmark": "Named benchmark associated with the scheme.",
    "expense_ratio_pct": "Annual scheme expense ratio in percentage points.",
    "exit_load_pct": "Exit load in percentage points.",
    "min_sip_amount": "Minimum SIP installment amount in INR.",
    "min_lumpsum_amount": "Minimum lump-sum investment amount in INR.",
    "fund_manager": "Named scheme fund manager from the supplied fund master.",
    "risk_category": "Qualitative investor risk category.",
    "sebi_category_code": "Source-provided SEBI category code.",
    "date": "Calendar observation date in ISO YYYY-MM-DD format.",
    "month": "Month key stored as the first day of the month in ISO format.",
    "nav": "Net asset value per unit; must be greater than zero.",
    "is_imputed": "1 when NAV was carried forward to a non-trading calendar date; otherwise 0.",
    "aum_lakh_crore": "Assets under management in lakh crore INR.",
    "aum_crore": "Assets under management in crore INR.",
    "num_schemes": "Count of schemes reported for the fund house.",
    "sip_inflow_crore": "Monthly SIP inflow in crore INR.",
    "active_sip_accounts_crore": "Active SIP accounts in crore.",
    "new_sip_accounts_lakh": "New SIP accounts in lakh.",
    "sip_aum_lakh_crore": "SIP assets under management in lakh crore INR.",
    "yoy_growth_pct": "Source-reported year-over-year SIP inflow growth percentage; unavailable for the first baseline year.",
    "net_inflow_crore": "Net category inflow in crore INR for the month.",
    "total_folios_crore": "Total mutual fund folios in crore.",
    "equity_folios_crore": "Equity folios in crore.",
    "debt_folios_crore": "Debt folios in crore.",
    "hybrid_folios_crore": "Hybrid folios in crore.",
    "others_folios_crore": "Other-category folios in crore.",
    "return_1yr_pct": "Scheme total return over one year in percentage points.",
    "return_3yr_pct": "Annualized scheme return over three years in percentage points.",
    "return_5yr_pct": "Annualized scheme return over five years in percentage points.",
    "benchmark_3yr_pct": "Annualized benchmark return over three years in percentage points.",
    "alpha": "Source-reported excess return metric in percentage points.",
    "beta": "Source-reported market sensitivity coefficient.",
    "sharpe_ratio": "Source-reported risk-adjusted return ratio.",
    "sortino_ratio": "Source-reported downside-risk-adjusted return ratio.",
    "std_dev_ann_pct": "Annualized return standard deviation in percentage points.",
    "max_drawdown_pct": "Largest peak-to-trough decline in percentage points.",
    "morningstar_rating": "Source-provided rating on its numeric rating scale.",
    "risk_grade": "Source-provided qualitative risk grade.",
    "anomaly_flags": "Semicolon-separated validation flags; blank means no flagged condition.",
    "transaction_id": "Generated sequential surrogate key; the source file has no transaction identifier.",
    "investor_id": "Source-provided pseudonymous investor identifier.",
    "transaction_date": "Transaction date in ISO YYYY-MM-DD format.",
    "transaction_type": "Standardized to SIP, Lumpsum, or Redemption.",
    "amount_inr": "Transaction amount in INR; retained only when greater than zero.",
    "state": "Investor state or union territory as supplied.",
    "city": "Investor city as supplied.",
    "city_tier": "Source-provided city market tier.",
    "age_group": "Source-provided investor age band.",
    "gender": "Source-provided gender category.",
    "annual_income_lakh": "Annual income in lakh INR.",
    "payment_mode": "Transaction payment channel.",
    "kyc_status": "Standardized KYC state: Verified, Pending, Rejected, or Unknown.",
    "stock_symbol": "Exchange ticker or stock symbol for a portfolio holding.",
    "stock_name": "Company or security name.",
    "sector": "Source-provided industry sector.",
    "weight_pct": "Portfolio weight in percentage points.",
    "market_value_cr": "Holding market value in crore INR.",
    "current_price_inr": "Source-provided current price in INR.",
    "portfolio_date": "Portfolio holdings snapshot date in ISO format.",
    "index_name": "Benchmark index name.",
    "close_value": "Benchmark index closing value.",
    "year": "Calendar year derived from the date key.",
    "month_name": "English month name derived from the date key.",
    "quarter": "Calendar quarter number (1–4) derived from the date key.",
    "day_of_month": "Day number within the month.",
    "day_of_week": "Weekday number where Monday is 0 and Sunday is 6.",
    "is_weekend": "1 for Saturday or Sunday; otherwise 0.",
    "category_name": "Category label used by category-inflow facts.",
    "benchmark_name": "Benchmark index label or scheme benchmark name.",
}


TABLE_SOURCES = {
    "dim_fund": "01_fund_master.csv",
    "dim_fund_house": "01_fund_master.csv; 03_aum_by_fund_house.csv",
    "dim_category": "01_fund_master.csv; 05_category_inflows.csv",
    "dim_benchmark": "01_fund_master.csv; 10_benchmark_indices.csv",
    "dim_stock": "09_portfolio_holdings.csv",
    "dim_date": "All date-bearing source CSVs",
    "fact_nav": "02_nav_history.csv (calendar-expanded and forward-filled)",
    "fact_transactions": "08_investor_transactions.csv",
    "fact_performance": "07_scheme_performance.csv",
    "fact_aum": "03_aum_by_fund_house.csv",
    "fact_sip": "04_monthly_sip_inflows.csv",
    "fact_category_inflows": "05_category_inflows.csv",
    "fact_folio_count": "06_industry_folio_count.csv",
    "fact_holdings": "09_portfolio_holdings.csv",
    "fact_benchmark": "10_benchmark_indices.csv",
}


def write_data_dictionary(load_frames: dict[str, pd.DataFrame]) -> None:
    """Write table columns, types, definitions and source references."""
    path = ROOT / "data_dictionary.md"
    lines = [
        "# Data dictionary", "",
        "Column types below describe the loaded SQLite database. Source references identify the original CSV inputs; processing changes are documented in `reports/day2_load_summary.md`.", "",
    ]
    for table, frame in load_frames.items():
        lines.extend([f"## `{table}`", "", f"Source: `{TABLE_SOURCES[table]}`", "", "| Column | SQLite type | Business definition |", "|---|---|---|"])
        for column in frame.columns:
            dtype = frame[column].dtype
            if pd.api.types.is_bool_dtype(dtype) or pd.api.types.is_integer_dtype(dtype):
                sqlite_type = "INTEGER"
            elif pd.api.types.is_numeric_dtype(dtype):
                sqlite_type = "REAL"
            else:
                sqlite_type = "TEXT"
            definition = COLUMN_DEFINITIONS.get(column, f"Source-provided `{column}` value for this table.")
            lines.append(f"| `{column}` | {sqlite_type} | {definition} |")
        lines.append("")
    lines.extend(
        [
            "## Key relationships", "",
            "- `dim_fund.amfi_code` → `fact_nav`, `fact_transactions`, `fact_performance`, and `fact_holdings`.",
            "- `dim_date.date` → all date-grained facts; monthly facts use the first calendar day of each month.",
            "- `dim_fund_house.fund_house` → `fact_aum` and `fact_performance`.",
            "- `dim_category.category_name` → `fact_category_inflows.category`.",
            "- `dim_stock.stock_symbol` → `fact_holdings.stock_symbol`.",
            "- `dim_benchmark.benchmark_name` → `fact_benchmark.index_name`.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def load_database(load_frames: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Recreate the SQLite database, load tables and verify row counts."""
    if DB_PATH.exists():
        DB_PATH.unlink()
    engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        """Enable SQLite foreign-key enforcement for this connection."""
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    statements = [statement.strip() for statement in SCHEMA_PATH.read_text(encoding="utf-8").split(";") if statement.strip()]
    with engine.begin() as connection:
        for statement in statements:
            connection.exec_driver_sql(statement)

    load_order = [
        "dim_fund", "dim_fund_house", "dim_category", "dim_benchmark", "dim_stock", "dim_date",
        "fact_nav", "fact_transactions", "fact_performance", "fact_aum", "fact_sip",
        "fact_category_inflows", "fact_folio_count", "fact_holdings", "fact_benchmark",
    ]
    expected = {}
    with engine.begin() as connection:
        for table in load_order:
            frame = load_frames[table]
            frame.to_sql(table, con=connection, if_exists="append", index=False, method="multi", chunksize=2000)
            expected[table] = len(frame)

    with engine.connect() as connection:
        actual = {table: connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one() for table in load_order}
        violations = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    engine.dispose()
    if expected != actual:
        raise RuntimeError(f"Database row count mismatch: expected={expected}; actual={actual}")
    if violations:
        raise RuntimeError(f"Database foreign key violations: {violations[:10]}")
    return actual


def main() -> None:
    """Run data cleaning, schema loading and the Day 2 summary."""
    frames, notes = clean_sources()
    load_frames = build_load_frames(frames)
    counts = load_database(load_frames)
    write_data_dictionary(load_frames)

    lines = [
        "# Day 2 cleaning and SQLite load summary", "",
        f"Database: `{DB_PATH.name}`", "",
        "## Processed CSV rows", "",
        "| Source file | Cleaned rows |", "|---|---:|",
    ]
    for key, filename in SOURCES.items():
        lines.append(f"| `{filename}` | {len(frames[key]):,} |")
    lines.extend(["", "## Loaded table rows", "", "| Table | Rows |", "|---|---:|"])
    lines.extend(f"| `{table}` | {count:,} |" for table, count in counts.items())
    lines.extend(["", "## Cleaning and validation notes", ""])
    lines.extend(f"- {note}" for note in notes)
    lines.extend(
        [
            "",
            "`fact_nav` includes calendar dates between each scheme's first and last observation; carried-forward weekend/holiday values are marked by `is_imputed=1`. Its row count therefore exceeds the source NAV row count when non-trading dates are inserted.",
            "",
            "All fact tables loaded from processed CSVs match their processed row counts. Foreign key check returned no violations.",
            "",
        ]
    )
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Processed CSVs: {len(SOURCES)}")
    print(f"Database: {DB_PATH}")
    print("Loaded table row counts:")
    print(json.dumps(counts, indent=2))
    print(f"Foreign keys: clean\nSummary: {REPORT_PATH.relative_to(ROOT)}")
    print("Data dictionary: data_dictionary.md")


if __name__ == "__main__":
    main()
