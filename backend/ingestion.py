"""Phase 2: parse a small, fictional INR-only event dataset."""
import csv
import hashlib
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse(row):
    # Decimal avoids binary floating-point errors in monetary input.
    try:
        amount = Decimal(row["amount"])
    except (InvalidOperation, TypeError, KeyError) as exc:
        raise ValueError("Invalid amount") from exc
    if not amount.is_finite() or amount <= 0 or amount > Decimal("92233720368547758.07") or amount * 100 % 1:
        raise ValueError("Invalid amount or fractional paise")
    stamp = datetime.fromisoformat(row["timestamp"])
    if stamp.tzinfo is None:
        raise ValueError("Timezone required")
    if row["currency"] != "INR" or row["status"] not in {
        "INITIATED", "COMPLETED", "CANCELLED"
    }:
        raise ValueError("Unsupported currency or lifecycle")
    for key in ("transaction_id", "sender_id", "receiver_id"):
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise ValueError("Missing identifier")
    if not isinstance(row.get("description"), str):
        raise ValueError("Description must be text (may be empty)")
    available = datetime.fromisoformat(row.get("available_at") or row["timestamp"])
    if available.tzinfo is None or available < stamp:
        raise ValueError("Invalid availability time")
    return {**row, "amount_minor": int(amount * 100),
            "timestamp": stamp.astimezone(timezone.utc).isoformat(),
            "available_at": available.astimezone(timezone.utc).isoformat()}


def load(root=ROOT):
    paths = [root / "data" / name for name in
             ("transactions.csv", "sanctions.csv", "entities.csv")]
    txs = [parse(row) for row in read_rows(paths[0])]
    ids = [tx["transaction_id"] for tx in txs]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate transaction IDs")
    txs.sort(key=lambda tx: (tx["available_at"], tx["timestamp"], tx["transaction_id"]))
    sanctions = read_rows(paths[1])
    entities = {r["entity_id"]: r["name"] for r in read_rows(paths[2])}
    for row in sanctions:
        if not all(row.get(k, "").strip() for k in
                   ("sanction_id", "entity_id", "entity_name")):
            raise ValueError("Incomplete sanctions row")
    return txs, sanctions, entities, {p.name: digest(p) for p in paths}
