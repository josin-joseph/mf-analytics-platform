# Data dictionary

Column types below describe the loaded SQLite database. Source references identify the original CSV inputs; processing changes are documented in `reports/day2_load_summary.md`.

## `dim_fund`

Source: `01_fund_master.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `amfi_code` | TEXT | AMFI scheme identifier; joins fund-level records to `dim_fund`. |
| `fund_house` | TEXT | Asset management company name. |
| `scheme_name` | TEXT | Mutual fund scheme display name. |
| `category` | TEXT | Broad scheme or inflow category. |
| `sub_category` | TEXT | More specific SEBI-style scheme classification. |
| `plan` | TEXT | Investment plan variant, such as Regular or Direct. |
| `launch_date` | TEXT | Scheme launch date. |
| `benchmark` | TEXT | Named benchmark associated with the scheme. |
| `expense_ratio_pct` | REAL | Annual scheme expense ratio in percentage points. |
| `exit_load_pct` | REAL | Exit load in percentage points. |
| `min_sip_amount` | INTEGER | Minimum SIP installment amount in INR. |
| `min_lumpsum_amount` | INTEGER | Minimum lump-sum investment amount in INR. |
| `fund_manager` | TEXT | Named scheme fund manager from the supplied fund master. |
| `risk_category` | TEXT | Qualitative investor risk category. |
| `sebi_category_code` | TEXT | Source-provided SEBI category code. |

## `dim_fund_house`

Source: `01_fund_master.csv; 03_aum_by_fund_house.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `fund_house` | TEXT | Asset management company name. |

## `dim_category`

Source: `01_fund_master.csv; 05_category_inflows.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `category_name` | TEXT | Category label used by category-inflow facts. |

## `dim_benchmark`

Source: `01_fund_master.csv; 10_benchmark_indices.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `benchmark_name` | TEXT | Benchmark index label or scheme benchmark name. |

## `dim_stock`

Source: `09_portfolio_holdings.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `stock_symbol` | TEXT | Exchange ticker or stock symbol for a portfolio holding. |
| `stock_name` | TEXT | Company or security name. |
| `sector` | TEXT | Source-provided industry sector. |

## `dim_date`

Source: `All date-bearing source CSVs`

| Column | SQLite type | Business definition |
|---|---|---|
| `date` | TEXT | Calendar observation date in ISO YYYY-MM-DD format. |
| `year` | INTEGER | Calendar year derived from the date key. |
| `month` | INTEGER | Month key stored as the first day of the month in ISO format. |
| `month_name` | TEXT | English month name derived from the date key. |
| `quarter` | INTEGER | Calendar quarter number (1–4) derived from the date key. |
| `day_of_month` | INTEGER | Day number within the month. |
| `day_of_week` | INTEGER | Weekday number where Monday is 0 and Sunday is 6. |
| `is_weekend` | INTEGER | 1 for Saturday or Sunday; otherwise 0. |

## `fact_nav`

Source: `02_nav_history.csv (calendar-expanded and forward-filled)`

| Column | SQLite type | Business definition |
|---|---|---|
| `date` | TEXT | Calendar observation date in ISO YYYY-MM-DD format. |
| `amfi_code` | TEXT | AMFI scheme identifier; joins fund-level records to `dim_fund`. |
| `nav` | REAL | Net asset value per unit; must be greater than zero. |
| `is_imputed` | INTEGER | 1 when NAV was carried forward to a non-trading calendar date; otherwise 0. |

## `fact_transactions`

Source: `08_investor_transactions.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `transaction_id` | INTEGER | Generated sequential surrogate key; the source file has no transaction identifier. |
| `investor_id` | TEXT | Source-provided pseudonymous investor identifier. |
| `transaction_date` | TEXT | Transaction date in ISO YYYY-MM-DD format. |
| `amfi_code` | TEXT | AMFI scheme identifier; joins fund-level records to `dim_fund`. |
| `transaction_type` | TEXT | Standardized to SIP, Lumpsum, or Redemption. |
| `amount_inr` | INTEGER | Transaction amount in INR; retained only when greater than zero. |
| `state` | TEXT | Investor state or union territory as supplied. |
| `city` | TEXT | Investor city as supplied. |
| `city_tier` | TEXT | Source-provided city market tier. |
| `age_group` | TEXT | Source-provided investor age band. |
| `gender` | TEXT | Source-provided gender category. |
| `annual_income_lakh` | REAL | Annual income in lakh INR. |
| `payment_mode` | TEXT | Transaction payment channel. |
| `kyc_status` | TEXT | Standardized KYC state: Verified, Pending, Rejected, or Unknown. |

## `fact_performance`

Source: `07_scheme_performance.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `amfi_code` | TEXT | AMFI scheme identifier; joins fund-level records to `dim_fund`. |
| `scheme_name` | TEXT | Mutual fund scheme display name. |
| `fund_house` | TEXT | Asset management company name. |
| `category` | TEXT | Broad scheme or inflow category. |
| `plan` | TEXT | Investment plan variant, such as Regular or Direct. |
| `return_1yr_pct` | REAL | Scheme total return over one year in percentage points. |
| `return_3yr_pct` | REAL | Annualized scheme return over three years in percentage points. |
| `return_5yr_pct` | REAL | Annualized scheme return over five years in percentage points. |
| `benchmark_3yr_pct` | REAL | Annualized benchmark return over three years in percentage points. |
| `alpha` | REAL | Source-reported excess return metric in percentage points. |
| `beta` | REAL | Source-reported market sensitivity coefficient. |
| `sharpe_ratio` | REAL | Source-reported risk-adjusted return ratio. |
| `sortino_ratio` | REAL | Source-reported downside-risk-adjusted return ratio. |
| `std_dev_ann_pct` | REAL | Annualized return standard deviation in percentage points. |
| `max_drawdown_pct` | REAL | Largest peak-to-trough decline in percentage points. |
| `aum_crore` | INTEGER | Assets under management in crore INR. |
| `expense_ratio_pct` | REAL | Annual scheme expense ratio in percentage points. |
| `morningstar_rating` | INTEGER | Source-provided rating on its numeric rating scale. |
| `risk_grade` | TEXT | Source-provided qualitative risk grade. |
| `anomaly_flags` | TEXT | Semicolon-separated validation flags; blank means no flagged condition. |

## `fact_aum`

Source: `03_aum_by_fund_house.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `date` | TEXT | Calendar observation date in ISO YYYY-MM-DD format. |
| `fund_house` | TEXT | Asset management company name. |
| `aum_lakh_crore` | REAL | Assets under management in lakh crore INR. |
| `aum_crore` | INTEGER | Assets under management in crore INR. |
| `num_schemes` | INTEGER | Count of schemes reported for the fund house. |

## `fact_sip`

Source: `04_monthly_sip_inflows.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `month` | TEXT | Month key stored as the first day of the month in ISO format. |
| `sip_inflow_crore` | INTEGER | Monthly SIP inflow in crore INR. |
| `active_sip_accounts_crore` | REAL | Active SIP accounts in crore. |
| `new_sip_accounts_lakh` | REAL | New SIP accounts in lakh. |
| `sip_aum_lakh_crore` | REAL | SIP assets under management in lakh crore INR. |
| `yoy_growth_pct` | REAL | Source-reported year-over-year SIP inflow growth percentage; unavailable for the first baseline year. |

## `fact_category_inflows`

Source: `05_category_inflows.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `month` | TEXT | Month key stored as the first day of the month in ISO format. |
| `category` | TEXT | Broad scheme or inflow category. |
| `net_inflow_crore` | REAL | Net category inflow in crore INR for the month. |

## `fact_folio_count`

Source: `06_industry_folio_count.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `month` | TEXT | Month key stored as the first day of the month in ISO format. |
| `total_folios_crore` | REAL | Total mutual fund folios in crore. |
| `equity_folios_crore` | REAL | Equity folios in crore. |
| `debt_folios_crore` | REAL | Debt folios in crore. |
| `hybrid_folios_crore` | REAL | Hybrid folios in crore. |
| `others_folios_crore` | REAL | Other-category folios in crore. |

## `fact_holdings`

Source: `09_portfolio_holdings.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `amfi_code` | TEXT | AMFI scheme identifier; joins fund-level records to `dim_fund`. |
| `stock_symbol` | TEXT | Exchange ticker or stock symbol for a portfolio holding. |
| `portfolio_date` | TEXT | Portfolio holdings snapshot date in ISO format. |
| `weight_pct` | REAL | Portfolio weight in percentage points. |
| `market_value_cr` | REAL | Holding market value in crore INR. |
| `current_price_inr` | REAL | Source-provided current price in INR. |

## `fact_benchmark`

Source: `10_benchmark_indices.csv`

| Column | SQLite type | Business definition |
|---|---|---|
| `date` | TEXT | Calendar observation date in ISO YYYY-MM-DD format. |
| `index_name` | TEXT | Benchmark index name. |
| `close_value` | REAL | Benchmark index closing value. |

## Key relationships

- `dim_fund.amfi_code` → `fact_nav`, `fact_transactions`, `fact_performance`, and `fact_holdings`.
- `dim_date.date` → all date-grained facts; monthly facts use the first calendar day of each month.
- `dim_fund_house.fund_house` → `fact_aum` and `fact_performance`.
- `dim_category.category_name` → `fact_category_inflows.category`.
- `dim_stock.stock_symbol` → `fact_holdings.stock_symbol`.
- `dim_benchmark.benchmark_name` → `fact_benchmark.index_name`.
