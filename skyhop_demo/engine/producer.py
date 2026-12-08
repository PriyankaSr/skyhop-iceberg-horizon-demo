"""ACT 2 — SkyHop booking engine: streams live bookings into the open Iceberg table.

Snowpipe Streaming (high-performance architecture) writes rows straight into
SKYHOP_DEVDAYS.CORE.BOOKINGS (a Snowflake-managed Iceberg v3 table). No staging copy.

    ../.venv/bin/python producer.py --rate 200 --seconds 120
"""
import argparse
import random
import time
import uuid
from datetime import date, datetime, timedelta

from snowflake.ingest.streaming import StreamingIngestClient

from horizon import ACCOUNT_LOCATOR, ACCOUNT_URL_ID, KEY_PATH, SVC_USER

ROUTES = [("SYD", "MEL", "SH101"), ("MEL", "SYD", "SH102"), ("SYD", "BNE", "SH103"),
          ("BNE", "SYD", "SH104"), ("SYD", "PER", "SH107"), ("MEL", "OOL", "SH109"),
          ("SYD", "SIN", "SH201"), ("MEL", "DPS", "SH203"), ("SYD", "NRT", "SH205")]
INTL = {"SIN", "NRT", "DPS", "AKL"}


def fake_booking():
    o, d, fno = random.choice(ROUTES)
    fdate = date.today() + timedelta(days=random.randint(0, 14))
    fare = round(random.uniform(49, 389) * (1.9 if d in INTL or o in INTL else 1), 2)
    return {
        "BOOKING_ID": str(uuid.uuid4()),
        "FLIGHT_ID": f"{fno}-{fdate:%Y%m%d}",
        "PAX_NAME": f"Live Pax{random.randint(1000, 9999)}",
        "PAX_EMAIL": f"live{random.randint(10000, 99999)}@example.com",
        "PASSPORT_NO": f"N{random.randint(1000000, 9999999)}",
        "ORIGIN": o, "DEST": d,
        "FLIGHT_DATE": fdate.isoformat(),
        "SEATS": 1,
        "FARE_AUD": fare,
        "CHANNEL": random.choice(["APP", "WEB", "WEB", "AGENT"]),
        "BOOKED_AT": datetime.utcnow().isoformat(sep=" ", timespec="microseconds"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=int, default=200, help="bookings per second")
    ap.add_argument("--seconds", type=int, default=120)
    args = ap.parse_args()

    props = {
        "account": ACCOUNT_LOCATOR,
        "url": f"https://{ACCOUNT_URL_ID}.snowflakecomputing.com:443",
        "user": SVC_USER,
        "role": "SKYHOP_INGEST",
        "authorization_type": "JWT",
        "private_key_file": str(KEY_PATH),
    }
    client = StreamingIngestClient(
        "skyhop_booking_engine", "SKYHOP_DEVDAYS", "CORE", "BOOKINGS-STREAMING", properties=props
    )
    channel, _ = client.open_channel("booking-engine-1")
    sent, start = 0, time.time()
    try:
        while time.time() - start < args.seconds:
            tick = time.time()
            for _ in range(args.rate):
                sent += 1
                channel.append_row(fake_booking(), str(sent))
            print(f"\r✈  streamed {sent:,} bookings", end="", flush=True)
            time.sleep(max(0, 1 - (time.time() - tick)))
    except KeyboardInterrupt:
        pass
    finally:
        print("\nflushing…")
        channel.close()
        client.close()
        print(f"done: {sent:,} bookings sent")


if __name__ == "__main__":
    main()
