-- =====================================================================
-- 10 Staging: typed, trimmed, one row per natural key, from the latest
-- vintage of each source. Still 1:1 with what was published; no imputation.
-- =====================================================================

-- Latest QSB vintage = the landed workbook whose catalogue entry has the newest document date.
DROP VIEW IF EXISTS stg_qsb_latest_file;
CREATE VIEW stg_qsb_latest_file AS
SELECT m.raw_file_id, m.vintage, i.document_date
FROM raw_file_manifest m
JOIN (SELECT TRIM(ref_no_raw) AS ref_no, MAX(document_date) AS document_date
      FROM land_qsb_index WHERE is_statistical_tables = 1 GROUP BY TRIM(ref_no_raw)) i
  ON i.ref_no = TRIM(m.vintage)
WHERE m.source_id = 'cbn_qsb_tables'
ORDER BY i.document_date DESC, m.raw_file_id DESC
LIMIT 1;

-- ---------------------------------------------------------------- payments (A.9)
DROP TABLE IF EXISTS stg_payments_monthly;
CREATE TABLE stg_payments_monthly AS
WITH cells AS (
    SELECT c.*, TRIM(c.header_1_raw) AS a9_label,
           CASE WHEN TRIM(c.header_2_raw) LIKE 'Vol%' THEN 'volume'
                WHEN TRIM(c.header_2_raw) LIKE 'Val%' THEN 'value_ngn_mn' END AS measure
    FROM land_qsb_cell c
    JOIN stg_qsb_latest_file f ON f.raw_file_id = c.raw_file_id
    WHERE c.table_code = 'A9' AND c.row_kind = 'period'
)
SELECT r.channel_code,
       c.period_month,
       MAX(CASE WHEN measure = 'volume'       THEN value_num END) AS volume,
       MAX(CASE WHEN measure = 'value_ngn_mn' THEN value_num END) AS value_ngn_mn,
       MAX(CASE WHEN measure = 'volume'       THEN is_na_marker END) AS volume_is_na,
       MAX(CASE WHEN measure = 'value_ngn_mn' THEN is_na_marker END) AS value_is_na,
       c.raw_file_id, c.vintage,
       c.sheet_name || '!' || MIN(c.excel_col) || MIN(c.excel_row) AS source_cell
FROM cells c
JOIN ref_channel r ON r.a9_label = c.a9_label
GROUP BY r.channel_code, c.period_month, c.raw_file_id, c.vintage, c.sheet_name;

-- ---------------------------------------------------------------- FX monthly (D.13)
DROP TABLE IF EXISTS stg_fx_monthly;
CREATE TABLE stg_fx_monthly AS
SELECT c.period_month,
       CASE TRIM(c.header_2_raw) WHEN 'I&E /NFEM' THEN 'IE_NFEM' WHEN 'Inter-Bank' THEN 'INTERBANK'
                                 WHEN 'WDAS/RDAS' THEN 'WDAS_RDAS' END AS fx_window,
       MAX(CASE WHEN TRIM(c.header_1_raw) = 'Monthly Averages' THEN c.value_num END) AS usd_ngn_avg,
       MAX(CASE WHEN TRIM(c.header_1_raw) = 'End-Period'       THEN c.value_num END) AS usd_ngn_eop,
       c.raw_file_id, c.vintage
FROM land_qsb_cell c
JOIN stg_qsb_latest_file f ON f.raw_file_id = c.raw_file_id
WHERE c.table_code = 'D13' AND c.row_kind = 'period'
GROUP BY 1, 2, c.raw_file_id, c.vintage
HAVING MAX(CASE WHEN TRIM(c.header_1_raw) IN ('Monthly Averages', 'End-Period') THEN c.value_num END) IS NOT NULL;

DROP TABLE IF EXISTS stg_fx_annual_published;
CREATE TABLE stg_fx_annual_published AS
SELECT c.summary_year AS year,
       CASE TRIM(c.header_2_raw) WHEN 'I&E /NFEM' THEN 'IE_NFEM' WHEN 'Inter-Bank' THEN 'INTERBANK'
                                 WHEN 'WDAS/RDAS' THEN 'WDAS_RDAS' END AS fx_window,
       c.value_num AS usd_ngn_avg_published
FROM land_qsb_cell c
JOIN stg_qsb_latest_file f ON f.raw_file_id = c.raw_file_id
WHERE c.table_code = 'D13' AND c.row_kind = 'summary' AND TRIM(c.header_1_raw) = 'Monthly Averages'
  AND c.value_num IS NOT NULL;

-- ---------------------------------------------------------------- FX daily (NFEM API)
-- Duplicates in the payload are identical records; keep the first (dup_rank_in_payload = 1).
DROP TABLE IF EXISTS stg_fx_daily;
CREATE TABLE stg_fx_daily AS
SELECT d.rate_date,
       substr(d.rate_date, 1, 7)                          AS period_month,
       CAST(d.weighted_avg_rate_raw AS DOUBLE PRECISION)             AS usd_ngn_wavg,
       CAST(d.closing_rate_raw AS DOUBLE PRECISION)                  AS usd_ngn_close,
       CAST(d.highest_rate_raw AS DOUBLE PRECISION)                  AS usd_ngn_high,
       CAST(d.lowest_rate_raw AS DOUBLE PRECISION)                   AS usd_ngn_low,
       CAST(d.simple_avg_rate_raw AS DOUBLE PRECISION)               AS usd_ngn_simple_avg,
       CAST(NULLIF(TRIM(d.nfem_total_turnover_raw), '') AS DOUBLE PRECISION)      AS nfem_turnover_usd,
       CAST(NULLIF(TRIM(d.interbank_total_turnover_raw), '') AS DOUBLE PRECISION) AS interbank_turnover_usd,
       CAST(NULLIF(TRIM(d.no_of_deals_raw), '') AS INTEGER)           AS nfem_deals,
       d.raw_file_id
FROM land_nfem_daily d
WHERE d.dup_rank_in_payload = 1
  AND d.raw_file_id = (SELECT MAX(raw_file_id) FROM raw_file_manifest WHERE source_id = 'cbn_nfem_daily');

-- ---------------------------------------------------------------- CPI (NBS)
-- Old base (Nov 2009 = 100) from the Dec 2024 workbook; new base (2024 = 100) from the newest release.
DROP TABLE IF EXISTS stg_cpi_monthly;
CREATE TABLE stg_cpi_monthly AS
WITH files AS (
    SELECT raw_file_id,
           CASE WHEN MAX(base_label_raw) LIKE '%2009%' THEN 'NOV2009' WHEN MAX(base_label_raw) LIKE '%2024%' THEN 'Y2024' END AS base
    FROM land_nbs_cpi_cell GROUP BY raw_file_id
), latest AS (
    SELECT base, MAX(raw_file_id) AS raw_file_id FROM files WHERE base IS NOT NULL GROUP BY base
), cells AS (
    SELECT l.base, c.*,
           CASE WHEN TRIM(c.header_1_raw) = 'All Items Index' THEN 'HEADLINE'
                WHEN TRIM(c.header_1_raw) = 'Food' THEN 'FOOD'
                WHEN TRIM(c.header_1_raw) LIKE 'All Items less Farm Produce%Energy%' THEN 'CORE'  -- % also spans the line break
           END AS cpi_series
    FROM land_nbs_cpi_cell c JOIN latest l ON l.raw_file_id = c.raw_file_id
)
SELECT base, cpi_series, period_month,
       MAX(CASE WHEN TRIM(header_2_raw) = 'Monthly'            THEN value_num END) AS index_value,
       MAX(CASE WHEN TRIM(header_2_raw) = 'Year-on change (%)'  THEN value_num END) AS yoy_pct_published,
       MAX(CASE WHEN TRIM(header_2_raw) = 'Month-on change (%)' THEN value_num END) AS mom_pct_published,
       MAX(year_source) AS year_source,
       raw_file_id
FROM cells
WHERE cpi_series IS NOT NULL
GROUP BY base, cpi_series, period_month, raw_file_id;

-- CBN's republication of the new-base CPI (QSB C.1.1b), kept only for cross-checking NBS.
DROP TABLE IF EXISTS stg_cpi_cbn_c11b;
CREATE TABLE stg_cpi_cbn_c11b AS
SELECT period_month, value_num AS index_value
FROM land_qsb_cell c JOIN stg_qsb_latest_file f ON f.raw_file_id = c.raw_file_id
WHERE table_code = 'C1.1b' AND row_kind = 'period'
  AND TRIM(header_1_raw) = 'All Items Index' AND TRIM(header_2_raw) = 'Monthly';

-- ---------------------------------------------------------------- e-Payment page (annual)
DROP TABLE IF EXISTS stg_epayment_annual;
CREATE TABLE stg_epayment_annual AS
SELECT CAST(substr(period_start, 1, 4) AS INTEGER) AS year,
       period_start, period_end,
       TRIM(channel_raw) AS epay_label,
       volume_num AS volume,
       value_num  AS value_ngn,
       is_total_row,
       raw_file_id
FROM land_epayment_annual
WHERE raw_file_id = (SELECT MAX(raw_file_id) FROM raw_file_manifest WHERE source_id = 'cbn_epayment_page');
