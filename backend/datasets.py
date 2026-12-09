"""Local-only dataset registration, validation, quarantine and replay metadata."""
import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .ingestion import load, parse
from .contracts import Transaction

MAX_BYTES = 2_000_000
MAX_ROWS = 20_000
REQUIRED_TX = {"transaction_id", "timestamp", "sender_id", "receiver_id",
               "amount", "currency", "status", "description"}


def _rows(content: str, required: set[str], mapping=None):
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("CSV exceeds demo size limit")
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
    headers = reader.fieldnames or []
    if len(headers) != len(set(headers)):
        raise ValueError("Duplicate CSV headers")
    mapping = mapping or {}
    if set(mapping) - required - {"available_at"}:
        raise ValueError("Unknown target column")
    columns = {name: mapping.get(name, name) for name in required}
    if "available_at" in mapping or "available_at" in headers:
        columns["available_at"] = mapping.get("available_at", "available_at")
    if len(set(columns.values())) != len(columns) or not set(columns.values()) <= set(headers):
        raise ValueError("Missing or ambiguous required CSV columns")
    for number, row in enumerate(reader, 2):
        if number > MAX_ROWS + 1:
            raise ValueError("CSV exceeds demo row limit")
        yield number, {name: row.get(source) for name, source in columns.items()}


def _unique_rows(content, required, key):
    result = []
    seen = set()
    for number, row in _rows(content, required):
        if any(not isinstance(v, str) or not v.strip() for v in row.values()):
            raise ValueError(f"Incomplete identity record at row {number}")
        if row[key] in seen:
            raise ValueError(f"Duplicate identity record at row {number}")
        seen.add(row[key])
        result.append(row)
    return result


def prepare(transactions: str, entities: str, sanctions: str, mapping=None,
            *, trusted_ids: bool = False) -> dict[str, Any]:
    """Register only authorized synthetic data; quarantine invalid payment rows."""
    mapping = mapping or {}
    payload = json.dumps([transactions, entities, sanctions, mapping, trusted_ids], sort_keys=True)
    identifier = hashlib.sha256(payload.encode()).hexdigest()
    entity_rows = _unique_rows(entities, {"entity_id", "name"}, "entity_id")
    sanctions_rows = _unique_rows(sanctions, {"sanction_id", "entity_id", "entity_name"}, "sanction_id")
    # Never treat an unverified shared identifier namespace as authoritative.
    if not trusted_ids:
        for row in sanctions_rows:
            row["entity_id"] = "unmapped:" + row["entity_id"]
            row["trusted_identity"] = False
    entity_map = {row["entity_id"]: row["name"] for row in entity_rows}
    txs, rejected, seen = [], [], set()
    for number, row in _rows(transactions, REQUIRED_TX, mapping):
        try:
            tx = parse(row)
            Transaction.from_record(tx)
            raw_id = tx["transaction_id"]
            if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,120}", raw_id):
                raise ValueError("Unsupported transaction identifier")
            if raw_id in seen:
                raise ValueError("Duplicate transaction ID")
            seen.add(raw_id)
            tx["original_transaction_id"] = raw_id
            tx["transaction_id"] = identifier + ":" + raw_id
            tx["source_row"] = number
            tx["dataset_id"] = identifier
            txs.append(tx)
        except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            # Do not retain raw rejected payment contents.
            rejected.append({"row": number, "reason": "Invalid or duplicate payment record"})
    if not txs:
        raise ValueError("No valid transactions")
    txs.sort(key=lambda t: (t["available_at"], t["timestamp"], t["transaction_id"]))
    versions = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in
                (("transactions.csv", transactions), ("entities.csv", entities), ("sanctions.csv", sanctions))}
    return {"id": identifier, "transactions": txs, "entities": entity_map,
            "sanctions": sanctions_rows, "versions": versions, "quarantine": rejected,
            "trusted_ids": trusted_ids}


class DatasetRegistry:
    """Content-addressed datasets and a persistent replay cursor per dataset."""
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS datasets(
                id TEXT PRIMARY KEY, payload TEXT NOT NULL, registered_at TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS replay_cursors(
                dataset_id TEXT PRIMARY KEY, next_index INTEGER NOT NULL CHECK(next_index >= 0))""")

    def connect(self):
        from contextlib import closing, contextmanager

        @contextmanager
        def managed():
            with closing(sqlite3.connect(self.path, timeout=10)) as db:
                with db:
                    yield db
        return managed()

    def register(self, dataset):
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO datasets VALUES(?,?,?)",
                       (dataset["id"], json.dumps(dataset, allow_nan=False), datetime.now(timezone.utc).isoformat()))
        return self.summary(dataset)

    @staticmethod
    def summary(dataset):
        return {"id": dataset["id"], "transactions": len(dataset["transactions"]),
                "entities": len(dataset["entities"]), "sanctions": len(dataset["sanctions"]),
                "quarantine": dataset["quarantine"], "versions": dataset["versions"],
                "trusted_ids": dataset["trusted_ids"], "synthetic": True}

    def get(self, identifier):
        if identifier == "fixture":
            txs, sanctions, entities, versions = load()
            return {"id": "fixture", "transactions": txs, "sanctions": sanctions,
                    "entities": entities, "versions": versions, "quarantine": [], "trusted_ids": True}
        with self.connect() as db:
            row = db.execute("SELECT payload FROM datasets WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise KeyError(identifier)
        return json.loads(row[0])

    def list(self):
        with self.connect() as db:
            rows = db.execute("SELECT payload FROM datasets ORDER BY id").fetchall()
        return [self.summary(self.get("fixture"))] + [self.summary(json.loads(row[0])) for row in rows]

    def cursor(self, identifier):
        with self.connect() as db:
            row = db.execute("SELECT next_index FROM replay_cursors WHERE dataset_id=?", (identifier,)).fetchone()
        return row[0] if row else 0

    def advance(self, identifier, expected):
        """Compare-and-set; concurrent callers can safely retry an idempotent assessment."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO replay_cursors VALUES(?,0)", (identifier,))
            db.execute("UPDATE replay_cursors SET next_index=next_index+1 WHERE dataset_id=? AND next_index=?",
                       (identifier, expected))
        return self.cursor(identifier)
