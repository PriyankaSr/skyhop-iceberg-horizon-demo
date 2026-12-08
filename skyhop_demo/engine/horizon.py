"""Shared helpers: Horizon Iceberg REST catalog connection for external engines.

The external engine (PyIceberg here; Spark/Trino use the same endpoint) authenticates
as SKYHOP_ENGINE_SVC with a key-pair JWT, exchanged for a Horizon OAuth token scoped
to the SKYHOP_ML_ENGINE role. No Snowflake driver, no warehouse: pure Iceberg REST.
"""
import base64
import hashlib
import os
import time
from pathlib import Path

import jwt  # PyJWT
import requests
from cryptography.hazmat.primitives import serialization

HERE = Path(__file__).resolve().parent


def _required(name: str, how: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Set {name} before running ({how}). See skyhop_demo/README.md, 'Configure'.")
    return value


# <org>-<account>, lowercase, '_' -> '-':
#   SELECT LOWER(CURRENT_ORGANIZATION_NAME() || '-' || REPLACE(CURRENT_ACCOUNT_NAME(), '_', '-'));
ACCOUNT_URL_ID = _required("SKYHOP_ACCOUNT_URL_ID", "e.g. myorg-myaccount")
# SELECT CURRENT_ACCOUNT();
ACCOUNT_LOCATOR = _required("SKYHOP_ACCOUNT_LOCATOR", "SELECT CURRENT_ACCOUNT()")
SVC_USER = os.environ.get("SKYHOP_SVC_USER", "SKYHOP_ENGINE_SVC")
ROLE = os.environ.get("SKYHOP_ENGINE_ROLE", "SKYHOP_ML_ENGINE")
CATALOG = "SKYHOP_DEVDAYS"
KEY_PATH = Path(os.environ.get("SKYHOP_KEY_PATH", HERE.parent / "keys" / "skyhop_engine_key.p8"))

IRC_URI = f"https://{ACCOUNT_URL_ID}.snowflakecomputing.com/polaris/api/catalog"


def _keypair_jwt() -> str:
    key = serialization.load_pem_private_key(KEY_PATH.read_bytes(), password=None)
    pub = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    fp = "SHA256:" + base64.b64encode(hashlib.sha256(pub).digest()).decode()
    qualified = f"{ACCOUNT_LOCATOR.upper()}.{SVC_USER.upper()}"
    now = int(time.time())
    return jwt.encode(
        {"iss": f"{qualified}.{fp}", "sub": qualified, "iat": now, "exp": now + 3600},
        key,
        algorithm="RS256",
    )


def horizon_token() -> str:
    """Exchange the key-pair JWT for a Horizon IRC access token (role-scoped)."""
    r = requests.post(
        f"{IRC_URI}/v1/oauth/tokens",
        data={
            "grant_type": "client_credentials",
            "scope": f"session:role:{ROLE}",
            "client_secret": _keypair_jwt(),
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def load_horizon_catalog():
    from pyiceberg.catalog.rest import RestCatalog

    return RestCatalog(
        "horizon",
        **{
            "uri": IRC_URI,
            "warehouse": CATALOG,
            "token": horizon_token(),
            "header.X-Iceberg-Access-Delegation": "vended-credentials",
        },
    )
