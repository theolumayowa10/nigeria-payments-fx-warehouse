-- =====================================================================
-- 00 Reference data: hand-curated mappings, every row a documented choice.
-- These encode the definition breaks found in the Step 1 audit.
-- =====================================================================
-- children first: ref_channel_regime references ref_channel
DROP TABLE IF EXISTS ref_channel_regime;
DROP TABLE IF EXISTS ref_channel;
CREATE TABLE ref_channel (
    channel_code   TEXT PRIMARY KEY,
    a9_label       TEXT NOT NULL,      -- trimmed Table A.9 header
    channel_name   TEXT NOT NULL,
    channel_group  TEXT NOT NULL,      -- the six groups of the business question, plus Other
    sort_order     INTEGER NOT NULL
);
INSERT INTO ref_channel VALUES
 ('CHEQUE',     'Cheque',             'Cheque',                      'Cheque', 1),
 ('ATM',        'ATM',                'ATM',                         'ATM',    2),
 ('POS',        'POS',                'Point of sale',               'POS',    3),
 ('WEB',        'WEB Pay (Internet)', 'Web / internet',              'Web',    4),
 ('MOBILE',     'Mobile Pay',         'Mobile',                      'Mobile', 5),
 ('NIP',        'NIP',                'NIBSS Instant Payment',       'NIP',    6),
 ('NEFT',       'NEFT',               'NIBSS Electronic Funds Transfer', 'Other', 7),
 ('MCASH',      'm-Cash',             'm-Cash',                      'Other',  8),
 ('EBILLSPAY',  'EBILLSPAY',          'eBillsPay',                   'Other',  9),
 ('REMITA',     'REMITA',             'Remita',                      'Other', 10),
 ('NAPS',       'ACH/NAPS/PMS',       'ACH / NAPS / PMS',            'Other', 11),
 ('CENTRALPAY', 'CENTRAL PAY',        'CentralPay',                  'Other', 12);

-- Definition regimes: a channel's numbers are only comparable within one regime.
-- valid_to is inclusive; '9999-12' = still current.
DROP TABLE IF EXISTS ref_channel_regime;
CREATE TABLE ref_channel_regime (
    channel_code     TEXT NOT NULL REFERENCES ref_channel(channel_code),
    regime_code      TEXT NOT NULL,
    valid_from       TEXT NOT NULL,
    valid_to         TEXT NOT NULL,
    in_core_total    INTEGER NOT NULL, -- counted in the like-for-like channel-mix total
    evidence         TEXT NOT NULL,    -- 'cbn_footnote' | 'reconciled' | 'inferred' | 'unverified'
    definition_note  TEXT NOT NULL,
    PRIMARY KEY (channel_code, valid_from)
);
INSERT INTO ref_channel_regime VALUES
 ('CHEQUE','CHEQUE_EXCL_INTRA','2003-01','2019-12',0,'cbn_footnote','Before 2020: inter-bank only.'),
 ('CHEQUE','CHEQUE_INCL_INTRA','2020-01','9999-12',1,'cbn_footnote','From 2020 includes intra-bank (A.9 footnote).'),
 ('ATM','ATM_EXCL_INTRA','2009-01','2019-12',0,'cbn_footnote','Before 2020: inter-bank only.'),
 ('ATM','ATM_INCL_INTRA','2020-01','9999-12',1,'cbn_footnote','From 2020 includes intra-bank (A.9 footnote).'),
 ('POS','POS_EXCL_INTRA','2009-01','2019-12',0,'cbn_footnote','Before 2020: inter-bank only.'),
 ('POS','POS_INCL_INTRA','2020-01','9999-12',1,'cbn_footnote','From 2020 includes intra-bank (A.9 footnote).'),
 ('WEB','WEB_ONLY','2009-01','2019-12',0,'reconciled','Web/internet payments excluding NIP (2019: 103m txns vs NIP 1.15bn).'),
 ('WEB','WEB_INCL_NIP_INTRA','2020-01','9999-12',1,'inferred','From 2020 Web jumps ~30x as NIP goes n.a.: NIP transfers appear to be reported under Web. Inferred from the numbers, not stated by CBN.'),
 ('MOBILE','MOBILE_PAY_UNVERIFIED','2009-01','2018-12',0,'unverified','Labelled Mobile Pay; definition before 2019 not verifiable from public sources.'),
 ('MOBILE','MOBILE_MONEY','2019-01','2020-12',0,'reconciled','Equals the mobile money (MMO) row of the e-payment page in 2019 and 2020.'),
 ('MOBILE','MOBILE_APP_BANK','2021-01','9999-12',1,'reconciled','Equals "Mobile App transfers (not mobile money)" on the e-payment page from 2021.'),
 ('NIP','NIP_STANDALONE','2012-01','2020-04',0,'reconciled','Reported separately until Apr 2020.'),
 ('NIP','NIP_RETURNED_OVERLAP_UNKNOWN','2025-01','9999-12',0,'inferred','Reported again from Jan 2025 while Web did not fall; overlap with Web undocumented, so excluded from totals.'),
 ('NEFT','NEFT_PRE_MERGE','2012-01','2018-09',0,'cbn_footnote','From Oct 2018 NEFT data is folded into NAPS (A.9 footnote).'),
 ('NEFT','NEFT_2021_ON','2021-01','9999-12',0,'reconciled','Matches NEFT TRANSFERS on the e-payment page. Not one of the six channels in the business question, and the series ends Jun 2025, so kept out of the like-for-like total.'),
 ('MCASH','LEGACY','2009-01','9999-12',0,'unverified','Small legacy channel, discontinued Apr 2020.'),
 ('EBILLSPAY','LEGACY','2009-01','9999-12',0,'unverified','Discontinued Apr 2020.'),
 ('REMITA','LEGACY','2009-01','9999-12',0,'unverified','Discontinued Dec 2019.'),
 ('NAPS','LEGACY','2009-01','9999-12',0,'cbn_footnote','Includes NEFT Oct 2018 to Dec 2019; discontinued Dec 2019.'),
 ('CENTRALPAY','LEGACY','2009-01','9999-12',0,'unverified','Discontinued Apr 2020.');

-- How e-payment page rows line up with A.9 channels, for reconciliation.
DROP TABLE IF EXISTS ref_epayment_channel_map;
CREATE TABLE ref_epayment_channel_map (
    year_from       INTEGER NOT NULL,
    year_to         INTEGER NOT NULL,
    epay_label_like TEXT NOT NULL,     -- matched case-insensitively against the trimmed label
    channel_code    TEXT NOT NULL
);
INSERT INTO ref_epayment_channel_map VALUES
 (2018,2024,'cheques','CHEQUE'),
 (2018,2019,'atm','ATM'),          (2020,2024,'atm transactions','ATM'),
 (2018,2019,'pos','POS'),          (2020,2024,'pos transactions','POS'),
 (2018,2018,'web','WEB'),          (2019,2019,'internet (web)','WEB'),
 (2020,2020,'online transactions','WEB'), (2021,2021,'online transfers','WEB'),
 (2022,2024,'internet (web) transfers','WEB'),
 (2018,2018,'mmo','MOBILE'),       (2019,2019,'mobile money','MOBILE'), (2020,2020,'mmos','MOBILE'),
 (2021,2024,'mobile app transfers%','MOBILE'),
 (2018,2019,'nip','NIP'),
 (2021,2024,'neft transfers','NEFT'),
 (2018,2019,'remita','REMITA'),    (2018,2019,'ebillspay','EBILLSPAY'),
 (2018,2019,'m-cash','MCASH'),     (2018,2019,'centralpay','CENTRALPAY'), (2019,2019,'central pay','CENTRALPAY'),
 (2019,2019,'ach/naps/pms','NAPS');
