"""Pure orchestrator, usable from CLI, API or unit tests."""
import json
from datetime import datetime, timezone
from copy import deepcopy
from .ingestion import ROOT
from .contracts import validate_config, Transaction
from .features import features
from .detection import screen, exposure, evidence_for
from .reasoning import hypotheses, questions, policy


def config():
    return validate_config(json.loads((ROOT / "config/settings.json").read_text(encoding="utf-8")))


def assess(txs,current,sanctions,entities,versions,cfg=None):
    cfg = validate_config(deepcopy(cfg if cfg is not None else config()))
    Transaction.from_record(current)
    f=features(txs,current)
    screenings={side:screen(current[side+"_id"],entities,sanctions,cfg) for side in ("sender","receiver")}
    graph_metadata = {}
    paths=exposure(txs,current,current["receiver_id"],sanctions,cfg,graph_metadata)
    e=evidence_for(current,f,screenings,paths,cfg,versions)
    return recalculate({"transaction_id":current["transaction_id"],"current":current,
        "features":f,"screenings":screenings,"paths":paths,"graph_metadata":graph_metadata,"evidence":e,
        "config":cfg,"dataset_versions":versions,"asked":[],"revision":1,
        "authorized_action":None,"outcome":None,"case_status":"OPEN","assigned_reviewer":None,"investigation_outcome":None})


def recalculate(state):
    s=deepcopy(state)
    s["hypotheses"]=hypotheses(s["evidence"],s["config"])
    s["confidence_basis"]={"history_count":s["features"]["count"],"independent_verification":any(e["type"]=="VERIFIED_DEPOSIT" for e in s["evidence"]),"customer_answer_count":len(s["asked"])}
    ranked=questions(s["evidence"],s["hypotheses"],s["asked"],s["config"])
    s["recommendation"]=policy(s["current"],s["evidence"],s["screenings"],ranked,s["config"])
    s["question"]=ranked[0] if ranked and s["recommendation"]["action"]=="CLARIFY" else None
    s["question_ranking"]=ranked if s["question"] else []
    return s


def answer(state,revision,qid,value,recorded_at=None):
    if revision!=state["revision"] or state["authorized_action"] is not None: raise ValueError("Stale or closed assessment")
    q=state["question"]
    if not q or qid!=q["id"] or value not in q["options"]: raise ValueError("Invalid question or answer")
    s=deepcopy(state)
    kind=s["config"]["questions"][qid]["answers"][value]
    s["revision"]+=1
    s["asked"].append(qid)
    s["evidence"].append({"id":f"{s['transaction_id']}-A{s['revision']}","type":kind,"fact":f"Customer selected {value} for {qid}","sources":[f"clarification:{qid}:{s['revision']}"],"values":{"question_id":qid,"answer":value},"quality":0.8,"as_of":recorded_at or datetime.now(timezone.utc).isoformat(),"algorithm_version":"clarification-v2","dataset_versions":s["dataset_versions"],"config_version":s["config"]["version"]})
    return recalculate(s)


def counterfactual(state, scenario="VERIFIED_DEPOSIT"):
    allowed = {"VERIFIED_DEPOSIT", "OFFICIAL_YES", "INVESTMENT_PRESSURE", "BENEFICIARY_CHANGED"}
    if scenario not in allowed:
        raise ValueError("Unsupported hypothetical evidence")
    s = deepcopy(state)
    s["evidence"].append({"id":"HYPOTHETICAL","type":scenario,"fact":"Hypothetical evidence only","quality":1.0,"sources":[],"values":{}})
    result = recalculate(s)
    return {"hypothetical":True,"scenario":scenario,"before":state["recommendation"],"after":result["recommendation"]}
