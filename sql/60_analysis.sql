-- =====================================================================
-- 60 Analysis views (Step 4). Read-only views over the marts, so they
-- always reflect the latest build and can be read straight into Power BI.
--
-- Conventions used in every view:
--  * YoY compares a month with the same month a year earlier, and only
--    inside the same channel definition (channel_code + regime_code). LAG(…,12) is used
--    with a guard that the lagged row really is date_key - 100, so a gap
--    in the data can never turn into a wrong comparison.
--  * Rolling windows use RANGE over a month index (year*12+month), not
--    ROWS, and are only reported when the window is complete
--    (3 of 3 or 12 of 12 months), otherwise NULL.
--  * Real values are in average-2024 naira (headline CPI, 2024=100);
--    USD values are each month's naira value / that month's average
--    primary rate (I&E/NFEM from 2017-04). Annual figures are sums of the
--    monthly converted values, never annual nominal / annual average rate.
--  * Shares are shares of the like-for-like core total (in_core_total=1),
--    so they add up to 100% every month.
-- =====================================================================

-- ---------------------------------------------------------------------
-- A1. Channel x month: share, YoY and rolling averages, all three bases
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_channel_monthly;
CREATE VIEW an_channel_monthly AS
WITH base AS (
    SELECT m.*,
           m.year * 12 + CAST(substr(m.period_month, 6, 2) AS INTEGER) AS month_index
    FROM mart_payments_monthly m
),
win AS (
    SELECT b.*,
           -- channel share of the like-for-like total in the same month
           CASE WHEN in_core_total = 1 THEN volume * 1.0
                / NULLIF(SUM(volume)    FILTER (WHERE in_core_total = 1) OVER (PARTITION BY date_key), 0) END AS share_volume,
           CASE WHEN in_core_total = 1 THEN value_ngn
                / NULLIF(SUM(value_ngn) FILTER (WHERE in_core_total = 1) OVER (PARTITION BY date_key), 0) END AS share_value,
           -- same month last year, same definition
           LAG(date_key, 12)            OVER w AS ly_date_key,
           LAG(volume, 12)              OVER w AS ly_volume,
           LAG(value_ngn, 12)           OVER w AS ly_value_ngn,
           LAG(value_ngn_real_2024, 12) OVER w AS ly_value_real,
           LAG(value_usd, 12)           OVER w AS ly_value_usd,
           -- rolling windows over calendar months
           COUNT(*)                 OVER r3  AS n_3m,
           AVG(volume)              OVER r3  AS vol_3m_avg,
           AVG(value_ngn_real_2024) OVER r3  AS real_3m_avg,
           COUNT(*)                 OVER r12 AS n_12m,
           SUM(volume)              OVER r12 AS vol_12m_sum,
           SUM(value_ngn)           OVER r12 AS value_12m_sum,
           SUM(value_ngn_real_2024) OVER r12 AS real_12m_sum,
           SUM(value_usd)           OVER r12 AS usd_12m_sum
    FROM base b
    WINDOW w   AS (PARTITION BY channel_code, regime_code ORDER BY date_key),
           r3  AS (PARTITION BY channel_code, regime_code ORDER BY month_index RANGE BETWEEN 2 PRECEDING AND CURRENT ROW),
           r12 AS (PARTITION BY channel_code, regime_code ORDER BY month_index RANGE BETWEEN 11 PRECEDING AND CURRENT ROW)
)
SELECT date_key, period_month, year, quarter, month_index, is_core_window,
       channel_code, channel_name, channel_group, regime_code, in_core_total,
       volume, value_ngn, value_ngn_real_2024, value_usd, avg_ticket_ngn,
       CASE WHEN volume > 0 THEN value_ngn_real_2024 / NULLIF(volume, 0) END AS avg_ticket_real_2024,
       share_volume, share_value,
       CASE WHEN ly_date_key = date_key - 100 THEN volume * 1.0 / NULLIF(ly_volume, 0) - 1 END              AS yoy_volume,
       CASE WHEN ly_date_key = date_key - 100 THEN value_ngn / NULLIF(ly_value_ngn, 0) - 1 END              AS yoy_value_nominal,
       CASE WHEN ly_date_key = date_key - 100 THEN value_ngn_real_2024 / NULLIF(ly_value_real, 0) - 1 END   AS yoy_value_real,
       CASE WHEN ly_date_key = date_key - 100 THEN value_usd / NULLIF(ly_value_usd, 0) - 1 END              AS yoy_value_usd,
       CASE WHEN n_3m  = 3  THEN vol_3m_avg  END AS volume_3m_avg,
       CASE WHEN n_3m  = 3  THEN real_3m_avg END AS value_real_3m_avg,
       CASE WHEN n_12m = 12 THEN vol_12m_sum   END AS volume_12m_sum,
       CASE WHEN n_12m = 12 THEN value_12m_sum END AS value_nominal_12m_sum,
       CASE WHEN n_12m = 12 THEN real_12m_sum  END AS value_real_12m_sum,
       CASE WHEN n_12m = 12 THEN usd_12m_sum   END AS value_usd_12m_sum
FROM win;

-- ---------------------------------------------------------------------
-- A2. Like-for-like core total x month: YoY, rolling 12m, index Jan 2021=100
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_core_total_monthly;
CREATE VIEW an_core_total_monthly AS
WITH t AS (
    SELECT c.*, d.year * 12 + d.month AS month_index,
           cpi.cpi_index_2024, fx.usd_ngn_avg
    FROM mart_payments_core_total c
    JOIN dim_date d USING (date_key)
    LEFT JOIN fact_cpi cpi ON cpi.date_key = c.date_key AND cpi.cpi_series = 'HEADLINE'
    LEFT JOIN fact_fx  fx  ON fx.date_key  = c.date_key AND fx.is_primary = 1
    WHERE c.channels_reported = 5          -- all five like-for-like channels present
),
w AS (
    SELECT t.*,
           LAG(date_key, 12)            OVER o AS ly_date_key,
           LAG(volume, 12)              OVER o AS ly_volume,
           LAG(value_ngn, 12)           OVER o AS ly_value_ngn,
           LAG(value_ngn_real_2024, 12) OVER o AS ly_value_real,
           LAG(value_usd, 12)           OVER o AS ly_value_usd,
           LAG(cpi_index_2024, 12)      OVER o AS ly_cpi,
           LAG(usd_ngn_avg, 12)         OVER o AS ly_fx,
           COUNT(*)                 OVER r12 AS n_12m,
           SUM(volume)              OVER r12 AS vol_12m,
           SUM(value_ngn)           OVER r12 AS nom_12m,
           SUM(value_ngn_real_2024) OVER r12 AS real_12m,
           SUM(value_usd)           OVER r12 AS usd_12m,
           FIRST_VALUE(volume)              OVER o AS vol_first,
           FIRST_VALUE(value_ngn)           OVER o AS nom_first,
           FIRST_VALUE(value_ngn_real_2024) OVER o AS real_first,
           FIRST_VALUE(value_usd)           OVER o AS usd_first
    FROM t
    WINDOW o   AS (ORDER BY date_key),
           r12 AS (ORDER BY month_index RANGE BETWEEN 11 PRECEDING AND CURRENT ROW)
)
SELECT date_key, period_month, year, channels,
       volume, value_ngn, value_ngn_real_2024, value_usd,
       value_ngn / NULLIF(volume, 0)           AS avg_ticket_ngn,
       value_ngn_real_2024 / NULLIF(volume, 0) AS avg_ticket_real_2024,
       value_usd / NULLIF(volume, 0)           AS avg_ticket_usd,
       cpi_index_2024, usd_ngn_avg,
       CASE WHEN ly_date_key = date_key - 100 THEN volume * 1.0 / NULLIF(ly_volume, 0) - 1 END            AS yoy_volume,
       CASE WHEN ly_date_key = date_key - 100 THEN value_ngn / NULLIF(ly_value_ngn, 0) - 1 END            AS yoy_value_nominal,
       CASE WHEN ly_date_key = date_key - 100 THEN value_ngn_real_2024 / NULLIF(ly_value_real, 0) - 1 END AS yoy_value_real,
       CASE WHEN ly_date_key = date_key - 100 THEN value_usd / NULLIF(ly_value_usd, 0) - 1 END            AS yoy_value_usd,
       CASE WHEN ly_date_key = date_key - 100 THEN cpi_index_2024 / NULLIF(ly_cpi, 0) - 1 END             AS yoy_cpi_inflation,
       CASE WHEN ly_date_key = date_key - 100 THEN usd_ngn_avg / NULLIF(ly_fx, 0) - 1 END                 AS yoy_naira_per_usd,
       CASE WHEN n_12m = 12 THEN vol_12m  END AS volume_12m_sum,
       CASE WHEN n_12m = 12 THEN nom_12m  END AS value_nominal_12m_sum,
       CASE WHEN n_12m = 12 THEN real_12m END AS value_real_12m_sum,
       CASE WHEN n_12m = 12 THEN usd_12m  END AS value_usd_12m_sum,
       100.0 * volume / NULLIF(vol_first, 0)               AS idx_volume,
       100.0 * value_ngn / NULLIF(nom_first, 0)            AS idx_value_nominal,
       100.0 * value_ngn_real_2024 / NULLIF(real_first, 0) AS idx_value_real,
       100.0 * value_usd / NULLIF(usd_first, 0)            AS idx_value_usd
FROM w;

-- ---------------------------------------------------------------------
-- A3. Channel x calendar year (full years only flagged), with YoY, share
--     change in percentage points and rank
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_channel_annual;
CREATE VIEW an_channel_annual AS
WITH y AS (
    SELECT year, channel_code, channel_name, regime_code,
           COUNT(*) AS months,
           SUM(volume) AS volume, SUM(value_ngn) AS value_ngn,
           SUM(value_ngn_real_2024) AS value_ngn_real_2024, SUM(value_usd) AS value_usd
    FROM mart_payments_monthly
    WHERE in_core_total = 1 AND is_core_window = 1
    GROUP BY year, channel_code, channel_name, regime_code
),
s AS (
    SELECT y.*,
           CASE WHEN months = 12 THEN 1 ELSE 0 END AS is_full_year,
           volume * 1.0 / NULLIF(SUM(volume) OVER (PARTITION BY year), 0)  AS share_volume,
           value_ngn / NULLIF(SUM(value_ngn) OVER (PARTITION BY year), 0)  AS share_value
    FROM y
)
SELECT year, months, is_full_year, channel_code, channel_name, regime_code,
       volume, value_ngn, value_ngn_real_2024, value_usd,
       share_volume, share_value,
       RANK() OVER (PARTITION BY year ORDER BY value_ngn DESC) AS rank_by_value,
       RANK() OVER (PARTITION BY year ORDER BY volume DESC)    AS rank_by_volume,
       -- YoY only between two full years of the same definition
       CASE WHEN is_full_year = 1 AND LAG(is_full_year) OVER p = 1 AND LAG(year) OVER p = year - 1
            THEN volume * 1.0 / NULLIF(LAG(volume) OVER p, 0) - 1 END                         AS yoy_volume,
       CASE WHEN is_full_year = 1 AND LAG(is_full_year) OVER p = 1 AND LAG(year) OVER p = year - 1
            THEN value_ngn / NULLIF(LAG(value_ngn) OVER p, 0) - 1 END                         AS yoy_value_nominal,
       CASE WHEN is_full_year = 1 AND LAG(is_full_year) OVER p = 1 AND LAG(year) OVER p = year - 1
            THEN value_ngn_real_2024 / NULLIF(LAG(value_ngn_real_2024) OVER p, 0) - 1 END     AS yoy_value_real,
       CASE WHEN is_full_year = 1 AND LAG(is_full_year) OVER p = 1 AND LAG(year) OVER p = year - 1
            THEN value_usd / NULLIF(LAG(value_usd) OVER p, 0) - 1 END                         AS yoy_value_usd,
       CASE WHEN LAG(year) OVER p = year - 1
            THEN 100 * (share_value - LAG(share_value) OVER p) END                 AS share_value_change_pp,
       CASE WHEN LAG(year) OVER p = year - 1
            THEN 100 * (share_volume - LAG(share_volume) OVER p) END               AS share_volume_change_pp
FROM s
WINDOW p AS (PARTITION BY channel_code, regime_code ORDER BY year);

-- ---------------------------------------------------------------------
-- A4. Core total x calendar year: nominal vs real vs USD growth, with the
--     inflation and FX rates over the same months (input to Step 5)
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_core_total_annual;
CREATE VIEW an_core_total_annual AS
WITH y AS (
    SELECT year, COUNT(*) AS months,
           SUM(volume) AS volume, SUM(value_ngn) AS value_ngn,
           SUM(value_ngn_real_2024) AS value_ngn_real_2024, SUM(value_usd) AS value_usd,
           AVG(cpi_index_2024) AS cpi_avg, AVG(usd_ngn_avg) AS fx_avg
    FROM an_core_total_monthly
    GROUP BY year
)
SELECT year, months, CASE WHEN months = 12 THEN 1 ELSE 0 END AS is_full_year,
       volume, value_ngn, value_ngn_real_2024, value_usd,
       value_ngn / NULLIF(volume, 0) AS avg_ticket_ngn,
       value_ngn_real_2024 / NULLIF(volume, 0) AS avg_ticket_real_2024,
       value_ngn / NULLIF(value_ngn_real_2024, 0) * 100 AS implied_deflator,   -- value-weighted CPI actually applied
       value_ngn / NULLIF(value_usd, 0)                 AS implied_fx,         -- value-weighted naira per USD applied
       cpi_avg, fx_avg,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12 THEN volume * 1.0 / NULLIF(LAG(volume) OVER o, 0) - 1 END AS yoy_volume,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12 THEN value_ngn / NULLIF(LAG(value_ngn) OVER o, 0) - 1 END AS yoy_value_nominal,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12
            THEN value_ngn_real_2024 / NULLIF(LAG(value_ngn_real_2024) OVER o, 0) - 1 END AS yoy_value_real,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12 THEN value_usd / NULLIF(LAG(value_usd) OVER o, 0) - 1 END AS yoy_value_usd,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12 THEN cpi_avg / NULLIF(LAG(cpi_avg) OVER o, 0) - 1 END     AS yoy_cpi_avg,
       CASE WHEN months = 12 AND LAG(months) OVER o = 12 THEN fx_avg / NULLIF(LAG(fx_avg) OVER o, 0) - 1 END       AS yoy_fx_avg
FROM y
WINDOW o AS (ORDER BY year);

-- ---------------------------------------------------------------------
-- A5. Channel mix shift: first full year of the window vs last full year
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_channel_mix_shift;
CREATE VIEW an_channel_mix_shift AS
WITH bounds AS (
    SELECT MIN(year) AS y0, MAX(year) AS y1 FROM an_channel_annual WHERE is_full_year = 1
),
a AS (SELECT c.* FROM an_channel_annual c, bounds b WHERE c.year = b.y0),
z AS (SELECT c.* FROM an_channel_annual c, bounds b WHERE c.year = b.y1)
SELECT a.year AS year_from, z.year AS year_to, a.channel_code, a.channel_name,
       a.share_volume AS share_volume_from, z.share_volume AS share_volume_to,
       100 * (z.share_volume - a.share_volume) AS share_volume_change_pp,
       a.share_value  AS share_value_from,  z.share_value  AS share_value_to,
       100 * (z.share_value - a.share_value)   AS share_value_change_pp,
       -- compound annual growth rate over the span
       POWER(z.volume * 1.0 / NULLIF(a.volume, 0), 1.0 / NULLIF(z.year - a.year, 0)) - 1                   AS cagr_volume,
       POWER(z.value_ngn / NULLIF(a.value_ngn, 0), 1.0 / NULLIF(z.year - a.year, 0)) - 1                   AS cagr_value_nominal,
       POWER(z.value_ngn_real_2024 / NULLIF(a.value_ngn_real_2024, 0), 1.0 / NULLIF(z.year - a.year, 0)) - 1 AS cagr_value_real,
       POWER(z.value_usd / NULLIF(a.value_usd, 0), 1.0 / NULLIF(z.year - a.year, 0)) - 1                   AS cagr_value_usd
FROM a JOIN z ON z.channel_code = a.channel_code AND z.regime_code = a.regime_code;

-- ---------------------------------------------------------------------
-- A6. Real-value and USD-value views in one long table: one row per
--     channel x month x value basis, so a report can switch basis with a
--     single slicer instead of three copies of every measure.
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_value_by_basis;
CREATE VIEW an_value_by_basis AS
SELECT date_key, period_month, year, channel_code, regime_code, in_core_total, is_core_window,
       'nominal_ngn' AS value_basis, value_ngn AS value, yoy_value_nominal AS yoy, share_value AS share
FROM an_channel_monthly
UNION ALL
SELECT date_key, period_month, year, channel_code, regime_code, in_core_total, is_core_window,
       'real_ngn_2024', value_ngn_real_2024, yoy_value_real, share_value
FROM an_channel_monthly
UNION ALL
SELECT date_key, period_month, year, channel_code, regime_code, in_core_total, is_core_window,
       'usd', value_usd, yoy_value_usd, share_value
FROM an_channel_monthly;

-- Convenience: the two named views the brief asks for, as filters of A6.
DROP VIEW IF EXISTS an_payments_real_2024;
CREATE VIEW an_payments_real_2024 AS
SELECT date_key, period_month, year, channel_code, regime_code, in_core_total, is_core_window,
       value AS value_ngn_real_2024, yoy AS yoy_value_real
FROM an_value_by_basis WHERE value_basis = 'real_ngn_2024';

DROP VIEW IF EXISTS an_payments_usd;
CREATE VIEW an_payments_usd AS
SELECT date_key, period_month, year, channel_code, regime_code, in_core_total, is_core_window,
       value AS value_usd, yoy AS yoy_value_usd
FROM an_value_by_basis WHERE value_basis = 'usd';

-- ---------------------------------------------------------------------
-- A7. FX context: monthly naira per USD, MoM and YoY depreciation, 3m avg
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS an_fx_monthly;
CREATE VIEW an_fx_monthly AS
WITH f AS (
    SELECT d.date_key, d.period_month, d.year, d.year * 12 + d.month AS month_index, d.fx_regime,
           fx.fx_window, fx.usd_ngn_avg, fx.usd_ngn_eop
    FROM fact_fx fx JOIN dim_date d USING (date_key)
    WHERE fx.is_primary = 1
)
SELECT date_key, period_month, year, fx_regime, fx_window, usd_ngn_avg, usd_ngn_eop,
       CASE WHEN LAG(month_index) OVER o = month_index - 1
            THEN usd_ngn_avg / NULLIF(LAG(usd_ngn_avg) OVER o, 0) - 1 END       AS mom_naira_per_usd,
       CASE WHEN LAG(month_index, 12) OVER o = month_index - 12
            THEN usd_ngn_avg / NULLIF(LAG(usd_ngn_avg, 12) OVER o, 0) - 1 END   AS yoy_naira_per_usd,
       CASE WHEN COUNT(*) OVER r3 = 3 THEN AVG(usd_ngn_avg) OVER r3 END AS usd_ngn_3m_avg
FROM f
WINDOW o  AS (ORDER BY month_index),
       r3 AS (ORDER BY month_index RANGE BETWEEN 2 PRECEDING AND CURRENT ROW);
