-- =====================================================================
-- SkyHop Air · PERSONA WORKBOOK · RAJ, Head of Analytics
-- "I want one number that the dashboard, the model and the AI all agree on."
--
-- Monday's problem: dashboard said 87%, the ML model 82%, the AI 91%.
-- Raj's job:  define load factor ONCE · give execs an AI assistant that
--             uses that definition · check it matches the dashboard.
-- Demo:       moment 4.
-- Runs as:    SKYHOP_AU_OPS (an exec in the Australian team).
-- The semantic view + agent are created in ../sql/06_act6_ai.sql (run by prep.py).
-- =====================================================================
USE ROLE SKYHOP_AU_OPS;
USE SECONDARY ROLES NONE;
USE WAREHOUSE SKYHOP_DEMO_WH;

-- ---------------------------------------------------------------------
-- RAJ 1 · The one definition of load factor
--   load_factor = SUM(seats sold) / SUM(seats available)
--   lives in the semantic view SEM.ROUTE_PERFORMANCE: nowhere else.
-- ---------------------------------------------------------------------
DESCRIBE SEMANTIC VIEW SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE;

-- ---------------------------------------------------------------------
-- RAJ 2 · The "dashboard" number: load factor by route, last 7 days
-- ---------------------------------------------------------------------
SELECT * FROM SEMANTIC_VIEW(
  SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE
  DIMENSIONS daily.route_name
  METRICS daily.load_factor, daily.total_seats_sold
  WHERE daily.departure_date > CURRENT_DATE() - 7 AND daily.departure_date <= CURRENT_DATE()
)
ORDER BY load_factor DESC NULLS LAST;                           -- SYD-MEL ~0.97

-- ---------------------------------------------------------------------
-- RAJ 3 · Which routes are rising? (Arjun's forecast, joined in by the view)
-- ---------------------------------------------------------------------
SELECT * FROM SEMANTIC_VIEW(
  SKYHOP_DEVDAYS.SEM.ROUTE_PERFORMANCE
  DIMENSIONS feat.route_demand_signal, daily.route_name
  METRICS daily.load_factor
  WHERE daily.departure_date > CURRENT_DATE() - 7 AND daily.departure_date <= CURRENT_DATE()
    AND daily.is_domestic
)
ORDER BY route_demand_signal, load_factor DESC NULLS LAST;      -- SYD-MEL, MEL-SYD = RISING

-- ---------------------------------------------------------------------
-- RAJ 4 · Ask the AI the same question
--   Best on screen: Snowsight > AI & ML > Agents > "SkyHop Route Assistant"
--   "What is the load factor for SYD-MEL this week, and which Australian
--    routes show rising demand?"
--   Same answer from SQL:
-- ---------------------------------------------------------------------
SELECT TRY_PARSE_JSON(SNOWFLAKE.CORTEX.DATA_AGENT_RUN(
  'SKYHOP_DEVDAYS.SEM.SKYHOP_ROUTE_AGENT',
  '{"messages":[{"role":"user","content":[{"type":"text","text":"What is the load factor for SYD-MEL this week, and which Australian routes show rising demand?"}]}],"stream":false}'
)):content AS agent_response;
-- CHECK: the agent's % for SYD-MEL = RAJ 2's number. One definition, one answer.

-- ---------------------------------------------------------------------
-- RAJ 5 · The AI is governed too: it runs with the caller's role.
--   As AU_OPS, the agent can't reveal passports or non-AU rows, because
--   the semantic view only exposes the PII-free summary and Arjun's features.
-- ---------------------------------------------------------------------
