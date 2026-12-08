from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any

def aware(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt

@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    timestamp: str
    sender_id: str
    receiver_id: str
    amount_minor: int
    currency: str
    status: str
    description: str = ""
    dataset_version: str = "synthetic-v1"
    source_ref: str = ""
    available_at: str = ""
    def __post_init__(self):
        if not all(isinstance(v, str) and v.strip() for v in (self.transaction_id, self.sender_id, self.receiver_id)):
            raise ValueError("missing identifier")
        if type(self.amount_minor) is not int or not 0 < self.amount_minor <= 2**63-1:
            raise ValueError("invalid minor units")
        if len(self.currency) != 3 or not self.currency.isascii() or not self.currency.isalpha() or not self.currency.isupper():
            raise ValueError("invalid currency")
        if self.status not in ("COMPLETED", "INITIATED", "FAILED", "CANCELLED"):
            raise ValueError("invalid status")
        ts = aware(self.timestamp)
        if self.available_at and aware(self.available_at) < ts:
            raise ValueError("availability precedes event")
    @property
    def time(self):
        return aware(self.timestamp)
    @property
    def available(self):
        return aware(self.available_at or self.timestamp)

@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    transaction_id: str
    type: str
    fact: str
    values: dict
    source_ids: tuple[str, ...]
    dataset_version: str
    algorithm_version: str
    quality: str
    as_of: str

@dataclass(frozen=True)
class Hypothesis:
    intent: str
    support_score: float
    supporting_ids: tuple[str, ...]
    contradicting_ids: tuple[str, ...]
    contributions: dict

@dataclass(frozen=True)
class Question:
    question_id: str
    prompt: str
    options: tuple[str, ...]
    utility: float

@dataclass(frozen=True)
class Decision:
    recommendation: str
    reason: str
    policy_version: str

@dataclass(frozen=True)
class Assessment:
    transaction_id: str
    revision: int
    as_of: str
    evidence: tuple[Evidence, ...]
    hypotheses: tuple[Hypothesis, ...]
    decision: Decision
    config_versions: dict
    question: Question | None = None

@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    case_id: str
    actor: str
    action: str
    revision: int
