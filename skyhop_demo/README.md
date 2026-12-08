# SkyHop Air: "One Copy, Many Engines" demo runbook

Snowflake Dev Days APAC 2026 · Priyanka Srivastava
Runs in **your own** Snowflake account (AWS or Azure) · all objects prefixed `SKYHOP_` · all data synthetic.

## Configure

Set these before running `prep.py` or anything in `engine/`:

```bash
export SKYHOP_CONNECTION=<name in ~/.snowflake/connections.toml>   # optional: omit to use your default connection
export SKYHOP_ACCOUNT_URL_ID=<org>-<account>                       # see SQL below
export SKYHOP_ACCOUNT_LOCATOR=<locator>                            # see SQL below
```

```sql
SELECT LOWER(CURRENT_ORGANIZATION_NAME() || '-' || REPLACE(CURRENT_ACCOUNT_NAME(), '_', '-')) AS skyhop_account_url_id,
       CURRENT_ACCOUNT()                                                                  AS skyhop_account_locator;
```

Optional overrides: `SKYHOP_KEY_PATH` (default `keys/skyhop_engine_key.p8`), `SKYHOP_SVC_USER`, `SKYHOP_ENGINE_ROLE`.
The engine scripts stop with a clear message if a required variable is missing.

## What's built

| Object | What it is |
|---|---|
| `SKYHOP_DEVDAYS` | Database. Default: every `CREATE TABLE` → **Iceberg v3 on Snowflake Storage** |
| `CORE.FLIGHTS`, `CORE.BOOKINGS` | Managed Iceberg v3 tables (~220k bookings, with PII) |
| `CORE.BOOKING_ANCILLARIES` | Created live in Act 1 (v3 `VARIANT`) |
| `GOV.MASK_PII`, `GOV.RAP_REGION`, `GOV.PII_TYPE` | Masking policy, row access policy, PII tag (Act 3) |
| `CORE.BOOKINGS_CHANGES` | Stream on the Iceberg table (v3 row lineage) |
| `CORE.ROUTE_DAILY_DEMAND` | Dynamic **Iceberg** table, incremental. The PII-free data product |
| `ML.ROUTE_DEMAND_FEATURES` | Written by the **external engine** (PyIceberg) through Horizon |
| `SEM.ROUTE_PERFORMANCE` | Semantic view: the single definition of `load_factor` |
| `SEM.SKYHOP_ROUTE_AGENT` | Cortex Agent ("SkyHop Route Assistant") |
| Roles | `SKYHOP_GLOBAL_OPS` (Maya/Lena), `SKYHOP_AU_OPS`, `SKYHOP_ML_ENGINE` (Arjun), `SKYHOP_INGEST` |
| `SKYHOP_ENGINE_SVC` | Service user, key-pair auth (`keys/`, **never commit**) |
| `SKYHOP_DEMO_WH` | XS warehouse, 60s auto-suspend |

## Day-before / 1 hour before

```bash
cd skyhop_demo
.venv/bin/python prep.py          # full reset: data, stream, DT, ML job, semantic view, agent (~3 min)
```
Then in Snowsight:
1. `ALTER DYNAMIC TABLE SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND RESUME;` (it's suspended to save credits)
2. Run `engine/ml_job.py` **once after** Act 3's policies, at least ~30 min before the talk, so the
   *denied* read is already in `ACCESS_HISTORY` (ACCOUNT_USAGE has ingestion latency), then re-run
   `prep.py` if you want a clean slate. Policies are detached by a reset.
3. Open 3 Snowsight worksheets: `01_act1`, `03_act3`, `05_act5` + `06_act6` Part B; open the agent in **AI & ML → Agents**.
4. Two terminals in `engine/` for `producer.py` and `ml_job.py`.
5. Record a backup video of each act.

## Live sequence (≈20 min)

| Act | Where | Run | Point to land |
|---|---|---|---|
| 1 · Open table (3m) | Snowsight | `sql/01_act1_create.sql` | Plain `CREATE TABLE` = Iceberg v3, `SNOWFLAKE_MANAGED`, VARIANT works |
| 2 · Live data (3m) | Terminal | `../.venv/bin/python producer.py --rate 200 --seconds 90` | Snowpipe Streaming straight into the open table. Run `SELECT COUNT(*)` twice |
| *(optional)* | Terminal | `ml_job.py` **before** Act 3 | "Raw read succeeded: governance gap." That's Monday's leak |
| 3 · Govern once (4m) | Snowsight | `sql/03_act3_govern.sql` | Same query: GLOBAL_OPS sees PII + all rows; AU_OPS masked + 5 origins |
| 4 · Other engine (5m) | Terminal | `../.venv/bin/python ml_job.py` | **DENIED** raw BOOKINGS → reads the governed product → **writes** features back |
| 5 · Changes + audit (3m) | Snowsight | `sql/05_act5_changes_audit.sql` | Stream shows inserts/deletes; ACCESS_HISTORY `horizon_irc` shows Arjun's reads, write and denied attempt |
| 6 · AI (2m) | Agents UI | "What is the load factor for SYD-MEL this week, and which Australian routes show rising demand?" | Same 97–98% number as the semantic view; uses features PyIceberg wrote |

## Verified behaviour (tested Dec 2026 on AWS ap-southeast-2)

- `DEFAULT_METADATA_WRITE_FORMAT = ICEBERG` + `ICEBERG_VERSION_DEFAULT = 3` at the database level works.
- Horizon IRC with key-pair JWT → OAuth token scoped to `session:role:SKYHOP_ML_ENGINE` works.
- External **read** (vended credentials) of policy-free tables, including a dynamic Iceberg table: works.
- External **read of a policy-protected table**: metadata loads, but **file access is denied** (S3 `ACCESS_DENIED`).
  Raw Parquet never reaches an engine that can't enforce the policy. Masked access for external engines
  goes through the Snowflake Spark connector (GA) or the Scan Plan API (preview), which this laptop demo doesn't use.
- External **write** (create + append/overwrite) through Horizon: works; the table is owned by `SKYHOP_ML_ENGINE`.
- Snowpipe Streaming (HPA Python SDK 1.9.4) into a managed Iceberg v3 table: works.
- `ACCESS_HISTORY.event_source = 'horizon_irc'` populated within minutes in testing.

## Honest caveats (good on-stage material)

- **PyIceberg 0.10** (latest for Python 3.9) **can't parse v3 `VARIANT`** and **can't write v3**.
  So `BOOKINGS` has no VARIANT (it lives in `BOOKING_ANCILLARIES`), and the features table is v2.
  *Engine support for v3 features varies: check before using new types on shared tables.*
- The external engine is PyIceberg so the demo needs no Java. Spark uses the same
  REST endpoint (`.../polaris/api/catalog`, warehouse `SKYHOP_DEVDAYS`, same token flow).
- Iceberg tables need `ICEBERG TABLE` grants (`GRANT SELECT ON ALL ICEBERG TABLES ...`). Plain `TABLE` future grants don't cover them.

## Persona workbooks (optional)

`personas/` has one Snowsight worksheet per character, as a guided alternative to the act-by-act files in `sql/`.
Build with `prep.py` first; see `personas/README.md` for the order.

## After the talk

`sql/99_teardown.sql` drops everything (database, warehouse, user, roles). Delete `keys/` too.
