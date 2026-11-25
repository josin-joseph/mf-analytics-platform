-- 1. Top five schemes by reported scheme AUM.
SELECT f.amfi_code, f.scheme_name, f.fund_house, p.aum_crore
FROM fact_performance AS p
JOIN dim_fund AS f USING (amfi_code)
ORDER BY p.aum_crore DESC
LIMIT 5;

-- 2. Average NAV by month and scheme.
SELECT amfi_code, strftime('%Y-%m', date) AS month, ROUND(AVG(nav), 4) AS average_nav
FROM fact_nav
GROUP BY amfi_code, strftime('%Y-%m', date)
ORDER BY month, amfi_code;

-- 3. SIP year-over-year growth calculated from monthly inflows.
WITH sip AS (
  SELECT month, sip_inflow_crore,
         LAG(sip_inflow_crore, 12) OVER (ORDER BY month) AS prior_year_inflow
  FROM fact_sip
)
SELECT month, sip_inflow_crore, prior_year_inflow,
       ROUND(100.0 * (sip_inflow_crore - prior_year_inflow) / NULLIF(prior_year_inflow, 0), 2) AS yoy_growth_pct
FROM sip
WHERE prior_year_inflow IS NOT NULL
ORDER BY month;

-- 4. Transaction count and value by state.
SELECT state, COUNT(*) AS transaction_count, SUM(amount_inr) AS total_amount_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_inr DESC;

-- 5. Funds with expense ratio below 1%.
SELECT amfi_code, scheme_name, fund_house, expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct;

-- 6. Latest fund-house AUM ranking.
WITH latest AS (SELECT MAX(date) AS date FROM fact_aum)
SELECT a.fund_house, a.aum_crore, a.num_schemes
FROM fact_aum AS a JOIN latest USING (date)
ORDER BY a.aum_crore DESC;

-- 7. Risk-adjusted performance ranking (Sharpe ratio).
SELECT f.scheme_name, f.category, p.sharpe_ratio, p.sortino_ratio, p.risk_grade
FROM fact_performance AS p JOIN dim_fund AS f USING (amfi_code)
ORDER BY p.sharpe_ratio DESC
LIMIT 10;

-- 8. Monthly transaction counts and amounts by transaction type.
SELECT strftime('%Y-%m', transaction_date) AS month, transaction_type,
       COUNT(*) AS transaction_count, SUM(amount_inr) AS amount_inr
FROM fact_transactions
GROUP BY month, transaction_type
ORDER BY month, transaction_type;

-- 9. Sector concentration in portfolio holdings.
SELECT s.sector, ROUND(SUM(h.market_value_cr), 2) AS market_value_cr,
       ROUND(AVG(h.weight_pct), 2) AS average_holding_weight_pct
FROM fact_holdings AS h JOIN dim_stock AS s USING (stock_symbol)
GROUP BY s.sector
ORDER BY market_value_cr DESC;

-- 10. Benchmark index returns over the available period.
WITH bounds AS (
  SELECT index_name, MIN(date) AS first_date, MAX(date) AS last_date
  FROM fact_benchmark GROUP BY index_name
)
SELECT b.index_name, bounds.first_date, bounds.last_date,
       first.close_value AS first_close, last.close_value AS last_close,
       ROUND(100.0 * (last.close_value / first.close_value - 1), 2) AS period_return_pct
FROM bounds
JOIN fact_benchmark AS first ON first.index_name = bounds.index_name AND first.date = bounds.first_date
JOIN fact_benchmark AS last ON last.index_name = bounds.index_name AND last.date = bounds.last_date
ORDER BY period_return_pct DESC;
