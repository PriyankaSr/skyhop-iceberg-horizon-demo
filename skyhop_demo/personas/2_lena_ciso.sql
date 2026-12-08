-- =====================================================================
-- SkyHop Air · PERSONA WORKBOOK · LENA, CISO
-- "I protect passenger data, whichever tool touches it."
--
-- Monday's problem: passports leaked from a copy; logs scattered across 4 systems.
-- Lena's job:  label personal data · write the rules ONCE · check who sees
--              what · audit every engine, including outside ones.
-- Demo:       moment 1 (rules) and moment 3 (audit).
-- Runs as:    SYSADMIN for rules, persona roles to test, ACCOUNTADMIN for audit.
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;
USE SCHEMA SKYHOP_DEVDAYS.CORE;

-- (re-run safety: detach existing rules)
ALTER TABLE BOOKINGS DROP ALL ROW ACCESS POLICIES;
ALTER TABLE BOOKINGS MODIFY COLUMN passport_no UNSET MASKING POLICY;
ALTER TABLE BOOKINGS MODIFY COLUMN pax_email   UNSET MASKING POLICY;

-- ---------------------------------------------------------------------
-- LENA 1 · Label the personal data (sensitivity lives in metadata)
-- ---------------------------------------------------------------------
CREATE TAG IF NOT EXISTS SKYHOP_DEVDAYS.GOV.PII_TYPE ALLOWED_VALUES 'EMAIL','PASSPORT','NAME';
ALTER TABLE BOOKINGS MODIFY COLUMN pax_email   SET TAG SKYHOP_DEVDAYS.GOV.PII_TYPE = 'EMAIL';
ALTER TABLE BOOKINGS MODIFY COLUMN passport_no SET TAG SKYHOP_DEVDAYS.GOV.PII_TYPE = 'PASSPORT';
ALTER TABLE BOOKINGS MODIFY COLUMN pax_name    SET TAG SKYHOP_DEVDAYS.GOV.PII_TYPE = 'NAME';

-- ---------------------------------------------------------------------
-- LENA 2 · Rule 1: only head office sees real passports and emails
-- ---------------------------------------------------------------------
CREATE OR REPLACE MASKING POLICY SKYHOP_DEVDAYS.GOV.MASK_PII AS (v STRING) RETURNS STRING ->
  CASE WHEN IS_ROLE_IN_SESSION('SKYHOP_GLOBAL_OPS') THEN v ELSE '***MASKED***' END;
ALTER TABLE BOOKINGS MODIFY COLUMN passport_no SET MASKING POLICY SKYHOP_DEVDAYS.GOV.MASK_PII;
ALTER TABLE BOOKINGS MODIFY COLUMN pax_email   SET MASKING POLICY SKYHOP_DEVDAYS.GOV.MASK_PII;

-- Variation (optional): let Arjun match travellers without seeing them
--   WHEN IS_ROLE_IN_SESSION('SKYHOP_ML_ENGINE') THEN SHA2(v, 256)

-- ---------------------------------------------------------------------
-- LENA 3 · Rule 2: the Australian team sees Australian-origin flights only
--   (SYSADMIN allowed so Maya's PII-free summary stays complete)
-- ---------------------------------------------------------------------
CREATE OR REPLACE ROW ACCESS POLICY SKYHOP_DEVDAYS.GOV.RAP_REGION AS (origin STRING) RETURNS BOOLEAN ->
  IS_ROLE_IN_SESSION('SKYHOP_GLOBAL_OPS')
  OR IS_ROLE_IN_SESSION('SKYHOP_ML_ENGINE')
  OR IS_ROLE_IN_SESSION('SYSADMIN')
  OR (IS_ROLE_IN_SESSION('SKYHOP_AU_OPS') AND origin IN ('SYD','MEL','BNE','PER','OOL'));
ALTER TABLE BOOKINGS ADD ROW ACCESS POLICY SKYHOP_DEVDAYS.GOV.RAP_REGION ON (origin);

-- CHECK: the rules are attached
SELECT policy_name, policy_kind, ref_column_name
FROM TABLE(SKYHOP_DEVDAYS.INFORMATION_SCHEMA.POLICY_REFERENCES(
       REF_ENTITY_NAME => 'SKYHOP_DEVDAYS.CORE.BOOKINGS', REF_ENTITY_DOMAIN => 'table'));   -- 3 rows

-- ---------------------------------------------------------------------
-- LENA 4 · Test: same query, three people
--   SECONDARY ROLES NONE = only that persona's permissions count
-- ---------------------------------------------------------------------
USE ROLE SKYHOP_GLOBAL_OPS; USE SECONDARY ROLES NONE;
SELECT 'Head office' who, COUNT(*) rows_visible, COUNT(DISTINCT origin) origins, MAX(passport_no) passport
FROM SKYHOP_DEVDAYS.CORE.BOOKINGS;                              -- ~219k · 9 · real

USE ROLE SKYHOP_AU_OPS; USE SECONDARY ROLES NONE;
SELECT 'AU team' who, COUNT(*) rows_visible, COUNT(DISTINCT origin) origins, MAX(passport_no) passport
FROM SKYHOP_DEVDAYS.CORE.BOOKINGS;                              -- ~157k · 5 · ***MASKED***

USE ROLE SKYHOP_ML_ENGINE; USE SECONDARY ROLES NONE;
SELECT 'Arjun (via Snowflake SQL)' who, COUNT(*) rows_visible, COUNT(DISTINCT origin) origins, MAX(passport_no) passport
FROM SKYHOP_DEVDAYS.CORE.BOOKINGS;                              -- all rows · 9 · ***MASKED***
-- From his OUTSIDE tool, Arjun can't even get the raw files: see Arjun's workbook.

-- ---------------------------------------------------------------------
-- LENA 5 · Audit: every move by an outside engine, in one place
--   (run AFTER Arjun's tool; ACCESS_HISTORY can lag a few minutes)
-- ---------------------------------------------------------------------
USE ROLE ACCOUNTADMIN; USE SECONDARY ROLES ALL;
SELECT ah.query_start_time, ah.user_name,
       IFF(m.value IS NOT NULL, 'WRITE', 'READ') AS action,
       COALESCE(m.value:"objectName", r.value:"objectName")::STRING AS object_name
FROM SNOWFLAKE.ACCOUNT_USAGE.ACCESS_HISTORY ah,
     LATERAL FLATTEN(input => ah.direct_objects_accessed, outer => TRUE) r,
     LATERAL FLATTEN(input => ah.objects_modified, outer => TRUE) m
WHERE ah.event_source = 'horizon_irc'                           -- = came in through Horizon's Iceberg REST door
  AND ah.query_start_time > DATEADD(day, -2, CURRENT_TIMESTAMP())
  AND COALESCE(m.value:"objectName", r.value:"objectName") IS NOT NULL
ORDER BY ah.query_start_time DESC
LIMIT 15;                                                       -- includes the REFUSED read of CORE.BOOKINGS
