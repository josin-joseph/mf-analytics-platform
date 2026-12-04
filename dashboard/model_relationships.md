# Power BI import and relationship guide

## Source tables

Import the ten cleaned files from `../data/processed/` as separate tables. The HTML dashboard embeds those same tables for a standalone interactive preview. The page-one market KPI cards use `industry_kpi_anchors.csv`, which records the industry values supplied in the capstone brief; the 10-AMC AUM sample sums to ₹62.74 lakh crore in the latest 2025 snapshot, and the provided fund master contains 40 schemes.

| Table | Grain | Key fields |
|---|---|---|
| `Fund_Master` | One row per scheme | `amfi_code` |
| `NAV_History` | Scheme × valuation date | `amfi_code`, `date` |
| `AUM_By_Fund_House` | AMC × snapshot date | `fund_house`, `date` |
| `Monthly_SIP_Inflows` | Month | `month` |
| `Category_Inflows` | Category × month | `category`, `month` |
| `Industry_Folio_Count` | Month | `month` |
| `Scheme_Performance` | One row per scheme | `amfi_code` |
| `Investor_Transactions` | One row per transaction | `transaction_id`, `amfi_code`, `transaction_date` |
| `Portfolio_Holdings` | Scheme × stock × portfolio date | `amfi_code`, `portfolio_date` |
| `Benchmark_Indices` | Index × valuation date | `index_name`, `date` |
| `Industry_KPI_Anchors` | One row per reference month | `as_of_month` |

Set all `amfi_code` columns to **Text** before creating relationships so codes remain stable.

## Suggested star-schema relationships

Create `Dim_Date` with one row per calendar date and `Dim_FundHouse` with one row per unique AMC. Use one-to-many, single-direction relationships from dimensions to facts.

| One side | Many side | Cardinality |
|---|---|---|
| `Fund_Master[amfi_code]` | `NAV_History[amfi_code]` | 1:* |
| `Fund_Master[amfi_code]` | `Scheme_Performance[amfi_code]` | 1:1 (one row per scheme on both sides) |
| `Fund_Master[amfi_code]` | `Investor_Transactions[amfi_code]` | 1:* |
| `Fund_Master[amfi_code]` | `Portfolio_Holdings[amfi_code]` | 1:* |
| `Dim_FundHouse[fund_house]` | `AUM_By_Fund_House[fund_house]` | 1:* |
| `Dim_Date[Date]` | `NAV_History[date]` | 1:* |
| `Dim_Date[Date]` | `AUM_By_Fund_House[date]` | 1:* |
| `Dim_Date[Date]` | `Investor_Transactions[transaction_date]` | 1:* |
| `Dim_Date[Date]` | `Benchmark_Indices[date]` | 1:* |
| `Dim_Date[Date]` | `Monthly_SIP_Inflows[month]` | 1:* |
| `Dim_Date[Date]` | `Category_Inflows[month]` | 1:* |
| `Dim_Date[Date]` | `Industry_Folio_Count[month]` | 1:* |

Create `Dim_Category[category]` for `Category_Inflows`. `Industry_KPI_Anchors` is a separate reference table and should not be related to the scheme-level facts. The AUM table is AMC-grain; do not join it directly to individual schemes because that would duplicate AMC AUM.

## Dashboard notes

- The four-page interactive preview is `bluestock_mf_dashboard.html`; it includes page navigation, performance and investor slicers, sortable scorecard rows, tooltips, and a click-through NAV detail modal.
- KPI cards show the brief's ₹81 lakh crore, ₹31,002 crore, 26.12 crore folios, and 1,908 scheme anchors. Sample-based charts are explicitly labelled. In particular, the AUM chart contains ten fund houses and the NAV/performance tables contain 40 schemes.
- The supplied benchmark series has a questionable NIFTY50 trend relative to other indices; the dashboard flags this before interpretation.
- The provided logo asset is not present in the workspace, so the dashboard uses a simple Bluestock wordmark and blue/emerald palette.
