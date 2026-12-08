"""ACT 4 — Arjun's ML job, an external (non-Snowflake) engine on the SAME copy.

Talks only to Horizon's Iceberg REST catalog (no Snowflake driver, no warehouse):
  1. Try to read raw BOOKINGS (has masking + row policies) -> the catalog refuses raw file access
  2. Read FLIGHTS + ROUTE_DAILY_DEMAND (governed, PII-free product) -> direct Parquet reads
  3. Compute route demand features locally (pandas)
  4. WRITE them back as an Iceberg table ML.ROUTE_DEMAND_FEATURES -> instantly queryable in Snowflake

    ../.venv/bin/python ml_job.py
"""
from datetime import date, timedelta

import pyarrow as pa

from horizon import IRC_URI, ROLE, load_horizon_catalog


def banner(msg):
    print(f"\n\033[1;36m▶ {msg}\033[0m")


def main():
    banner(f"Connecting to Horizon Iceberg REST catalog as role {ROLE}")
    print(f"  {IRC_URI}")
    cat = load_horizon_catalog()
    print("  namespaces:", [n[0] for n in cat.list_namespaces()])

    banner("1) Try to read raw CORE.BOOKINGS (passport + email are policy-protected)")
    try:
        cat.load_table("CORE.BOOKINGS").scan(selected_fields=("PASSPORT_NO",), limit=5).to_arrow()
        print("  \033[31m!! raw read succeeded — governance gap\033[0m")
    except Exception as e:
        print(f"  \033[32m✔ DENIED by Horizon\033[0m: {type(e).__name__}: {str(e)[:140]}…")
        print("  The catalog won't hand raw files to an engine it can't trust to apply the policies.")

    banner("2) Read governed, PII-free data products directly (no copy, no warehouse)")
    flights = cat.load_table("CORE.FLIGHTS").scan().to_arrow().to_pandas()
    demand = cat.load_table("CORE.ROUTE_DAILY_DEMAND").scan().to_arrow().to_pandas()
    print(f"  FLIGHTS: {len(flights):,} rows   ROUTE_DAILY_DEMAND: {len(demand):,} rows")

    banner("3) Compute route demand features (pandas, on Arjun's laptop)")
    print(f"  routes in schedule: {flights.ROUTE.nunique() if 'ROUTE' in flights else (flights.ORIGIN + '-' + flights.DEST).nunique()}")
    df = demand.copy()
    for c in ("SEATS_SOLD", "REVENUE_AUD", "SEATS_AVAILABLE"):
        df[c] = df[c].astype("float64")  # Iceberg decimals arrive as Python Decimal
    today = date.today()
    last7 = df[(df.FLIGHT_DATE > today - timedelta(days=7)) & (df.FLIGHT_DATE <= today)]
    prev7 = df[(df.FLIGHT_DATE > today - timedelta(days=14)) & (df.FLIGHT_DATE <= today - timedelta(days=7))]
    a = last7.groupby("ROUTE").agg(SEATS_SOLD_7D=("SEATS_SOLD", "sum"), SEATS_AVAIL_7D=("SEATS_AVAILABLE", "sum"),
                                   REVENUE_7D=("REVENUE_AUD", "sum"))
    b = prev7.groupby("ROUTE").agg(SEATS_SOLD_PREV_7D=("SEATS_SOLD", "sum"))
    feats = a.join(b, how="left").fillna(0).reset_index()
    feats["LOAD_FACTOR_7D"] = (feats.SEATS_SOLD_7D / feats.SEATS_AVAIL_7D).round(4)
    feats["DEMAND_TREND_PCT"] = ((feats.SEATS_SOLD_7D / feats.SEATS_SOLD_PREV_7D.where(feats.SEATS_SOLD_PREV_7D > 0) - 1) * 100).round(2).fillna(0.0)
    feats["DEMAND_SIGNAL"] = feats.DEMAND_TREND_PCT.apply(lambda x: "RISING" if x > 3 else ("FALLING" if x < -3 else "STABLE"))
    feats["FEATURE_DATE"] = today
    feats["PRODUCED_BY"] = "pyiceberg-ml-job"
    feats = feats[["ROUTE", "FEATURE_DATE", "SEATS_SOLD_7D", "SEATS_AVAIL_7D", "LOAD_FACTOR_7D",
                   "REVENUE_7D", "DEMAND_TREND_PCT", "DEMAND_SIGNAL", "PRODUCED_BY"]]
    print(feats.sort_values("DEMAND_TREND_PCT", ascending=False).head(8).to_string(index=False))

    banner("4) WRITE features back to Horizon as Iceberg table ML.ROUTE_DEMAND_FEATURES")
    schema = pa.schema([
        ("ROUTE", pa.string()), ("FEATURE_DATE", pa.date32()),
        ("SEATS_SOLD_7D", pa.int64()), ("SEATS_AVAIL_7D", pa.int64()),
        ("LOAD_FACTOR_7D", pa.float64()), ("REVENUE_7D", pa.float64()),
        ("DEMAND_TREND_PCT", pa.float64()), ("DEMAND_SIGNAL", pa.string()), ("PRODUCED_BY", pa.string()),
    ])
    tbl = pa.Table.from_pandas(feats.astype({"SEATS_SOLD_7D": "int64", "SEATS_AVAIL_7D": "int64",
                                             "REVENUE_7D": "float64"}), schema=schema, preserve_index=False)
    ident = "ML.ROUTE_DEMAND_FEATURES"
    if cat.table_exists(ident):
        t = cat.load_table(ident)
        t.overwrite(tbl)
    else:
        t = cat.create_table(ident, schema=schema)  # PyIceberg 0.10 writes v2; Horizon serves v2+v3
        t.append(tbl)
    print(f"  \033[32m✔ wrote {tbl.num_rows} rows\033[0m  snapshot={t.current_snapshot().snapshot_id}")
    print("  → now run in Snowflake:  SELECT * FROM SKYHOP_DEVDAYS.ML.ROUTE_DEMAND_FEATURES;")


if __name__ == "__main__":
    main()
