"""Runtime contracts shared by ingestion, reasoning and persistence."""
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Transaction:
    """Validated observed payment event; amounts are integer paise."""
    transaction_id: str
    timestamp: str
    sender_id: str
    receiver_id: str
    amount_minor: int
    currency: str
    status: str

    @classmethod
    def from_record(cls, row: dict[str, Any]) -> "Transaction":
        obj = cls(**{key: row[key] for key in cls.__dataclass_fields__})
        for value in (obj.transaction_id, obj.sender_id, obj.receiver_id):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing identifier")
        if type(obj.amount_minor) is not int or not 0 < obj.amount_minor < 2**63:
            raise ValueError("Invalid amount")
        if obj.currency != "INR" or obj.status not in {"INITIATED", "COMPLETED", "CANCELLED"}:
            raise ValueError("Unsupported currency or status")
        if datetime.fromisoformat(obj.timestamp).utcoffset() is None:
            raise ValueError("Timezone required")
        return obj


def validate_config(cfg: dict) -> dict:
    """Reject invalid rule thresholds and inconsistent intent/question mappings."""
    def number(key, low, high, integer=False):
        value = cfg.get(key)
        if type(value) not in ((int,) if integer else (int, float)) or not low <= value <= high:
            raise ValueError("Invalid configuration: " + key)

    if not isinstance(cfg.get("version"), str) or not cfg["version"]:
        raise ValueError("Configuration version required")
    for key in ("min_history", "velocity_1h", "fan_in_24h", "graph_days", "graph_max_paths"):
        number(key, 1, 10000, True)
    number("graph_depth", 1, 5, True)
    number("max_questions", 0, 2, True)
    number("amount_ratio", 1, 1000000)
    number("fuzzy_threshold", 0, 1)
    number("large_amount_minor", 1, 2**63-1, True)
    weights = cfg.get("weights")
    if not isinstance(weights, dict) or "UNKNOWN" not in weights or len(weights) < 3:
        raise ValueError("Intent taxonomy required")
    for intent, mapping in weights.items():
        if not isinstance(mapping, dict) or any(type(v) not in (int, float) or not -100 <= v <= 100 for v in mapping.values()):
            raise ValueError("Invalid weights: " + intent)
    for qid, question in cfg["questions"].items():
        if not question["text"] or not set(question["targets"]) <= set(weights):
            raise ValueError("Invalid question: " + qid)
        if not {"SKIP", "UNSURE"} <= set(question["answers"]):
            raise ValueError("Question must allow uncertainty")
        if any(not 0 <= question[k] <= 1 for k in ("relevance", "cost")):
            raise ValueError("Invalid question utility")
    return cfg


def validate_assessment(state: dict) -> None:
    """Check invariants before persisting a decision snapshot."""
    tx = Transaction.from_record(state["current"])
    if tx.transaction_id != state["transaction_id"] or type(state["revision"]) is not int or state["revision"] < 1:
        raise ValueError("Invalid assessment identity")
    validate_config(state["config"])
    ids = [e["id"] for e in state["evidence"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate evidence ID")
    for evidence in state["evidence"]:
        if not evidence["sources"] or not 0 <= evidence["quality"] <= 1:
            raise ValueError("Invalid evidence provenance")
    for hypothesis in state["hypotheses"]:
        if not set(hypothesis["supporting"] + hypothesis["contradicting"]) <= set(ids):
            raise ValueError("Unresolved evidence reference")
    if len(state["asked"]) != len(set(state["asked"])) or len(state["asked"]) > state["config"]["max_questions"]:
        raise ValueError("Question budget exceeded")
