"""Phase 3: evidence, screening and bounded directed graph."""
from collections import defaultdict, deque
from difflib import SequenceMatcher
import unicodedata
from .features import historical, window


def normalize(name):
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def screen(entity_id, entities, sanctions, cfg):
    # Shared authoritative IDs are a synthetic-fixture assumption only.
    direct = [s["sanction_id"] for s in sanctions if s.get("trusted_identity", True) and s["entity_id"] == entity_id]
    if direct:
        return {"status":"CONFIRMED_IDENTITY_MATCH", "matches":direct}
    name = normalize(entities.get(entity_id, ""))
    if not name:
        return {"status":"INSUFFICIENT_INFORMATION", "matches":[]}
    candidates = [s["sanction_id"] for s in sanctions if SequenceMatcher(
        None, name, normalize(s["entity_name"])).ratio() >= cfg["fuzzy_threshold"]]
    return {"status":"POTENTIAL_IDENTITY_MATCH" if candidates else "NO_MATCH_IDENTIFIED", "matches":candidates}


def exposure(txs, current, entity, sanctions, cfg, metadata=None):
    rows = window([t for t in historical(txs,current) if t["status"]=="COMPLETED"],current,days=cfg["graph_days"])
    adj = defaultdict(list)
    for t in rows:
        adj[t["sender_id"]].append((t["receiver_id"],t["transaction_id"],t["timestamp"]))
    targets = {s["entity_id"]:s["sanction_id"] for s in sanctions if s.get("trusted_identity", True)}
    queue = deque([([entity],[],[])])
    results = []
    visits = 0
    while queue and len(results) < cfg["graph_max_paths"] and visits < 10000:
        path, ids, timestamps = queue.popleft()
        visits += 1
        if ids and path[-1] in targets:
            results.append({"path":path,"transaction_ids":ids,"timestamps":timestamps,"sanction_id":targets[path[-1]]})
            continue
        if len(ids) < cfg["graph_depth"]:
            for node, txid, stamp in adj[path[-1]]:
                if node not in path and len(queue) < 10000:
                    queue.append((path+[node],ids+[txid],timestamps+[stamp]))
    if metadata is not None:
        metadata.update({"visited": visits, "truncated": bool(queue), "depth": cfg["graph_depth"],
                         "window_days": cfg["graph_days"], "max_paths": cfg["graph_max_paths"]})
    return results


def evidence_for(current, f, screenings, paths, cfg, versions):
    records = []
    def add(kind, fact, sources, values, quality=1.0):
        records.append({"id":f"{current['transaction_id']}-E{len(records)+1:03}",
                        "type":kind,"fact":fact,"sources":sources,
                        "values":values,"quality":quality,"as_of":current["timestamp"],
                        "config_version":cfg["version"],"algorithm_version":"evidence-v2:"+kind,"dataset_versions":versions})
    txid = current["transaction_id"]
    if f["count"] < cfg["min_history"]:
        add("SPARSE_HISTORY","Insufficient baseline",f["baseline_ids"]+[txid],{"count":f["count"]})
    elif f["ratio"] > cfg["amount_ratio"]:
        add("AMOUNT_ANOMALY",f"Amount is {f['ratio']:.1f} times historical mean",f["baseline_ids"]+[txid],{"ratio":f["ratio"],"threshold":cfg["amount_ratio"],"mean_minor":f["mean_minor"],"amount_minor":current["amount_minor"]})
    if f["new_beneficiary"]:
        add("NEW_BENEFICIARY","No prior completed payment to beneficiary in available history",f["outgoing_ids"]+[txid],{"scope":"prior completed, all available history"})
    if f["attempts_1h"] >= cfg["velocity_1h"]:
        add("VELOCITY","Elevated attempt count",f["attempt_ids"]+[txid],{"count":f["attempts_1h"],"threshold":cfg["velocity_1h"]})
    if f["fan_in_24h"] >= cfg["fan_in_24h"]:
        add("FAN_IN","Elevated distinct sender count",f["incoming_ids"],{"count":f["fan_in_24h"],"threshold":cfg["fan_in_24h"]})
    add("SCREENING","Screening results, not a clearance guarantee",[txid,"sanctions.csv","entities.csv"],screenings)
    for path in paths:
        add("EXPOSURE","Historical directed path; not a sanctions designation or funds tracing proof",path["transaction_ids"]+[path["sanction_id"]],path)
    if "deposit" in current["description"].casefold():
        add("DEPOSIT_DESCRIPTION","Entered description mentions deposit",[txid],{},0.5)
    return records
