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
                        "missing":[cfg.get("intent_missing", {}).get(intent, "Independent purpose verification")] if not any(e["type"]=="VERIFIED_DEPOSIT" and intent=="DEPOSIT" for e in evidence) else [],
                        "explanation":f"{intent}: weighted supporting and contradicting evidence; score is not probability"})
    return sorted(results,key=lambda h:(-h["support"], h["intent"]))


def questions(evidence,hs,asked,cfg):
    # Heuristic on support scores, NOT entropy or calibrated probability.
    if len(asked)>=cfg["max_questions"]: return []
    scores={h["intent"]:h["support"] for h in hs}
    top=max(scores.values())
    unresolved={h for h,s in scores.items() if top-s<=cfg.get("policy", {}).get("unresolved_margin", 25)}
    kinds = {e["type"] for e in evidence}
    ranked=[]
    for qid,q in cfg["questions"].items():
        if qid in asked: continue
        if not set(q.get("requires", [])) <= kinds: continue
        if not unresolved.intersection(q["targets"]): continue
        separation=len(unresolved.intersection(q["targets"]))/len(unresolved)
        # A binary official-safety answer has high decision relevance.
        utility=q["relevance"]*(0.5+0.5*separation)-q["cost"]-q.get("privacy_cost", 0)
        if qid=="Q1" and "IMPERSONATION" in unresolved: utility+=cfg.get("policy", {}).get("official_relevance_bonus", 0.25)
        if utility>0: ranked.append({"id":qid,"utility":round(utility,4),"text":q["text"],"options":sorted(q["answers"]), "reason":"Separates unresolved hypotheses with positive decision utility"})
    return sorted(ranked,key=lambda q:(-q["utility"],q["id"]))


def policy(current,evidence,screenings,ranked,cfg):
    kinds={e["type"] for e in evidence}
    statuses={s["status"] for s in screenings.values()}
    mandatory=bool(statuses & {"CONFIRMED_IDENTITY_MATCH","POTENTIAL_IDENTITY_MATCH","INSUFFICIENT_INFORMATION"})
    if mandatory: action,reason="SANCTIONS_REVIEW","Identity screening requires review"
    elif kinds & set(cfg.get("policy", {}).get("strong_signals", ["OFFICIAL_YES"])): action,reason="ESCALATE","Customer reports a high-concern deception signal"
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
    return {"action":action,"reason":reason,"mandatory_review":mandatory,"policy_version":cfg["version"],
            "required_referral":"REFER_SANCTIONS" if mandatory else None,
            "consequences":{"amount_minor":current["amount_minor"],"reversibility":"UNKNOWN",
                            "interaction":"ONE_QUESTION" if action=="CLARIFY" else "NONE"}}
