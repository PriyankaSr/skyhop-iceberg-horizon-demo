-- =====================================================================
-- 99_teardown.sql : remove EVERYTHING after Dev Days (irreversible)
-- =====================================================================
USE ROLE SYSADMIN;
DROP DATABASE IF EXISTS SKYHOP_DEVDAYS;
DROP WAREHOUSE IF EXISTS SKYHOP_DEMO_WH;
USE ROLE SECURITYADMIN;
DROP USER IF EXISTS SKYHOP_ENGINE_SVC;
DROP ROLE IF EXISTS SKYHOP_ML_ENGINE;
DROP ROLE IF EXISTS SKYHOP_INGEST;
DROP ROLE IF EXISTS SKYHOP_AU_OPS;
DROP ROLE IF EXISTS SKYHOP_GLOBAL_OPS;
