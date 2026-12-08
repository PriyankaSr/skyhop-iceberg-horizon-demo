-- =====================================================================
-- 04_prebuild_products.sql : PRE-TALK (after 02, and after ml_job.py once)
-- Change stream, the PII-free data product, semantic view and agent.
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;
USE SCHEMA SKYHOP_DEVDAYS.CORE;

-- Change tracking on an Iceberg v3 table (row lineage)
CREATE OR REPLACE STREAM BOOKINGS_CHANGES ON TABLE BOOKINGS;

-- Governed, PII-free data product: dynamic Iceberg table, refreshed incrementally.
-- External engines read THIS instead of copying raw bookings.
CREATE OR REPLACE DYNAMIC TABLE ROUTE_DAILY_DEMAND
  TARGET_LAG = '1 minute' WAREHOUSE = SKYHOP_DEMO_WH REFRESH_MODE = INCREMENTAL
  COMMENT = 'Governed, PII-free data product for any engine (Iceberg v3)'
AS SELECT b.origin, b.dest, b.origin||'-'||b.dest AS route, b.flight_date,
          SUM(b.seats) AS seats_sold, SUM(b.fare_aud) AS revenue_aud, COUNT(*) AS bookings,
          MAX(f.seats_available) AS seats_available
   FROM BOOKINGS b JOIN FLIGHTS f ON f.flight_id = b.flight_id
   GROUP BY b.origin, b.dest, b.flight_date;
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_ML_ENGINE;
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_GLOBAL_OPS;
GRANT SELECT ON DYNAMIC TABLE ROUTE_DAILY_DEMAND TO ROLE SKYHOP_AU_OPS;
