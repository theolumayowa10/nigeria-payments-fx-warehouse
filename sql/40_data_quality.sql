-- =====================================================================
-- 40 Data quality checks. Each check writes one row to dq_result.
-- severity 'error' fails the build; 'warn' is reported for review;
-- 'info' documents a known, expected condition.
-- =====================================================================
DROP TABLE IF EXISTS dq_result;
CREATE TABLE dq_result (
    check_id   TEXT PRIMARY KEY,
    layer      TEXT NOT NULL,
    severity   TEXT NOT NULL,
    status     TEXT NOT NULL,      -- pass | fail
    observed   TEXT,
    expected   TEXT,
    detail     TEXT
);

-- ---- keys and grain
INSERT INTO dq_result
SELECT 'fact_payments_unique_grain', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'duplicate (date_key, channel_code) rows'
FROM (SELECT COUNT(*) n FROM (SELECT date_key, channel_code FROM fact_payments GROUP BY 1,2 HAVING COUNT(*) > 1));

INSERT INTO dq_result
SELECT 'fact_payments_regime_coverage', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0',
       'staged channel-months with a value that fall in no definition regime (would be silently dropped)'
FROM (SELECT COUNT(*) n FROM stg_payments_monthly s
      WHERE (s.volume IS NOT NULL OR s.value_ngn_mn IS NOT NULL)
        AND NOT EXISTS (SELECT 1 FROM ref_channel_regime g WHERE g.channel_code = s.channel_code
                        AND s.period_month BETWEEN g.valid_from AND g.valid_to));

INSERT INTO dq_result
SELECT 'fact_fx_one_primary_per_month', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'months with more or fewer than one primary rate'
FROM (SELECT COUNT(*) n FROM (SELECT date_key FROM fact_fx GROUP BY 1 HAVING SUM(is_primary) <> 1));

INSERT INTO dq_result
SELECT 'fact_fx_daily_unique_date', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'duplicate NFEM dates after de-duplication'
FROM (SELECT COUNT(*) n FROM (SELECT rate_date FROM fact_fx_daily GROUP BY 1 HAVING COUNT(*) > 1));

INSERT INTO dq_result
SELECT 'nfem_payload_duplicates_removed', 'staging', 'info', 'pass', n, 'documented (6 at audit)',
       'identical duplicate records dropped from the NFEM payload'
FROM (SELECT COUNT(*) n FROM land_nfem_daily WHERE dup_rank_in_payload > 1
      AND raw_file_id = (SELECT MAX(raw_file_id) FROM raw_file_manifest WHERE source_id='cbn_nfem_daily'));

-- ---- validity
INSERT INTO dq_result
SELECT 'payments_non_negative', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'negative volume or value'
FROM (SELECT COUNT(*) n FROM fact_payments WHERE volume < 0 OR value_ngn < 0);

INSERT INTO dq_result
SELECT 'payments_value_without_volume', 'core', 'warn',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'channel-months with only one of volume/value published'
FROM (SELECT COUNT(*) n FROM fact_payments WHERE (volume IS NULL) <> (value_ngn IS NULL));

INSERT INTO dq_result
SELECT 'fx_daily_wavg_within_high_low', 'core', 'warn',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0',
       'publisher inconsistency, kept as published: weighted average outside [low, high] on ' || COALESCE(days, '')
FROM (SELECT COUNT(*) n, GROUP_CONCAT(rate_date || printf(' (wavg %.2f, low %.2f, high %.2f)', usd_ngn_wavg, usd_ngn_low, usd_ngn_high), ', ') days
      FROM fact_fx_daily WHERE usd_ngn_wavg < usd_ngn_low - 0.0001 OR usd_ngn_wavg > usd_ngn_high + 0.0001);

INSERT INTO dq_result
SELECT 'fx_monthly_jump_over_20pct', 'core', 'warn',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, 'review',
       'primary-rate months moving >20% vs prior month: ' || COALESCE(months, '')
FROM (SELECT COUNT(*) n, GROUP_CONCAT(period_month || ' (' || printf('%+.0f%%', chg) || ')', ', ') months
      FROM (SELECT d.period_month,
                   100.0 * (f.usd_ngn_avg / LAG(f.usd_ngn_avg) OVER (ORDER BY f.date_key) - 1) AS chg
            FROM fact_fx f JOIN dim_date d USING (date_key) WHERE f.is_primary = 1)
      WHERE ABS(chg) > 20);

-- ---- completeness inside the core window
INSERT INTO dq_result
SELECT 'core_window_channels_complete', 'mart', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0',
       'core-window months missing any of the 5 like-for-like channels: ' || COALESCE(months, '')
FROM (SELECT COUNT(*) n, GROUP_CONCAT(period_month, ', ') months
      FROM (SELECT d.period_month,
                   (SELECT COUNT(*) FROM mart_payments_monthly m
                    WHERE m.date_key = d.date_key AND m.in_core_total = 1
                      AND m.volume IS NOT NULL AND m.value_ngn IS NOT NULL) AS k
            FROM dim_date d WHERE d.is_core_window = 1)
      WHERE k <> 5);

INSERT INTO dq_result
SELECT 'mart_core_has_cpi_and_fx', 'mart', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'core-window rows without CPI or FX for deflation'
FROM (SELECT COUNT(*) n FROM mart_payments_monthly
      WHERE is_core_window = 1 AND (cpi_index_2024 IS NULL OR usd_ngn_avg IS NULL));

INSERT INTO dq_result
SELECT 'payments_na_cells_in_staging', 'staging', 'info', 'pass', n, 'documented',
       'published n.a. cells kept as missing (never zero-filled or imputed)'
FROM (SELECT COUNT(*) n FROM stg_payments_monthly WHERE volume IS NULL AND value_ngn_mn IS NULL);

-- ---- CPI splice and consistency
INSERT INTO dq_result
SELECT 'cpi_splice_ratio_constant_' || lower(cpi_series), 'core', 'error',
       CASE WHEN (max_ratio - min_ratio) / splice_factor < 1e-6 AND overlap_months >= 12 THEN 'pass' ELSE 'fail' END,
       printf('factor %.6f over %d months, spread %.2e', splice_factor, overlap_months, max_ratio - min_ratio),
       'constant ratio over >=12 overlap months',
       'old base / new base must be a pure rescale for the splice to be valid'
FROM core_cpi_splice;

INSERT INTO dq_result
SELECT 'cpi_headline_continuous_2003_on', 'core', 'error',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0', 'months since 2003-01 without a headline CPI'
FROM (SELECT COUNT(*) n FROM dim_date d
      WHERE d.period_month <= (SELECT MAX(dd.period_month) FROM fact_cpi c JOIN dim_date dd USING (date_key))
        AND NOT EXISTS (SELECT 1 FROM fact_cpi c WHERE c.date_key = d.date_key AND c.cpi_series = 'HEADLINE'));

INSERT INTO dq_result
SELECT 'cpi_recomputed_yoy_matches_published', 'core', 'warn',
       CASE WHEN n = 0 THEN 'pass' ELSE 'fail' END, n, '0',
       'months where YoY recomputed from the spliced index differs from NBS published YoY by >0.05pp: '
       || COALESCE(months, '')
FROM (SELECT COUNT(*) n, GROUP_CONCAT(period_month || printf(' (%.2f vs %.2f)', calc, yoy_pct_published), ', ') months
      FROM (SELECT d.period_month, c.yoy_pct_published,
                   100.0 * (c.cpi_index_2024 / LAG(c.cpi_index_2024, 12) OVER (ORDER BY c.date_key) - 1) AS calc
            FROM fact_cpi c JOIN dim_date d USING (date_key) WHERE c.cpi_series = 'HEADLINE')
      WHERE calc IS NOT NULL AND yoy_pct_published IS NOT NULL AND ABS(calc - yoy_pct_published) > 0.05);
