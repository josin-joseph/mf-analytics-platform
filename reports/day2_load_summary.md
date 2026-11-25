# Day 2 cleaning and SQLite load summary

Database: `bluestock_mf.db`

## Processed CSV rows

| Source file | Cleaned rows |
|---|---:|
| `01_fund_master.csv` | 40 |
| `02_nav_history.csv` | 64,320 |
| `03_aum_by_fund_house.csv` | 90 |
| `04_monthly_sip_inflows.csv` | 48 |
| `05_category_inflows.csv` | 144 |
| `06_industry_folio_count.csv` | 21 |
| `07_scheme_performance.csv` | 40 |
| `08_investor_transactions.csv` | 32,778 |
| `09_portfolio_holdings.csv` | 322 |
| `10_benchmark_indices.csv` | 8,050 |

## Loaded table rows

| Table | Rows |
|---|---:|
| `dim_fund` | 40 |
| `dim_fund_house` | 10 |
| `dim_category` | 17 |
| `dim_benchmark` | 17 |
| `dim_stock` | 30 |
| `dim_date` | 1,610 |
| `fact_nav` | 64,320 |
| `fact_transactions` | 32,778 |
| `fact_performance` | 40 |
| `fact_aum` | 90 |
| `fact_sip` | 48 |
| `fact_category_inflows` | 144 |
| `fact_folio_count` | 21 |
| `fact_holdings` | 322 |
| `fact_benchmark` | 8,050 |

## Cleaning and validation notes

- 01_fund_master.csv: 40 source rows → 40 cleaned rows.
- 02_nav_history.csv: calendar-expanded and forward-filled 18,320 non-trading-day NAV row(s); `is_imputed` marks them.
- 02_nav_history.csv: 46,000 source rows → 64,320 cleaned rows.
- 03_aum_by_fund_house.csv: 90 source rows → 90 cleaned rows.
- 04_monthly_sip_inflows.csv: 48 source rows → 48 cleaned rows.
- 05_category_inflows.csv: 144 source rows → 144 cleaned rows.
- 06_industry_folio_count.csv: 21 source rows → 21 cleaned rows.
- 07_scheme_performance.csv: expense ratios span 0.55%–1.64%, within the 0.1%–2.5% check range.
- 07_scheme_performance.csv: 40 source rows → 40 cleaned rows.
- 08_investor_transactions.csv: standardized transaction types=['Lumpsum', 'Redemption', 'SIP']; KYC statuses=['Pending', 'Verified'].
- 08_investor_transactions.csv: 32,778 source rows → 32,778 cleaned rows.
- 09_portfolio_holdings.csv: 322 source rows → 322 cleaned rows.
- 10_benchmark_indices.csv: 8,050 source rows → 8,050 cleaned rows.

`fact_nav` includes calendar dates between each scheme's first and last observation; carried-forward weekend/holiday values are marked by `is_imputed=1`. Its row count therefore exceeds the source NAV row count when non-trading dates are inserted.

All fact tables loaded from processed CSVs match their processed row counts. Foreign key check returned no violations.
