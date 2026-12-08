-- =====================================================================
-- 05_act5_changes_audit.sql : ACT 5 — changes + audit (run LIVE, ~3 min)
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;

-- 1) Change tracking on the Iceberg v3 table: what changed since the stream was created?
--    (live bookings from Act 2 show up as INSERTs; the MEL-OOL dip as DELETEs)
SELECT METADATA$ACTION AS action, COUNT(*) AS rows_changed,
       MIN(booked_at) AS first_change, MAX(booked_at) AS last_change
FROM SKYHOP_DEVDAYS.CORE.BOOKINGS_CHANGES
GROUP BY 1;

-- 2) The data product kept itself fresh (incremental refresh)
SELECT name, state, refresh_action, refresh_trigger, data_timestamp
FROM TABLE(SKYHOP_DEVDAYS.INFORMATION_SCHEMA.DYNAMIC_TABLE_REFRESH_HISTORY(NAME => 'SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND'))
ORDER BY data_timestamp DESC LIMIT 5;

-- 3) Lena's single audit view: every external-engine read/write through Horizon,
--    including the DENIED attempt on BOOKINGS from Act 4.
--    Note: ACCOUNT_USAGE has ingestion latency (minutes up to ~3h). Run Act 4 well before
--    the talk too, so recent rows are already here.
USE ROLE ACCOUNTADMIN;
SELECT ah.query_start_time, ah.user_name, ah.event_source,
       IFF(m.value IS NOT NULL, 'WRITE', 'READ') AS action,
       COALESCE(m.value:"objectName", r.value:"objectName")::STRING AS object_name
FROM SNOWFLAKE.ACCOUNT_USAGE.ACCESS_HISTORY ah,
     LATERAL FLATTEN(input => ah.direct_objects_accessed, outer => TRUE) r,
     LATERAL FLATTEN(input => ah.objects_modified, outer => TRUE) m
WHERE ah.event_source = 'horizon_irc'
  AND ah.query_start_time > DATEADD(day, -2, CURRENT_TIMESTAMP())
  AND COALESCE(m.value:"objectName", r.value:"objectName") IS NOT NULL
ORDER BY ah.query_start_time DESC
LIMIT 15;
