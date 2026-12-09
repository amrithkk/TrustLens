"""Phase 9: synthetic scenario comparison; not real fraud validation."""
from .ingestion import load
from .assessment import assess, answer


def evaluate(report=True):
    txs,sanctions,entities,versions=load(); current=txs[-1]
    scenarios=[('routine',False,{**current,'receiver_id':'B001','amount_minor':200000},None),
               ('reported impersonation',True,current,'YES'),
               ('legitimate large deposit',False,current,'NO'),
               ('small reported scam, no observed trigger',True,{**current,'amount_minor':500000},None)]
    counts={k:{'tp':0,'fp':0,'tn':0,'fn':0} for k in ('baseline','trustlens')}
    question_count=0
    for name,label,tx,reply in scenarios:
        s=assess(txs,tx,sanctions,entities,versions)
        # Only one scripted answer is known; never fabricate additional answers.
        if s['question'] and reply:
            s=answer(s,1,s['question']['id'],reply); question_count+=1
        flags={'baseline':tx['amount_minor']>=10000000,
               'trustlens':s['recommendation']['action']!='ALLOW'}
        for method,flag in flags.items():
            counts[method]['tp' if label and flag else 'fn' if label else 'fp' if flag else 'tn']+=1
        if report:
            print(name,flags,s['recommendation']['action'])
    if report:
        print('Synthetic intervention counts:',counts,'answered questions:',question_count)
    return counts

if __name__=='__main__': evaluate()


def extended_evaluation(repetitions=20):
    """Deterministic synthetic stress cases; latency is measured, not simulated."""
    from copy import deepcopy
    from time import perf_counter
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from .storage import Store

    if not 1 <= repetitions <= 200:
        raise ValueError("Unsupported evaluation size")
    txs, sanctions, entities, versions = load()
    current = txs[-1]
    samples = [
        ("routine", False, {"receiver_id": "B001", "amount_minor": 200000}, None),
        ("impersonation report", True, {}, "YES"),
        ("large deposit", False, {}, "NO"),
        ("small exposed payment", True, {"amount_minor": 500000}, None),
        ("ordinary established beneficiary", False, {"receiver_id": "B002", "amount_minor": 450000}, None),
        ("ambiguous large unknown beneficiary", True, {"amount_minor": 35000000}, "SKIP"),
    ]
    counts = {key: {label: 0 for label in ("tp", "fp", "tn", "fn")}
              for key in ("baseline", "trustlens")}
    questions = references = valid_references = total = interventions = reconstructed = 0
    times = []
    with TemporaryDirectory() as directory:
        store = Store(Path(directory) / "evaluation.db")
        for i in range(repetitions):
            for name, label, change, reply in samples:
                tx = {**current, **change, "transaction_id": f"EVAL-{i}-{name}"}
                start = perf_counter()
                state = assess(txs, tx, sanctions, entities, versions)
                times.append((perf_counter() - start) * 1000)
                original = deepcopy(state)
                store.save(state, "analyst", "ASSESSED", 0)
                if state["question"]:
                    questions += 1
                    if reply:
                        state = answer(state, 1, state["question"]["id"], reply)
                        store.save(state, "rahul", "CLARIFIED", 1)
                        if state["question"]:
                            questions += 1
                if store.timeline("auditor", tx["transaction_id"])[0]["state"] == original:
                    reconstructed += 1
                ids = {e["id"] for e in state["evidence"]}
                for hypothesis in state["hypotheses"]:
                    for ref in hypothesis["supporting"] + hypothesis["contradicting"]:
                        references += 1
                        valid_references += int(ref in ids)
                flags = {"baseline": tx["amount_minor"] >= 10000000,
                         "trustlens": state["recommendation"]["action"] != "ALLOW"}
                for method, flag in flags.items():
                    key = "tp" if label and flag else "fn" if label else "fp" if flag else "tn"
                    counts[method][key] += 1
                total += 1
                interventions += int(flags["trustlens"])

    def fraction(numerator, denominator):
        return numerator / denominator if denominator else None

    metrics = {}
    for method, c in counts.items():
        metrics[method] = {
            "precision": fraction(c["tp"], c["tp"] + c["fp"]),
            "recall": fraction(c["tp"], c["tp"] + c["fn"]),
            "false_positive_rate": fraction(c["fp"], c["fp"] + c["tn"]),
        }
    times.sort()
    from math import ceil
    return {"synthetic": True, "scenario_count": total, "distinct_templates": len(samples),
            "counts": counts, "rates": metrics, "questions_per_payment": questions / total,
            "intervention_rate": interventions / total,
            "evidence_reference_validity": fraction(valid_references, references),
            "audit_reconstruction_rate": reconstructed / total,
            "latency_ms": {"p50": times[ceil(.50 * total)-1], "p95": times[ceil(.95 * total)-1]},
            "limitation": "Repeated scripted synthetic templates, not independent holdout or real fraud efficacy."}
