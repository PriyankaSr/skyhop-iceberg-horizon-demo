-- =====================================================================
-- 06_act6_ai.sql : ACT 6 — AI on the same copy (~2 min)
-- PART A (pre-talk): semantic view + agent. Needs ML.ROUTE_DEMAND_FEATURES
--                    to exist, so run engine/ml_job.py once beforehand.
-- PART B (live):     ask the question, in Snowsight (AI & ML > Agents) or below.
-- =====================================================================
USE ROLE SYSADMIN;
USE WAREHOUSE SKYHOP_DEMO_WH;

-- ---------- PART A: one definition of load factor -----------------------
CREATE OR REPLACE SEMANTIC VIEW SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE
  TABLES (
    daily AS SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND PRIMARY KEY (route, flight_date)
      COMMENT = 'Daily seats sold, capacity and revenue per route (PII-free)',
    feat AS SKYHOP_DEVDAYS.ML.ROUTE_DEMAND_FEATURES PRIMARY KEY (route)
      COMMENT = 'Route demand features written by the external ML engine (PyIceberg/Spark) via Horizon'
  )
  RELATIONSHIPS ( daily_to_feat AS daily (route) REFERENCES feat )
  FACTS (
    daily.f_seats_sold      AS seats_sold,
    daily.f_seats_available AS seats_available,
    daily.f_revenue         AS revenue_aud,
    feat.f_trend            AS demand_trend_pct
  )
  DIMENSIONS (
    daily.route_name     AS route WITH SYNONYMS = ('sector','city pair') COMMENT = 'Route as ORIGIN-DEST IATA codes, e.g. SYD-MEL',
    daily.origin_airport AS origin COMMENT = 'Origin airport IATA code',
    daily.dest_airport   AS dest   COMMENT = 'Destination airport IATA code',
    daily.departure_date AS flight_date COMMENT = 'Departure date',
    daily.is_domestic    AS IFF(origin IN ('SYD','MEL','BNE','PER','OOL') AND dest IN ('SYD','MEL','BNE','PER','OOL'), TRUE, FALSE)
                         COMMENT = 'TRUE for Australian domestic routes',
    feat.route_demand_signal AS demand_signal COMMENT = 'RISING / STABLE / FALLING: last 7 days seats sold vs prior 7 days',
    feat.features_as_of      AS feature_date  COMMENT = 'Date the ML features were computed'
  )
  METRICS (
    daily.load_factor AS SUM(daily.f_seats_sold) / NULLIF(SUM(daily.f_seats_available), 0)
      WITH SYNONYMS = ('LF','seat load factor','occupancy')
      COMMENT = 'THE SkyHop load factor: seats sold / seats available. One definition for BI, ML and AI.',
    daily.total_seats_sold  AS SUM(daily.f_seats_sold) COMMENT = 'Seats sold',
    daily.total_revenue_aud AS SUM(daily.f_revenue)    COMMENT = 'Ticket revenue in AUD',
    feat.avg_demand_trend_pct AS AVG(feat.f_trend)     COMMENT = 'Percent change in seats sold, last 7 days vs prior 7 days (from ML features)'
  )
  COMMENT = 'SkyHop route performance: one governed definition of load factor';
GRANT USAGE ON SCHEMA SKYHOP_DEVDAYS.SEM TO ROLE SKYHOP_AU_OPS;
GRANT USAGE ON SCHEMA SKYHOP_DEVDAYS.SEM TO ROLE SKYHOP_GLOBAL_OPS;
GRANT SELECT ON SEMANTIC VIEW SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE TO ROLE SKYHOP_AU_OPS;
GRANT SELECT ON SEMANTIC VIEW SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE TO ROLE SKYHOP_GLOBAL_OPS;

CREATE OR REPLACE AGENT SKYHOP_DEVDAYS.SEM.SKYHOP_ROUTE_AGENT
  COMMENT = 'Dev Days demo: AI on the same governed Iceberg copy'
  PROFILE = '{"display_name": "SkyHop Route Assistant", "color": "blue"}'
  FROM SPECIFICATION
$$
models:
  orchestration: auto
orchestration:
  budget:
    seconds: 60
    tokens: 16000
instructions:
  response: "Be concise. Express load factor as a percentage with one decimal. Always state the date window you used."
  orchestration: "Use the route_performance tool for any question about load factor, seats, revenue, routes or demand trends. Load factor must always come from the load_factor metric; never compute it any other way. 'This week' means the last 7 days of departures up to and including today."
  sample_questions:
    - question: "What is the load factor for SYD-MEL in the last 7 days?"
    - question: "Which Australian routes show rising demand this week?"
tools:
  - tool_spec:
      type: "cortex_analyst_text_to_sql"
      name: "route_performance"
      description: "SkyHop route performance: load factor, seats sold, revenue and ML demand signals per route and departure date."
tool_resources:
  route_performance:
    semantic_view: "SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE"
    execution_environment:
      type: "warehouse"
      warehouse: "SKYHOP_DEMO_WH"
$$;
GRANT USAGE ON AGENT SKYHOP_DEVDAYS.SEM.SKYHOP_ROUTE_AGENT TO ROLE SKYHOP_AU_OPS;
GRANT USAGE ON AGENT SKYHOP_DEVDAYS.SEM.SKYHOP_ROUTE_AGENT TO ROLE SKYHOP_GLOBAL_OPS;

-- ---------- PART B (LIVE) ------------------------------------------------
-- 1) The one number, straight from the semantic view (BI path)
SELECT * FROM SEMANTIC_VIEW(
  SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE
  DIMENSIONS daily.route_name
  METRICS daily.load_factor, daily.total_seats_sold
  WHERE daily.departure_date > CURRENT_DATE() - 7 AND daily.departure_date <= CURRENT_DATE()
)
ORDER BY load_factor DESC NULLS LAST;

-- 2) Ask the agent (AI path). Same number, same copy.
--    Best shown in Snowsight: AI & ML > Agents > SkyHop Route Assistant.
SELECT TRY_PARSE_JSON(SNOWFLAKE.CORTEX.DATA_AGENT_RUN(
  'SKYHOP_DEVDAYS.SEM.SKYHOP_ROUTE_AGENT',
  '{"messages":[{"role":"user","content":[{"type":"text","text":"What is the load factor for SYD-MEL this week, and which Australian routes show rising demand?"}]}],"stream":false}'
)):content AS agent_response;
