-- =====================================================================
-- SkyHop Air · PERSONA WORKBOOK · MAYA, Data Engineer
-- "I look after SkyHop's data. I want ONE copy, not four."
--
-- Monday's problem: four copies to keep in sync; her rules only worked in Snowflake.
-- Maya's job:  one open table (Iceberg v3, no buckets) · a safe summary with
--              no personal data · give each team access to the right things.
-- Demo:       done BEFORE the session (full build = `python prep.py --with-setup`).
-- Runs as:    SYSADMIN. Safe to re-run (only CREATE ... IF NOT EXISTS).
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;
USE SCHEMA SKYHOP_DEVDAYS.CORE;

-- ---------------------------------------------------------------------
-- MAYA 1 · Make every new table OPEN by default (set once per database)
--   Iceberg v3 on Snowflake Storage: any engine can read it, no bucket/IAM.
-- ---------------------------------------------------------------------
ALTER DATABASE SKYHOP_DEVDAYS SET
  DEFAULT_METADATA_WRITE_FORMAT = ICEBERG,
  CATALOG                 = 'SNOWFLAKE',
  EXTERNAL_VOLUME         = SNOWFLAKE_MANAGED,
  ICEBERG_VERSION_DEFAULT = 3;

-- ---------------------------------------------------------------------
-- MAYA 2 · The ONE copy: a plain CREATE TABLE is now an Iceberg table
--   (data is loaded by ../sql/02_seed_data.sql)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS BOOKINGS (
  booking_id STRING, flight_id STRING, pax_name STRING, pax_email STRING, passport_no STRING,
  origin STRING, dest STRING, flight_date DATE, seats INT, fare_aud NUMBER(10,2),
  channel STRING, booked_at TIMESTAMP_NTZ(6)
);

-- CHECK: open format, Snowflake-managed storage, v3
SHOW ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE;
SELECT "name", "external_volume_name", "catalog_name", "iceberg_table_format_version"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));                       -- SNOWFLAKE_MANAGED | SNOWFLAKE | 3

-- ---------------------------------------------------------------------
-- MAYA 3 · The SAFE summary for people who don't need personal data
--   Daily seats sold + revenue per route. No names, emails, passports.
--   Dynamic Iceberg table: refreshes itself (incrementally) every minute.
--   This is what ARJUN is allowed to read directly.
-- ---------------------------------------------------------------------
CREATE DYNAMIC TABLE IF NOT EXISTS ROUTE_DAILY_DEMAND
  TARGET_LAG = '1 minute' WAREHOUSE = SKYHOP_DEMO_WH REFRESH_MODE = INCREMENTAL
  COMMENT = 'Governed, PII-free data product for any engine (Iceberg v3)'
AS SELECT b.origin, b.dest, b.origin||'-'||b.dest AS route, b.flight_date,
          SUM(b.seats) AS seats_sold, SUM(b.fare_aud) AS revenue_aud, COUNT(*) AS bookings,
          MAX(f.seats_available) AS seats_available
   FROM BOOKINGS b JOIN FLIGHTS f ON f.flight_id = b.flight_id
   GROUP BY b.origin, b.dest, b.flight_date;

-- MAYA 4 · Track every change on the one copy (Iceberg v3 row lineage)
CREATE STREAM IF NOT EXISTS BOOKINGS_CHANGES ON TABLE BOOKINGS;

-- ---------------------------------------------------------------------
-- MAYA 5 · Who can read what (Iceberg tables need ICEBERG TABLE grants!)
-- ---------------------------------------------------------------------
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_GLOBAL_OPS;  -- head office
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_AU_OPS;      -- AU team
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_ML_ENGINE;   -- Arjun
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_ML_ENGINE;
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_AU_OPS;
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_GLOBAL_OPS;
GRANT SELECT, INSERT ON ICEBERG TABLE BOOKINGS TO ROLE SKYHOP_INGEST;                         -- booking website

-- ---------------------------------------------------------------------
-- MAYA 6 · Health check: is the one copy fresh and complete?
-- ---------------------------------------------------------------------
SELECT (SELECT COUNT(*) FROM FLIGHTS)            AS flights,      -- 1,200
       (SELECT COUNT(*) FROM BOOKINGS)           AS bookings,     -- ~219k
       (SELECT COUNT(*) FROM ROUTE_DAILY_DEMAND) AS summary_rows, -- ~1,200
       (SELECT MAX(booked_at) FROM BOOKINGS)     AS latest_booking;

SHOW DYNAMIC TABLES LIKE 'ROUTE_DAILY_DEMAND' IN SCHEMA SKYHOP_DEVDAYS.CORE;   -- scheduling_state = ACTIVE
-- Between rehearsals (cost):  ALTER DYNAMIC TABLE ROUTE_DAILY_DEMAND SUSPEND;   / RESUME before the talk
