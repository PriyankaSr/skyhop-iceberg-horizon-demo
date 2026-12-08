-- =====================================================================
-- SkyHop Air · PERSONA WORKBOOK · ARJUN, Data Scientist
-- "I need data for my demand forecast, in MY tool (Python), not Snowflake."
--
-- Monday's problem: he exported raw bookings to his laptop; passports leaked.
-- Arjun's job:  read what he needs from the ONE copy, from his own tool ·
--               write his forecast back · never get personal data.
-- Demo:       moment 2. His work runs in a TERMINAL (engine/ml_job.py);
--             this worksheet sets up, checks and explains it from Snowflake's side.
-- =====================================================================

-- #####################################################################
-- WHAT ARJUN NEEDS TO ACCESS SNOWFLAKE ICEBERG TABLES FROM AN OUTSIDE ENGINE
-- (checklist: every item is already done by ../sql/00_setup.sql and prep.py)
--
--  SNOWFLAKE SIDE
--  [1] Tables must be ICEBERG (open format), not native Snowflake tables.
--      -> database default DEFAULT_METADATA_WRITE_FORMAT = ICEBERG (Maya).
--  [2] Snowflake must be the catalog: CATALOG = 'SNOWFLAKE'
--      -> Horizon then serves them through its Iceberg REST (IRC) endpoint.
--  [3] A ROLE for Arjun with:
--        USAGE on database + schemas           (so he can see them)
--        SELECT on the ICEBERG / DYNAMIC tables (TABLE grants don't cover them!)
--        CREATE ICEBERG TABLE on schema ML      (so he can write results)
--  [4] A SERVICE USER for his tool (TYPE = SERVICE, no password) granted that role.
--  [5] KEY-PAIR auth: his public key set on the service user
--        ALTER USER SKYHOP_ENGINE_SVC SET RSA_PUBLIC_KEY = '...';
--      (key-pair service users don't need a network-policy change for IRC;
--       a PAT works too, but then a network policy is required)
--  [6] Tables he reads directly must have NO masking / row policies.
--      Policy-protected tables -> Horizon REFUSES the raw files (by design).
--      -> that's why Maya built ROUTE_DAILY_DEMAND (PII-free) for him.
--      (Masked rows inside Spark need the Snowflake Spark connector (GA)
--       or the Iceberg Scan Plan API (preview): not used in this demo.)
--  [7] Iceberg VERSION his engine supports: PyIceberg 0.10 can't read v3
--      VARIANT or write v3 -> BOOKINGS has no VARIANT; his output table is v2.
--
--  ARJUN'S LAPTOP SIDE
--  [8] Private key file: skyhop_demo/keys/skyhop_engine_key.p8 (never share).
--  [9] Python env with an Iceberg client: skyhop_demo/.venv (PyIceberg).
--  [10] Connection settings (engine/horizon.py):
--        uri       = https://<org>-<account>.snowflakecomputing.com/polaris/api/catalog
--        warehouse = SKYHOP_DEVDAYS            (Iceberg "warehouse" = Snowflake database)
--        auth      = key-pair JWT -> POST /v1/oauth/tokens
--                    scope = session:role:SKYHOP_ML_ENGINE
--        header    = X-Iceberg-Access-Delegation: vended-credentials
--                    (Horizon hands out short-lived storage credentials per table)
--      Spark/Trino use the same uri / warehouse / token (catalog type = rest).
-- #####################################################################

USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;

-- ---------------------------------------------------------------------
-- ARJUN 0 · (one-time, admin) Arjun's role, tool account and key
--   Already in ../sql/00_setup.sql; repeated here so the steps are visible.
-- ---------------------------------------------------------------------
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS SKYHOP_ML_ENGINE COMMENT = 'Arjun: external engine via Horizon Iceberg REST';  -- [3]
CREATE USER IF NOT EXISTS SKYHOP_ENGINE_SVC                                                                -- [4]
  TYPE = SERVICE DEFAULT_ROLE = SKYHOP_ML_ENGINE DEFAULT_WAREHOUSE = SKYHOP_DEMO_WH;
GRANT ROLE SKYHOP_ML_ENGINE TO USER SKYHOP_ENGINE_SVC;
-- [5] ALTER USER SKYHOP_ENGINE_SVC SET RSA_PUBLIC_KEY = '<public key body>';   (already set)

USE ROLE SYSADMIN;
GRANT USAGE ON DATABASE SKYHOP_DEVDAYS TO ROLE SKYHOP_ML_ENGINE;                                           -- [3]
GRANT USAGE ON ALL SCHEMAS IN DATABASE SKYHOP_DEVDAYS TO ROLE SKYHOP_ML_ENGINE;
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_ML_ENGINE;
GRANT SELECT ON DYNAMIC TABLE SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND TO ROLE SKYHOP_ML_ENGINE;
GRANT CREATE ICEBERG TABLE ON SCHEMA SKYHOP_DEVDAYS.ML TO ROLE SKYHOP_ML_ENGINE;

-- ---------------------------------------------------------------------
-- ARJUN 1 · CHECK: what is Arjun allowed to do?
-- ---------------------------------------------------------------------
SHOW GRANTS TO ROLE SKYHOP_ML_ENGINE;
SELECT "privilege", "granted_on", "name"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID())) ORDER BY 2, 3;
-- expect: SELECT on BOOKINGS, FLIGHTS, ROUTE_DAILY_DEMAND · CREATE ICEBERG TABLE on ML

DESCRIBE USER SKYHOP_ENGINE_SVC;                                -- RSA_PUBLIC_KEY_FP is set = key registered

-- ---------------------------------------------------------------------
-- ARJUN 2 · CHECK: which of his tables are "readable from outside"? [1][2][6]
--   no policies + Iceberg + Snowflake catalog = Horizon hands out the files
-- ---------------------------------------------------------------------
SHOW ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE;
SELECT t."name" AS table_name, t."catalog_name", t."iceberg_table_format_version" AS iceberg_version,
       IFF(p.n > 0, 'NO: has security rules -> refused', 'YES: direct file read') AS readable_from_outside
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID())) t
LEFT JOIN (
  SELECT 'BOOKINGS' AS name, COUNT(*) AS n
  FROM TABLE(SKYHOP_DEVDAYS.INFORMATION_SCHEMA.POLICY_REFERENCES(
         REF_ENTITY_NAME => 'SKYHOP_DEVDAYS.CORE.BOOKINGS', REF_ENTITY_DOMAIN => 'table'))
) p ON p.name = t."name"
ORDER BY 1;
-- BOOKINGS: NO (after Lena's rules) · FLIGHTS, ROUTE_DAILY_DEMAND: YES
-- BOOKING_ANCILLARIES shows YES, but it has a v3 VARIANT column that PyIceberg 0.10
-- can't read [7]: Spark / newer clients can. Arjun's job doesn't use it.

-- ---------------------------------------------------------------------
-- ARJUN 3 · RUN HIS TOOL (terminal, not Snowsight)
--
--   cd skyhop_demo/engine && ../.venv/bin/python -W ignore ml_job.py
--
--   What it does:
--     1) sign in to Horizon (key-pair -> token for role SKYHOP_ML_ENGINE)
--     2) ask for raw CORE.BOOKINGS            -> "DENIED by Horizon"
--     3) read CORE.FLIGHTS + ROUTE_DAILY_DEMAND -> direct Parquet reads, no warehouse
--     4) compute RISING/STABLE per route on the laptop (pandas)
--     5) write ML.ROUTE_DEMAND_FEATURES back   -> "wrote 20 rows"
-- ---------------------------------------------------------------------

-- ---------------------------------------------------------------------
-- ARJUN 4 · CHECK: his results are back in Snowflake, owned by his role
-- ---------------------------------------------------------------------
SHOW ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.ML;
SELECT "name", "owner", "iceberg_table_format_version"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));                       -- owner = SKYHOP_ML_ENGINE · v2

USE ROLE SKYHOP_AU_OPS; USE SECONDARY ROLES NONE;               -- another team uses it straight away
SELECT route, load_factor_7d, demand_trend_pct, demand_signal, produced_by
FROM SKYHOP_DEVDAYS.ML.ROUTE_DEMAND_FEATURES
ORDER BY demand_trend_pct DESC LIMIT 6;                         -- produced_by = pyiceberg-ml-job

-- ---------------------------------------------------------------------
-- ARJUN 5 · What would Arjun see if he used Snowflake SQL instead?
--   Masked: Snowflake applies Lena's rules for him.
-- ---------------------------------------------------------------------
USE ROLE SKYHOP_ML_ENGINE; USE SECONDARY ROLES NONE;
SELECT booking_id, origin, dest, passport_no, pax_email
FROM SKYHOP_DEVDAYS.CORE.BOOKINGS LIMIT 3;                      -- ***MASKED***

-- His full trail (reads, write, refused read): see Lena's workbook, LENA 5.
