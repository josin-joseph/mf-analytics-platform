# Day 1 data quality summary

## 01_fund_master.csv
- Shape: 40 rows × 15 columns
- Duplicate rows: 0
- Nulls: none

## 02_nav_history.csv
- Shape: 46,000 rows × 3 columns
- Duplicate rows: 0
- Nulls: none

## 03_aum_by_fund_house.csv
- Shape: 90 rows × 5 columns
- Duplicate rows: 0
- Nulls: none

## 04_monthly_sip_inflows.csv
- Shape: 48 rows × 6 columns
- Duplicate rows: 0
- Nulls: `yoy_growth_pct` 12

## 05_category_inflows.csv
- Shape: 144 rows × 3 columns
- Duplicate rows: 0
- Nulls: none

## 06_industry_folio_count.csv
- Shape: 21 rows × 6 columns
- Duplicate rows: 0
- Nulls: none

## 07_scheme_performance.csv
- Shape: 40 rows × 19 columns
- Duplicate rows: 0
- Nulls: none

## 08_investor_transactions.csv
- Shape: 32,778 rows × 13 columns
- Duplicate rows: 0
- Nulls: none

## 09_portfolio_holdings.csv
- Shape: 322 rows × 8 columns
- Duplicate rows: 0
- Nulls: none

## 10_benchmark_indices.csv
- Shape: 8,050 rows × 3 columns
- Duplicate rows: 0
- Nulls: none

## AMFI scheme code validation
- Distinct fund master codes: 40
- Present in NAV history: 40 of 40
- Master codes missing from NAV: none
- NAV codes absent from fund master: none
- Numeric code lengths observed: [6]
- Interpretation: `amfi_code` is used as an identifier/key in these files. The numeric code is not parsed into AMC or category fields; those attributes come from the fund master.

## Anomalies and notes
- `04_monthly_sip_inflows.csv` has 12 null `yoy_growth_pct` values in its first 12 months (2022); these are consistent with the absence of a prior-year comparison period.
- All other provided CSV fields have no nulls, and none of the 10 provided files contains duplicate rows.
- Pandas infers dtypes from the CSV values. Date-like columns are read as strings and should be parsed explicitly in downstream ETL.

## Live NAV API metadata check
- mfapi.in returned scheme names that differ from several requested labels/codes. Use `reports/live_nav_fetch_summary.csv` to map each requested label to the API's actual metadata; do not rely on the filename label as the scheme identity.
- Code `125497` requested as `HDFC Top 100 Direct`; API reports `SBI Mutual Fund — SBI SMALL CAP FUND - Direct Plan - Growth`.
- Code `119551` requested as `SBI Bluechip`; API reports `Aditya Birla Sun Life Mutual Fund — Aditya Birla Sun Life Banking & PSU Debt Fund - Direct Plan - IDCW-Re-investment`.
- Code `120503` requested as `ICICI Bluechip`; API reports `Axis Mutual Fund — Axis ELSS- Tax Saver Fund - Direct Plan - Growth Option`.
- Code `119092` requested as `Axis Bluechip`; API reports `HDFC Mutual Fund — HDFC Money Market Fund - Direct Plan - Growth Option`.
- Code `120841` requested as `Kotak Bluechip`; API reports `quant Mutual Fund — Quant Mid Cap Fund - Direct Plan - Growth Option`.
