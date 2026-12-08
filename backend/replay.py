"""Replay observed events without treating simulated actions as history."""
from collections.abc import Iterator
from datetime import datetime
from .assessment import assess


def replay(transactions, sanctions, entities, versions) -> Iterator[dict]:
    """Yield assessments in availability order; repeated identical IDs are ignored."""
    history = []
    seen = {}
    ordered = sorted(transactions, key=lambda t: (
        datetime.fromisoformat(t.get('available_at') or t['timestamp']),
        datetime.fromisoformat(t['timestamp']), t['transaction_id']))
    for current in ordered:
        txid = current['transaction_id']
        if txid in seen:
            if seen[txid] != current:
                raise ValueError('Conflicting transaction ID')
            continue
        result = assess(history, current, sanctions, entities, versions)
        seen[txid] = current.copy()
        history.append(current)
        yield result
