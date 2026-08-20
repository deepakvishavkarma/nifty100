-- Nifty100 exploratory and acceptance queries
SELECT COUNT(*) AS company_count FROM companies;
SELECT year, COUNT(*) AS rows FROM profitandloss GROUP BY year ORDER BY year;
SELECT company_id, COUNT(*) AS years FROM profitandloss GROUP BY company_id ORDER BY years;
SELECT COUNT(*) AS ratio_rows FROM financial_ratios;
SELECT COUNT(*) AS fk_violations FROM pragma_foreign_key_check;
SELECT broad_sector, COUNT(*) AS companies FROM sectors GROUP BY broad_sector ORDER BY companies DESC;
SELECT COUNT(*) AS positive_fcf FROM financial_ratios WHERE free_cash_flow_cr > 0;
SELECT company_id, MAX(year) AS latest_year FROM financial_ratios GROUP BY company_id LIMIT 10;
SELECT COUNT(*) AS docs_missing FROM documents WHERE annual_report IS NULL OR TRIM(annual_report)='';
SELECT company_id, debt_to_equity FROM financial_ratios WHERE debt_to_equity IS NOT NULL ORDER BY debt_to_equity DESC LIMIT 10;
