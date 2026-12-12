-- =====================================================================
-- 20 Cleaned (core) layer: conformed dimensions and facts.
-- Grain: month for payments, FX and CPI; day for fact_fx_daily.
-- Assumptions are encoded as columns so marts can filter on them.
-- =====================================================================

-- Core analysis window agreed in Step 1 (stable channel definitions).
DROP TABLE IF EXISTS ref_settings;
CREATE TABLE ref_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, note TEXT);
INSERT INTO ref_settings VALUES
 ('core_window_start', '2021-01', 'Approved Step 1: first month with stable ATM/POS/Web/Mobile-app definitions'),
 ('core_window_end',   '2026-03', 'Last month published in QSB Table A.9 (Q2 2026 vintage)'),
 ('fx_unification',    '2023-06', 'Month the FX windows were unified; I&E rate before this was not the sole official rate');

-- ---------------------------------------------------------------- dim_date (month grain)
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date AS
WITH RECURSIVE m(d) AS (
    SELECT date('2003-01-01')
    UNION ALL SELECT date(d, '+1 month') FROM m WHERE d < date('2026-12-01')
)
SELECT CAST(strftime('%Y%m', d) AS INTEGER)            AS date_key,
       strftime('%Y-%m', d)                            AS period_month,
       d                                               AS month_start,
       date(d, '+1 month', '-1 day')                   AS month_end,
       CAST(strftime('%Y', d) AS INTEGER)              AS year,
       (CAST(strftime('%m', d) AS INTEGER) + 2) / 3    AS quarter,
       CAST(strftime('%m', d) AS INTEGER)              AS month,
       strftime('%Y', d) || '-Q' || ((CAST(strftime('%m', d) AS INTEGER) + 2) / 3) AS year_quarter,
       CASE WHEN strftime('%Y-%m', d) BETWEEN (SELECT value FROM ref_settings WHERE key='core_window_start')
                                          AND (SELECT value FROM ref_settings WHERE key='core_window_end')
            THEN 1 ELSE 0 END                          AS is_core_window,
       CASE WHEN strftime('%Y-%m', d) < (SELECT value FROM ref_settings WHERE key='fx_unification')
            THEN 'pre_unification' ELSE 'unified' END  AS fx_regime,
       CASE WHEN strftime('%Y-%m', d) < '2020-01' THEN 'pre_2020_interbank_only'
            ELSE 'from_2020_incl_intrabank' END        AS payments_scope_regime
FROM m;

-- ---------------------------------------------------------------- dim_channel
DROP TABLE IF EXISTS dim_channel;
CREATE TABLE dim_channel AS
SELECT ROW_NUMBER() OVER (ORDER BY r.sort_order, g.valid_from) AS channel_key,
       r.channel_code, r.channel_name, r.channel_group, r.a9_label,
       g.regime_code, g.valid_from, g.valid_to, g.in_core_total, g.evidence, g.definition_note,
       r.sort_order
FROM ref_channel r
JOIN ref_channel_regime g ON g.channel_code = r.channel_code;
-- One row per channel *regime*: a type-2 style dimension keyed on definition, not on time of load.

-- ---------------------------------------------------------------- fact_payments
DROP TABLE IF EXISTS fact_payments;
CREATE TABLE fact_payments AS
SELECT d.date_key,
       c.channel_key,
       s.channel_code,
       s.volume,
       ROUND(s.value_ngn_mn * 1000000.0, 2) AS value_ngn, -- published in N million (2 dp); ROUND removes float noise
       c.in_core_total,
       s.raw_file_id, s.vintage, s.source_cell
FROM stg_payments_monthly s
JOIN dim_date d    ON d.period_month = s.period_month
JOIN dim_channel c ON c.channel_code = s.channel_code
                  AND s.period_month BETWEEN c.valid_from AND c.valid_to
WHERE s.volume IS NOT NULL OR s.value_ngn_mn IS NOT NULL; -- 'n. a.' months are absent, never zero

-- ---------------------------------------------------------------- fact_fx (monthly, all windows)
DROP TABLE IF EXISTS fact_fx;
CREATE TABLE fact_fx AS
WITH ranked AS (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY period_month
                              ORDER BY CASE fx_window WHEN 'IE_NFEM' THEN 1 WHEN 'INTERBANK' THEN 2 ELSE 3 END) AS pref
    FROM stg_fx_monthly s
    WHERE usd_ngn_avg IS NOT NULL
)
SELECT d.date_key, r.fx_window, r.usd_ngn_avg, r.usd_ngn_eop,
       CASE WHEN r.pref = 1 THEN 1 ELSE 0 END AS is_primary,  -- I&E/NFEM, else Inter-Bank, else WDAS/RDAS
       r.raw_file_id, r.vintage
FROM ranked r JOIN dim_date d ON d.period_month = r.period_month;

-- ---------------------------------------------------------------- fact_fx_daily
DROP TABLE IF EXISTS fact_fx_daily;
CREATE TABLE fact_fx_daily AS
SELECT s.rate_date, d.date_key, s.usd_ngn_wavg, s.usd_ngn_close, s.usd_ngn_high, s.usd_ngn_low,
       s.usd_ngn_simple_avg, s.nfem_turnover_usd, s.interbank_turnover_usd, s.nfem_deals, s.raw_file_id
FROM stg_fx_daily s JOIN dim_date d ON d.period_month = s.period_month;

-- ---------------------------------------------------------------- fact_cpi (spliced to 2024 = 100)
-- Splice factor = old-base index / new-base index over the months both bases publish.
-- Step 1 found it constant (7.618304 for headline); a DQ check fails the build if it is not.
DROP TABLE IF EXISTS core_cpi_splice;
CREATE TABLE core_cpi_splice AS
SELECT o.cpi_series,
       AVG(o.index_value / n.index_value) AS splice_factor,
       MIN(o.index_value / n.index_value) AS min_ratio,
       MAX(o.index_value / n.index_value) AS max_ratio,
       COUNT(*)                           AS overlap_months,
       MIN(o.period_month)                AS overlap_from,
       MAX(o.period_month)                AS overlap_to
FROM stg_cpi_monthly o
JOIN stg_cpi_monthly n ON n.cpi_series = o.cpi_series AND n.period_month = o.period_month
WHERE o.base = 'NOV2009' AND n.base = 'Y2024'
GROUP BY o.cpi_series;

DROP TABLE IF EXISTS fact_cpi;
CREATE TABLE fact_cpi AS
WITH new AS (SELECT * FROM stg_cpi_monthly WHERE base = 'Y2024'),
     old AS (SELECT * FROM stg_cpi_monthly WHERE base = 'NOV2009')
SELECT d.date_key,
       x.cpi_series,
       x.cpi_index_2024,
       x.cpi_source,
       x.yoy_pct_published,
       x.raw_file_id
FROM (
    SELECT cpi_series, period_month, index_value AS cpi_index_2024, 'nbs_2024_base' AS cpi_source,
           yoy_pct_published, raw_file_id
    FROM new
    UNION ALL
    SELECT o.cpi_series, o.period_month, o.index_value / s.splice_factor, 'nbs_nov2009_base_rescaled',
           o.yoy_pct_published, o.raw_file_id
    FROM old o JOIN core_cpi_splice s ON s.cpi_series = o.cpi_series
    WHERE NOT EXISTS (SELECT 1 FROM new n WHERE n.cpi_series = o.cpi_series AND n.period_month = o.period_month)
) x
JOIN dim_date d ON d.period_month = x.period_month;
