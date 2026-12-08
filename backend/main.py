"""Phase 8: local API. Requires approved FastAPI/Pydantic/ASGI server."""
import os
import hmac
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from .ingestion import load
from .assessment import assess, answer, counterfactual
from .storage import Store, ROLES, authorize, view, review

app=FastAPI(title='TrustLens synthetic demo')


def actor(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer '): raise HTTPException(401,'Authentication required')
    token=authorization[7:]
    matches=[name for name in ROLES if (secret:=os.getenv('TRUSTLENS_TOKEN_'+name.upper())) and hmac.compare_digest(token,secret)]
    if len(matches)!=1: raise HTTPException(401,'Invalid credentials')
    return matches[0]


def store(): return Store(os.getenv('TRUSTLENS_DB','trustlens.db'))


def handle(fn):
    try: return fn()
    except PermissionError: raise HTTPException(403,'Access denied')
    except KeyError: raise HTTPException(404,'Not found')
    except ValueError as e: raise HTTPException(409,str(e))


class Answer(BaseModel):
    revision:int=Field(ge=1)
    question_id:str
    answer:str


class Review(BaseModel):
    revision:int=Field(ge=1)
    action:str
    reason:str=Field(min_length=1,max_length=500)


@app.post('/payments/{txid}/assess')
def create(txid:str,user=Depends(actor)):
    def run():
        txs,sanctions,entities,versions=load()
        current=next((t for t in txs if t['transaction_id']==txid),None)
        if current is None: raise KeyError(txid)
        authorize(user,{'current':current},{'analyst','supervisor'})
        db=store()
        try: return view(user,db.latest(txid))
        except KeyError: pass
        s=assess(txs,current,sanctions,entities,versions)
        db.save(s,user,'ASSESSED',0)
        return view(user,s)
    return handle(run)


@app.get('/transactions/{txid}/assessment')
def get(txid:str,user=Depends(actor)):
    return handle(lambda:view(user,store().latest(txid)))


@app.post('/transactions/{txid}/clarification')
def clarify(txid:str,body:Answer,user=Depends(actor)):
    def run():
        db=store(); old=db.latest(txid); authorize(user,old,{'customer'})
        s=answer(old,body.revision,body.question_id,body.answer)
        db.save(s,user,'CLARIFIED',body.revision)
        return view(user,s)
    return handle(run)


def review_route(txid,body,user,override):
    def run():
        db=store(); old=db.latest(txid)
        s=review(user,old,body.revision,body.action,body.reason,override)
        db.save(s,user,'OVERRIDE' if override else 'REVIEW',body.revision)
        return view(user,s)
    return handle(run)


@app.post('/cases/{txid}/review')
def case_review(txid:str,body:Review,user=Depends(actor)):
    return review_route(txid,body,user,False)


@app.post('/cases/{txid}/override')
def case_override(txid:str,body:Review,user=Depends(actor)):
    return review_route(txid,body,user,True)


@app.get('/transactions/{txid}/timeline')
def timeline(txid:str,user=Depends(actor)):
    return handle(lambda:store().timeline(user,txid))


@app.get('/transactions/{txid}/graph')
def graph(txid:str,user=Depends(actor)):
    def run():
        s=store().latest(txid); authorize(user,s,{'analyst','supervisor','auditor'})
        return {'paths':s['paths'],'screenings':s['screenings']}
    return handle(run)


@app.post('/transactions/{txid}/simulate')
def simulate(txid:str,user=Depends(actor)):
    def run():
        s=store().latest(txid); authorize(user,s,{'analyst','supervisor'})
        return counterfactual(s)
    return handle(run)
