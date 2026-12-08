# One Copy, Many Engines: Snowflake Dev Days APAC 2026

**Build a Multi-Engine Stack on a Single Governed Data Copy.** Talk and live demo by Priyanka Srivastava (Mantel Group).

A story-led session following the fictional low-cost carrier **SkyHop Air**: one Iceberg v3 copy of bookings data on
Snowflake Storage, governed once in Horizon Catalog and used by Snowflake SQL, Snowpipe Streaming, an external
Iceberg engine (PyIceberg) and a Cortex Agent. **All data is synthetic.**

## Contents

| Path | What |
|---|---|
| `index.html` | Landing page (GitHub Pages root): links to the quickstart and the deck |
| `DevDays_MultiEngine_Story.html` | The presentation: a self-contained HTML deck (arrow keys to navigate, **N** toggles speaker notes) |
| `SkyHop_Quickstart.html` | Step-by-step build guide with every file inline |
| `skyhop_demo/README.md` | Demo runbook: live sequence, verified behaviour, caveats |
| `skyhop_demo/sql/` | One SQL file per step: setup, seed, Acts 1/3/5/6, prebuild, teardown |
| `skyhop_demo/engine/` | `horizon.py` (Iceberg REST auth), `producer.py` (Snowpipe Streaming), `ml_job.py` (external engine) |
| `skyhop_demo/prep.py` | One-command reset before the talk |
| `skyhop_demo/personas/` | Optional Snowsight workbooks, one per character (Maya, Lena, Arjun, Raj): their job, what they run, how to check it |

## Quick start

```bash
cd skyhop_demo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1. Key pair for the external-engine service user (never commit keys/)
mkdir -p keys
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out keys/skyhop_engine_key.p8 -nocrypt
openssl rsa -in keys/skyhop_engine_key.p8 -pubout -out keys/skyhop_engine_key.pub
PUB=$(grep -v "PUBLIC KEY" keys/skyhop_engine_key.pub | tr -d '\n')
printf "USE ROLE SECURITYADMIN;\nALTER USER SKYHOP_ENGINE_SVC SET RSA_PUBLIC_KEY='%s';\n" "$PUB" > sql/00b_set_key.sql

# 2. Point the scripts at your account
export SKYHOP_CONNECTION=<connection name in ~/.snowflake/connections.toml>   # optional: omit for your default connection
export SKYHOP_ACCOUNT_URL_ID=<org>-<account>      # SELECT LOWER(CURRENT_ORGANIZATION_NAME()||'-'||REPLACE(CURRENT_ACCOUNT_NAME(),'_','-'))
export SKYHOP_ACCOUNT_LOCATOR=<locator>           # SELECT CURRENT_ACCOUNT()

# 3. Build everything (needs SYSADMIN + SECURITYADMIN)
.venv/bin/python prep.py --with-setup
```

Then follow `skyhop_demo/README.md` for the live run.

## Requirements

- Snowflake account on **AWS or Azure** (Snowflake Storage for Iceberg isn't available on GCP or government regions)
- Roles: `SYSADMIN`, `SECURITYADMIN`; `ACCOUNTADMIN` for the `ACCESS_HISTORY` query
- Python 3.9+ (tested on 3.9.6)

## Cleanup

Run `skyhop_demo/sql/99_teardown.sql` and delete `skyhop_demo/keys/`.

## Licence

MIT. See `LICENSE`. All data is synthetic; SkyHop Air is fictional. Feature status labels reflect Snowflake Summit '26, so check them against current Snowflake docs.
