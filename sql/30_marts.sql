-- =====================================================================
-- 30 Marts: analysis-ready, one row per channel-month, with nominal,
-- real (2024 naira) and USD values side by side. Step 4 builds the
-- YoY / rolling / share views on top of this.
-- =====================================================================
DROP TABLE IF EXISTS mart_payments_monthly;
CREATE TABLE mart_payments_monthly AS
SELECT d.date_key, d.period_month, d.year, d.quarter, d.is_core_window, d.fx_regime,
       c.channel_code, c.channel_name, c.channel_group, c.regime_code, c.in_core_total, c.evidence,
       f.volume,
       f.value_ngn,
       cpi.cpi_index_2024,
       cpi.cpi_source,
       f.value_ngn * 100.0 / NULLIF(cpi.cpi_index_2024, 0) AS value_ngn_real_2024,  -- in average-2024 naira
       fx.usd_ngn_avg,
       fx.fx_window,
       f.value_ngn / NULLIF(fx.usd_ngn_avg, 0)          AS value_usd,              -- at the month's average primary rate
       CASE WHEN f.volume > 0 THEN f.value_ngn / NULLIF(f.volume, 0) END AS avg_ticket_ngn,
       f.source_cell, f.vintage
FROM fact_payments f
JOIN dim_date d    ON d.date_key = f.date_key
JOIN dim_channel c ON c.channel_key = f.channel_key
LEFT JOIN fact_cpi cpi ON cpi.date_key = f.date_key AND cpi.cpi_series = 'HEADLINE'
LEFT JOIN fact_fx fx   ON fx.date_key = f.date_key AND fx.is_primary = 1;

-- Like-for-like totals: only channel regimes flagged in_core_total, only inside the core window.
DROP VIEW IF EXISTS mart_payments_core_total;
CREATE VIEW mart_payments_core_total AS
SELECT date_key, period_month, year,
       SUM(volume) AS volume, SUM(value_ngn) AS value_ngn,
       SUM(value_ngn_real_2024) AS value_ngn_real_2024, SUM(value_usd) AS value_usd,
       COUNT(*) AS channels_reported,
       GROUP_CONCAT(channel_code, ',') AS channels
FROM (SELECT * FROM mart_payments_monthly
      WHERE in_core_total = 1 AND is_core_window = 1
      ORDER BY date_key, channel_code) o  -- ordered input keeps the channel list stable on both engines
GROUP BY date_key, period_month, year;
