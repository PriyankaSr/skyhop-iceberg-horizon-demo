-- =====================================================================
-- 01_act1_create.sql : ACT 1 — one command, open table (run LIVE, ~3 min)
-- BOOKINGS/FLIGHTS were pre-built by 02_seed_data.sql ("loaded overnight").
-- Live, we create one new table to prove the point.
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;
USE SCHEMA SKYHOP_DEVDAYS.CORE;

-- 1. The platform team set this ONCE for the database
SHOW PARAMETERS LIKE 'DEFAULT_METADATA_WRITE_FORMAT' IN DATABASE SKYHOP_DEVDAYS;
SHOW PARAMETERS LIKE 'ICEBERG_VERSION_DEFAULT' IN DATABASE SKYHOP_DEVDAYS;

-- 2. A completely ordinary CREATE TABLE ...
CREATE OR REPLACE TABLE BOOKING_ANCILLARIES (
  booking_id  STRING,
  ancillaries VARIANT          -- Iceberg v3: native semi-structured type
);
INSERT INTO BOOKING_ANCILLARIES
  SELECT booking_id,
         OBJECT_CONSTRUCT('bags', UNIFORM(0,2,RANDOM()), 'seat_select', UNIFORM(0,1,RANDOM())=1,
                          'meal', IFF(UNIFORM(0,3,RANDOM())=0,'veg','none'))
  FROM BOOKINGS;
GRANT SELECT ON ICEBERG TABLE BOOKING_ANCILLARIES TO ROLE SKYHOP_GLOBAL_OPS;

-- 3. ... is an open Iceberg v3 table on Snowflake Storage (no bucket, no IAM, no volume setup)
SHOW ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE;
SELECT "name", "external_volume_name", "catalog_name", "iceberg_table_type", "iceberg_table_format_version"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));

-- 4. VARIANT queried like any column
SELECT ancillaries:meal::STRING AS meal, COUNT(*) bookings
FROM BOOKING_ANCILLARIES GROUP BY 1;
