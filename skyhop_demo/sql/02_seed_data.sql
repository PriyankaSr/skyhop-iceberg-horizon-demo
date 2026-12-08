-- =====================================================================
-- 02_seed_data.sql : PRE-TALK. Synthetic SkyHop history (all data is fake)
-- 20 routes x 60 days = 1,200 flights, ~220k bookings, plus a demand
-- surge on SYD-MEL / MEL-SYD / SYD-SIN / BNE-AKL and a dip on MEL-OOL
-- in the last 7 days so the AI question has a real answer.
-- Rebuilding BOOKINGS also detaches any policies (reset for Act 3).
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;
USE SCHEMA SKYHOP_DEVDAYS.CORE;

CREATE OR REPLACE TABLE FLIGHTS (
  flight_id STRING, flight_no STRING, origin STRING, dest STRING,
  flight_date DATE, seats_available INT
);
INSERT INTO FLIGHTS
WITH routes AS (
  SELECT column1 origin, column2 dest, column3 seats, column4 code FROM VALUES
   ('SYD','MEL',186,'101'),('MEL','SYD',186,'102'),('SYD','BNE',186,'103'),('BNE','SYD',186,'104'),
   ('MEL','BNE',186,'105'),('BNE','MEL',186,'106'),('SYD','PER',232,'107'),('PER','SYD',232,'108'),
   ('MEL','OOL',186,'109'),('OOL','MEL',186,'110'),('SYD','SIN',232,'201'),('SIN','SYD',232,'202'),
   ('MEL','DPS',232,'203'),('DPS','MEL',232,'204'),('SYD','NRT',335,'205'),('NRT','SYD',335,'206'),
   ('BNE','AKL',186,'207'),('AKL','BNE',186,'208'),('PER','DPS',186,'209'),('DPS','PER',186,'210')
), days AS (SELECT DATEADD(day, SEQ4(), DATEADD(day,-45,CURRENT_DATE())) d FROM TABLE(GENERATOR(ROWCOUNT => 60)))
SELECT 'SH'||code||'-'||TO_CHAR(d,'YYYYMMDD'), 'SH'||code, origin, dest, d, seats
FROM routes CROSS JOIN days;

-- No VARIANT here on purpose: keeps BOOKINGS readable by engines that don't support v3 VARIANT yet.
CREATE OR REPLACE TABLE BOOKINGS (
  booking_id STRING, flight_id STRING, pax_name STRING, pax_email STRING, passport_no STRING,
  origin STRING, dest STRING, flight_date DATE, seats INT, fare_aud NUMBER(10,2),
  channel STRING, booked_at TIMESTAMP_NTZ(6)
);

-- Baseline demand: varies by route and weekday (load factor ~60-95%)
INSERT INTO BOOKINGS
WITH f AS (
  SELECT *, ROUND(seats_available * (0.62 + 0.30*ABS(SIN(HASH(origin||dest)))
            + IFF(DAYOFWEEK(flight_date) IN (5,0), 0.06, 0))) AS target_seats
  FROM FLIGHTS
), slots AS (SELECT SEQ4() n FROM TABLE(GENERATOR(ROWCOUNT => 340)))
SELECT UUID_STRING(), f.flight_id,
  INITCAP(RANDSTR(6, RANDOM()))||' '||INITCAP(RANDSTR(8, RANDOM())),
  LOWER(RANDSTR(8, RANDOM()))||'@example.com',
  'N'||LPAD(UNIFORM(1000000, 9999999, RANDOM())::STRING,7,'0'),
  f.origin, f.dest, f.flight_date, 1,
  ROUND(UNIFORM(49, 389, RANDOM()) * IFF(f.dest IN ('SIN','NRT','DPS','AKL') OR f.origin IN ('SIN','NRT','DPS','AKL'), 1.9, 1), 2),
  DECODE(UNIFORM(1,4,RANDOM()),1,'APP',2,'WEB',3,'AGENT','WEB'),
  DATEADD(minute, -UNIFORM(60, 60*24*40, RANDOM()), f.flight_date::TIMESTAMP_NTZ)
FROM f JOIN slots ON slots.n < f.target_seats;

-- Story: school-holiday surge in the last 7 days
INSERT INTO BOOKINGS
WITH f AS (
  SELECT f.*, ROUND(f.seats_available * IFF(f.origin||'-'||f.dest IN ('MEL-SYD','SYD-MEL'), 0.16, 0.15)) extra
  FROM FLIGHTS f
  WHERE f.flight_date > CURRENT_DATE()-7 AND f.flight_date <= CURRENT_DATE()
    AND f.origin||'-'||f.dest IN ('MEL-SYD','SYD-MEL','SYD-SIN','BNE-AKL')
), slots AS (SELECT SEQ4() n FROM TABLE(GENERATOR(ROWCOUNT => 100)))
SELECT UUID_STRING(), f.flight_id, INITCAP(RANDSTR(6,RANDOM()))||' '||INITCAP(RANDSTR(8,RANDOM())),
  LOWER(RANDSTR(8,RANDOM()))||'@example.com', 'N'||LPAD(UNIFORM(1000000,9999999,RANDOM())::STRING,7,'0'),
  f.origin, f.dest, f.flight_date, 1,
  ROUND(UNIFORM(89,429,RANDOM())*IFF(f.dest IN ('SIN','AKL'),1.9,1),2), 'APP',
  DATEADD(minute,-UNIFORM(60,60*24*20,RANDOM()), f.flight_date::TIMESTAMP_NTZ)
FROM f JOIN slots ON slots.n < f.extra;

-- ...and a dip on MEL-OOL (a DELETE: Iceberg v3 deletion vectors, no rewrite storm)
DELETE FROM BOOKINGS
WHERE origin='MEL' AND dest='OOL' AND flight_date > CURRENT_DATE()-7 AND flight_date <= CURRENT_DATE()
  AND UNIFORM(0,99,RANDOM()) < 22;

-- Grants (Iceberg tables need ICEBERG TABLE grants, not TABLE grants)
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_GLOBAL_OPS;
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_AU_OPS;
GRANT SELECT ON ALL ICEBERG TABLES IN SCHEMA SKYHOP_DEVDAYS.CORE TO ROLE SKYHOP_ML_ENGINE;
GRANT SELECT, INSERT ON ICEBERG TABLE SKYHOP_DEVDAYS.CORE.BOOKINGS TO ROLE SKYHOP_INGEST;

SELECT COUNT(*) bookings, COUNT(DISTINCT flight_id) flights FROM BOOKINGS;
