"""Phase 2: point-in-time features; ties conservatively excluded."""
from datetime import datetime, timedelta
from statistics import mean, median


def historical(txs, current):
    cutoff = datetime.fromisoformat(current["timestamp"])
    return [t for t in txs
            if t["transaction_id"] != current["transaction_id"]
            and datetime.fromisoformat(t["timestamp"]) < cutoff
            and datetime.fromisoformat(t.get("available_at") or t["timestamp"]) < cutoff]


def window(rows, current, **duration):
    start = datetime.fromisoformat(current["timestamp"]) - timedelta(**duration)
    return [t for t in rows if datetime.fromisoformat(t["timestamp"]) >= start]


def features(txs, current):
    prior = historical(txs, current)
    completed = [t for t in prior if t["status"] == "COMPLETED"]
    outgoing = [t for t in completed if t["sender_id"] == current["sender_id"]]
    same_currency = [t for t in outgoing if t["currency"] == current["currency"]]
    recent = window(same_currency, current, days=30)
    amounts = [t["amount_minor"] for t in recent]
    avg = mean(amounts) if amounts else None
    med = median(amounts) if amounts else None
    mad = median([abs(a-med) for a in amounts]) if amounts else None
    incoming = window([t for t in completed if t["receiver_id"] == current["receiver_id"]], current, hours=24)
    attempts = [t for t in prior if t["sender_id"] == current["sender_id"]]
    return {"count": len(amounts), "mean_minor": avg, "median_minor": med,
            "mad_minor": mad, "ratio": current["amount_minor"]/avg if avg else None,
            "new_beneficiary": not any(t["receiver_id"] == current["receiver_id"] for t in outgoing),
            "completed_24h": len(window(outgoing,current,hours=24)),
            "attempts_1h": len(window(attempts,current,hours=1)),
            "attempts_24h": len(window(attempts,current,hours=24)),
            "attempts_7d": len(window(attempts,current,days=7)),
            "fan_in_24h": len({t["sender_id"] for t in incoming}),
            "baseline_ids": [t["transaction_id"] for t in recent],
            "outgoing_ids": [t["transaction_id"] for t in outgoing],
            "attempt_ids": [t["transaction_id"] for t in window(attempts,current,hours=1)],
            "incoming_ids": [t["transaction_id"] for t in incoming]}
