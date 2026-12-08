"""Phase 8: local API. Requires approved FastAPI/Pydantic/ASGI server."""
import os
import hmac
from fastapi import FastAPI, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .ingestion import load, ROOT
from .evaluate import evaluate
from .assessment import assess, answer, counterfactual
from .storage import Store, ROLES, authorize, view, review

app=FastAPI(title='TrustLens synthetic demo')
app.mount('/ui', StaticFiles(directory=ROOT / 'frontend'), name='ui')


@app.get('/', include_in_schema=False)
def index():
    return FileResponse(ROOT / 'frontend' / 'index.html')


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


class ReplayRequest(BaseModel):
    index: int = Field(ge=0)


def require_staff(user):
    authorize(user, {}, {'analyst', 'supervisor', 'auditor'})


@app.get('/datasets')
def datasets(user=Depends(actor)):
    def run():
        require_staff(user)
        txs, sanctions, entities, versions = load()
        return {'synthetic': True, 'transactions': len(txs), 'sanctions': len(sanctions),
                'entities': len(entities), 'versions': versions}
    return handle(run)


@app.post('/replay/next')
def replay_next(body: ReplayRequest, user=Depends(actor)):
    def run():
        authorize(user, {}, {'analyst', 'supervisor'})
        txs, _, _, _ = load()
        if body.index >= len(txs):
            return {'done': True, 'next_index': len(txs), 'assessment': None}
        result = create(txs[body.index]['transaction_id'], user)
        return {'done': False, 'next_index': body.index + 1, 'assessment': result}
    return handle(run)


@app.get('/cases')
def cases(user=Depends(actor)):
    def run():
        require_staff(user)
        db = store()
        with db.connect() as connection:
            ids = connection.execute('SELECT id FROM cases ORDER BY id').fetchall()
        return [{'transaction_id': txid, 'revision': (state := db.latest(txid))['revision'],
                 'recommendation': state['recommendation']['action']} for (txid,) in ids]
    return handle(run)


@app.get('/metrics')
def metrics(user=Depends(actor)):
    def run():
        require_staff(user)
        return {'synthetic': True, 'scenario_count': 4, 'counts': evaluate(report=False)}
    return handle(run)
