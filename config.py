"""
Configurare comună Recombee.

Cheile NU se țin în cod. Se citesc din variabile de mediu sau din fișierul
local `.env` (ignorat de Git). Vezi `.env.example`.
"""

import os
from pathlib import Path

from recombee_api_client.api_client import RecombeeClient, Region


def _load_dotenv(path: Path) -> None:
    """Încarcă perechi KEY=VALUE din .env fără dependențe externe."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(Path(__file__).resolve().parent / ".env")

RECOMBEE_DB_ID = os.getenv("RECOMBEE_DB_ID", "dinematch-dev")
RECOMBEE_PRIVATE_TOKEN = os.getenv("RECOMBEE_PRIVATE_TOKEN", "").strip()


def get_client() -> RecombeeClient:
    if not RECOMBEE_PRIVATE_TOKEN or RECOMBEE_PRIVATE_TOKEN == "REDACTED":
        raise SystemExit(
            "Lipsește RECOMBEE_PRIVATE_TOKEN.\n"
            "Copiază .env.example în .env și pune acolo cheia din Recombee Admin UI "
            "(Settings → API ID & Tokens)."
        )
    return RecombeeClient(RECOMBEE_DB_ID, RECOMBEE_PRIVATE_TOKEN, region=Region.EU_WEST)
