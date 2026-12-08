"""Phases 4–6: deterministic hypotheses, questions and demo policy."""

def hypotheses(evidence,cfg):
    results=[]
    for intent, weights in cfg["weights"].items():
        contributions=[{"id":e["id"],"points":weights[e["type"]]*e["quality"]}
                       for e in evidence if weights.get(e["type"],0)]
        results.append({"intent":intent,"support":sum(c["points"] for c in contributions),
                        "supporting":[c["id"] for c in contributions if c["points"]>0],
                        "contradicting":[c["id"] for c in contributions if c["points"]<0],
                        "contributions":contributions,
                        "missing":["Independent purpose verification"] if not any(e["type"]=="VERIFIED_DEPOSIT" for e in evidence) else []})
    return sorted(results,key=lambda h:-h["support"])


def questions(evidence,hs,asked,cfg):
    # Heuristic on support scores, NOT entropy or calibrated probability.
    if len(asked)>=cfg["max_questions"]: return []
    scores={h["intent"]:h["support"] for h in hs}
    top=max(scores.values())
    unresolved={h for h,s in scores.items() if top-s<=25}
    ranked=[]
    for qid,q in cfg["questions"].items():
        if qid in asked: continue
        if not unresolved.intersection(q["targets"]): continue
        separation=len(unresolved.intersection(q["targets"]))/len(unresolved)
        # A binary official-safety answer has high decision relevance.
        utility=q["relevance"]*(0.5+0.5*separation)-q["cost"]
        if qid=="Q1" and "IMPERSONATION" in unresolved: utility+=0.25
        if utility>0: ranked.append({"id":qid,"utility":round(utility,4),"text":q["text"],"options":list(q["answers"])})
    return sorted(ranked,key=lambda q:(-q["utility"],q["id"]))


def policy(current,evidence,screenings,ranked,cfg):
    kinds={e["type"] for e in evidence}
    statuses={s["status"] for s in screenings.values()}
    mandatory=bool(statuses & {"CONFIRMED_IDENTITY_MATCH","POTENTIAL_IDENTITY_MATCH","INSUFFICIENT_INFORMATION"})
    if mandatory: action,reason="SANCTIONS_REVIEW","Identity screening requires review"
    elif "OFFICIAL_YES" in kinds: action,reason="ESCALATE","Customer reports official safety request"
    elif "AMOUNT_ANOMALY" in kinds and "NEW_BENEFICIARY" in kinds:
        if "VERIFIED_DEPOSIT" in kinds: action,reason="WARN","Verified purpose weakens deception; residual anomaly remains"
        elif ranked: action,reason="CLARIFY","Material anomaly; useful question available"
        else: action,reason="ESCALATE","Material anomaly unresolved after question budget"
    elif kinds & {"EXPOSURE","VELOCITY","FAN_IN","AMOUNT_ANOMALY"}: action,reason="WARN","Relevant signal requires contextual warning"
    elif "SPARSE_HISTORY" in kinds and current["amount_minor"]>=cfg["large_amount_minor"]: action,reason="ESCALATE","Material payment with insufficient baseline"
    else: action,reason="ALLOW","No material signal under demo policy; not a safety guarantee"
    if current["status"]=="COMPLETED" and action!="ALLOW":
        action,reason="RETROSPECTIVE_REVIEW",reason
    if current["status"]=="CANCELLED": action,reason="NO_EXECUTION","Already cancelled"
    return {"action":action,"reason":reason,"mandatory_review":mandatory,"policy_version":cfg["version"]}
