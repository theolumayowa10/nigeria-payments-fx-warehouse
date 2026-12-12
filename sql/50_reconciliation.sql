-- =====================================================================
-- 50 Reconciliation: our totals vs totals the publishers print elsewhere.
-- Tolerance 0.5% for payments (vintage revisions seen in the audit were <=0.2%),
-- N0.10 for FX, 0.01 index points for CPI.
-- =====================================================================

-- R1. QSB Table A.9 monthly sums vs the annual e-Payment statistics page, channel by channel.
DROP TABLE IF EXISTS recon_payments_a9_vs_epayment;
CREATE TABLE recon_payments_a9_vs_epayment AS
WITH page AS (
    SELECT e.year, e.period_start, e.period_end, e.epay_label, m.channel_code, e.volume, e.value_ngn
    FROM stg_epayment_annual e
    JOIN ref_epayment_channel_map m
      ON e.year BETWEEN m.year_from AND m.year_to AND lower(e.epay_label) LIKE m.epay_label_like
    WHERE e.is_total_row = 0
), a9 AS (
    SELECT p.year, p.channel_code,
           COUNT(s.period_month)            AS months_found,
           (CAST(substr(p.period_end,6,2) AS INT) - CAST(substr(p.period_start,6,2) AS INT) + 1) AS months_expected,
           SUM(s.volume)                    AS volume,
           SUM(s.value_ngn_mn) * 1000000.0  AS value_ngn
    FROM page p
    LEFT JOIN stg_payments_monthly s
      ON s.channel_code = p.channel_code AND s.period_month BETWEEN p.period_start AND p.period_end
     AND s.volume IS NOT NULL
    GROUP BY p.year, p.channel_code, p.period_start, p.period_end
)
SELECT p.year, p.period_start || '..' || p.period_end AS period, p.channel_code, p.epay_label,
       a.months_found, a.months_expected,
       p.volume AS published_volume, a.volume AS a9_volume,
       ROUND(100.0 * (a.volume - p.volume) / NULLIF(p.volume, 0), 4) AS volume_diff_pct,
       p.value_ngn AS published_value_ngn, a.value_ngn AS a9_value_ngn,
       ROUND(100.0 * (a.value_ngn - p.value_ngn) / NULLIF(p.value_ngn, 0), 4) AS value_diff_pct,
       CASE WHEN a.months_found < a.months_expected THEN 'a9_incomplete'
            WHEN ABS(a.volume - p.volume) / NULLIF(p.volume, 0) <= 0.005
             AND ABS(a.value_ngn - p.value_ngn) / NULLIF(p.value_ngn, 0) <= 0.005 THEN 'match'
            ELSE 'mismatch' END AS status
FROM page p JOIN a9 a ON a.year = p.year AND a.channel_code = p.channel_code
ORDER BY p.year, p.channel_code;

-- R2. The page's own TOTAL vs the sum of its rows (the note says Cheques and MMOs are excluded).
DROP TABLE IF EXISTS recon_epayment_total_definition;
CREATE TABLE recon_epayment_total_definition AS
SELECT t.year,
       t.volume AS published_total_volume,
       SUM(CASE WHEN r.epay_label NOT IN ('Cheques','MMOs') THEN r.volume END) AS sum_excl_cheque_mmo_volume,
       t.value_ngn AS published_total_value,
       SUM(CASE WHEN r.epay_label NOT IN ('Cheques','MMOs') THEN r.value_ngn END) AS sum_excl_cheque_mmo_value,
       CASE WHEN ABS(t.volume - SUM(CASE WHEN r.epay_label NOT IN ('Cheques','MMOs') THEN r.volume END)) < 1
             AND ABS(t.value_ngn - SUM(CASE WHEN r.epay_label NOT IN ('Cheques','MMOs') THEN r.value_ngn END)) < 10
            THEN 'match' ELSE 'mismatch' END AS status
FROM stg_epayment_annual t
JOIN stg_epayment_annual r ON r.year = t.year AND r.is_total_row = 0
WHERE t.is_total_row = 1
GROUP BY t.year, t.volume, t.value_ngn;

-- R3. D.13 monthly NFEM vs the daily NFEM API (monthly avg = mean of daily weighted averages;
--     end-period = last trading day's weighted average).
DROP TABLE IF EXISTS recon_fx_monthly_vs_daily;
CREATE TABLE recon_fx_monthly_vs_daily AS
WITH daily AS (
    SELECT date_key, COUNT(*) AS trading_days, AVG(usd_ngn_wavg) AS mean_daily_wavg,
           (SELECT usd_ngn_wavg FROM fact_fx_daily x WHERE x.date_key = f.date_key
            ORDER BY rate_date DESC LIMIT 1) AS last_day_wavg
    FROM fact_fx_daily f GROUP BY date_key
)
SELECT d.period_month, y.trading_days,
       m.usd_ngn_avg AS d13_avg, y.mean_daily_wavg, ROUND(m.usd_ngn_avg - y.mean_daily_wavg, 4) AS avg_diff,
       m.usd_ngn_eop AS d13_eop, y.last_day_wavg,  ROUND(m.usd_ngn_eop - y.last_day_wavg, 4) AS eop_diff,
       CASE WHEN ABS(m.usd_ngn_avg - y.mean_daily_wavg) > 0.10 THEN 'mismatch'
            WHEN ABS(m.usd_ngn_eop - y.last_day_wavg) > 0.10 THEN 'eop_mismatch'  -- reported as a warning
            ELSE 'match' END AS status
FROM daily y
JOIN fact_fx m ON m.date_key = y.date_key AND m.fx_window = 'IE_NFEM'
JOIN dim_date d ON d.date_key = y.date_key
-- the first and current months are partial in the daily API
WHERE d.period_month > (SELECT MIN(substr(rate_date,1,7)) FROM fact_fx_daily)
ORDER BY d.period_month;

-- R4. D.13 published 'Annual Average' rows vs the mean of the 12 published monthly averages.
DROP TABLE IF EXISTS recon_fx_annual_average;
CREATE TABLE recon_fx_annual_average AS
SELECT a.year, a.fx_window, a.usd_ngn_avg_published,
       AVG(s.usd_ngn_avg) AS mean_of_monthly, COUNT(s.usd_ngn_avg) AS months,
       ROUND(a.usd_ngn_avg_published - AVG(s.usd_ngn_avg), 4) AS diff,
       CASE WHEN COUNT(s.usd_ngn_avg) < 12 THEN 'partial_year'
            WHEN ABS(a.usd_ngn_avg_published - AVG(s.usd_ngn_avg)) <= 0.10 THEN 'match' ELSE 'mismatch' END AS status
FROM stg_fx_annual_published a
JOIN stg_fx_monthly s ON s.fx_window = a.fx_window AND CAST(substr(s.period_month,1,4) AS INT) = a.year
GROUP BY a.year, a.fx_window, a.usd_ngn_avg_published
ORDER BY a.fx_window, a.year;

-- R5. NBS new-base headline CPI vs CBN's republication in QSB Table C.1.1b.
DROP TABLE IF EXISTS recon_cpi_nbs_vs_cbn;
CREATE TABLE recon_cpi_nbs_vs_cbn AS
SELECT d.period_month, c.cpi_index_2024 AS nbs_index, b.index_value AS cbn_c11b_index,
       ROUND(c.cpi_index_2024 - b.index_value, 6) AS diff,
       CASE WHEN ABS(c.cpi_index_2024 - b.index_value) <= 0.01 THEN 'match' ELSE 'mismatch' END AS status
FROM fact_cpi c
JOIN dim_date d USING (date_key)
JOIN stg_cpi_cbn_c11b b ON b.period_month = d.period_month
WHERE c.cpi_series = 'HEADLINE' AND c.cpi_source = 'nbs_2024_base'
ORDER BY d.period_month;

-- Summary, also surfaced in dq_result so one table tells the whole story.
DROP VIEW IF EXISTS recon_summary;
CREATE VIEW recon_summary AS
SELECT 'R1 A.9 vs e-payment page (channel-year)' AS reconciliation, status, COUNT(*) AS n FROM recon_payments_a9_vs_epayment GROUP BY status
UNION ALL SELECT 'R2 e-payment total definition', status, COUNT(*) FROM recon_epayment_total_definition GROUP BY status
UNION ALL SELECT 'R3 D.13 vs daily NFEM (month)', status, COUNT(*) FROM recon_fx_monthly_vs_daily GROUP BY status
UNION ALL SELECT 'R4 D.13 annual average', status, COUNT(*) FROM recon_fx_annual_average GROUP BY status
UNION ALL SELECT 'R5 NBS vs CBN CPI (month)', status, COUNT(*) FROM recon_cpi_nbs_vs_cbn GROUP BY status;

INSERT INTO dq_result
SELECT 'recon_' || substr(reconciliation, 1, 2), 'reconciliation',
       CASE WHEN reconciliation LIKE 'R1%' THEN 'warn' ELSE 'error' END,
       CASE WHEN SUM(CASE WHEN status = 'mismatch' THEN n ELSE 0 END) = 0 THEN 'pass' ELSE 'fail' END,
       GROUP_CONCAT(status || '=' || n, ', '), 'no mismatch', reconciliation
FROM recon_summary GROUP BY reconciliation;

INSERT INTO dq_result
SELECT 'recon_R3_end_period', 'reconciliation', 'warn',
       CASE WHEN COUNT(*) = 0 THEN 'pass' ELSE 'fail' END, COUNT(*), '0',
       'months where D.13 end-period differs from the last daily weighted average by >N0.10: '
       || COALESCE(GROUP_CONCAT(period_month || ' (' || ROUND(d13_eop, 4) || ' vs ' || ROUND(last_day_wavg, 4) || ')', ', '), '')
FROM recon_fx_monthly_vs_daily WHERE status = 'eop_mismatch';
