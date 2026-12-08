"""Pre-talk prep / reset for the SkyHop demo. Runs the SQL files and the ML job in order.

    cd skyhop_demo && .venv/bin/python prep.py            # full reset (keeps roles/users)
    .venv/bin/python prep.py --file sql/03_act3_govern.sql  # run a single file

Uses a connection from ~/.snowflake/connections.toml: set SKYHOP_CONNECTION to its name,
or leave it unset to use your default connection.
After a full reset, policies are NOT applied: Act 3 applies them live.
"""
import argparse
import os
import subprocess
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import snowflake.connector  # noqa: E402

HERE = Path(__file__).resolve().parent
CONN = os.environ.get("SKYHOP_CONNECTION") or None  # None = default connection


def run_sql(conn, path: Path, stop_at: str = None):
    sql = path.read_text()
    if stop_at and stop_at in sql:
        sql = sql.split(stop_at)[0]
    print(f"\n=== {path.name} ===")
    last = None
    for cur in conn.execute_string(sql, remove_comments=True):
        last = cur
    if last is not None and last.description:
        cols = [d[0] for d in last.description]
        for row in last.fetchall()[:10]:
            print("  ", dict(zip(cols, row)))


def run_ml_job():
    print("\n=== engine/ml_job.py ===")
    subprocess.run([sys.executable, "-W", "ignore", "ml_job.py"], cwd=HERE / "engine", check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="run a single SQL file")
    ap.add_argument("--with-setup", action="store_true", help="also run 00_setup.sql + 00b_set_key.sql")
    args = ap.parse_args()

    conn = snowflake.connector.connect(connection_name=CONN) if CONN else snowflake.connector.connect()
    try:
        if args.file:
            run_sql(conn, HERE / args.file)
            return
        if args.with_setup:
            run_sql(conn, HERE / "sql/00_setup.sql")
            run_sql(conn, HERE / "sql/00b_set_key.sql")
        run_sql(conn, HERE / "sql/02_seed_data.sql")          # rebuild data (detaches policies)
        run_sql(conn, HERE / "sql/04_prebuild_products.sql")  # stream + dynamic Iceberg table
        run_ml_job()                                           # features table must exist for the SV
        run_sql(conn, HERE / "sql/06_act6_ai.sql", stop_at="-- ---------- PART B")  # SV + agent
        conn.cursor().execute("USE ROLE SYSADMIN")
        conn.cursor().execute("DROP TABLE IF EXISTS SKYHOP_DEVDAYS.CORE.BOOKING_ANCILLARIES")  # Act 1 recreates it
        print("\n✔ Reset complete. Live order: Act 1 → 2 (producer.py) → 3 → 4 (ml_job.py) → 5 → 6")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
