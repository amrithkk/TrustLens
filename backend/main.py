"""Phase 8: local API. Requires approved FastAPI/Pydantic/ASGI server."""
import os
import hmac
from fastapi import FastAPI, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .ingestion import load, parse, ROOT
from .datasets import DatasetRegistry, prepare, MAX_BYTES
from .evaluate import evaluate, extended_evaluation
from .assessment import assess, answer, counterfactual
from .storage import Store, ROLES, authorize, view, review, assign, record_outcome

app=FastAPI(title='TrustLens synthetic demo')
app.mount('/ui', StaticFiles(directory=ROOT / 'frontend'), name='ui')


@app.get('/', include_in_schema=False)
def index():
    return FileResponse(ROOT / 'frontend' / 'index.html')


def actor(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer '): raise HTTPException(401,'Authentication required')
    token=authorization[7:]
    matches=[name for name in ROLES if (secret:=os.getenv('TRUSTLENS_TOKEN_'+name.upper())) and hmac.compare_digest(token.encode(),secret.encode())]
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


def registry():
    return DatasetRegistry(os.getenv('TRUSTLENS_DB', 'trustlens.db'))


def assess_registered(txid, user, dataset_id='fixture'):
    authorize(user, {}, {'analyst', 'supervisor'})
    data = registry().get(dataset_id)
    txs = data['transactions']
    current = next((t for t in txs if t['transaction_id'] == txid), None)
    if current is None:
        raise KeyError(txid)
    db = store()
    try:
        return view(user, db.latest(txid))
    except KeyError:
        pass
    s = assess(txs, current, data['sanctions'], data['entities'], data['versions'])
    try:
        db.save(s, user, 'ASSESSED', 0)
    except ValueError:
        # Concurrent replay may have registered the same immutable assessment.
        return view(user, db.latest(txid))
    return view(user, s)


@app.post('/payments/{txid}/assess')
def create(txid: str, dataset_id: str = 'fixture', user=Depends(actor)):
    return handle(lambda: assess_registered(txid, user, dataset_id))


@app.get('/transactions/{txid}/assessment')
def get(txid:str,user=Depends(actor)):
    return handle(lambda: audited(user, txid, 'READ', lambda: view(user, store().latest(txid))))


@app.post('/transactions/{txid}/clarification')
def clarify(txid:str,body:Answer,user=Depends(actor)):
    def run():
        db=store(); old=db.latest(txid); authorize(user,old,{'customer'})
        s=answer(old,body.revision,body.question_id,body.answer)
        db.save(s,user,'CLARIFIED',body.revision)
        return view(user,s)
    return handle(lambda: audited(user, txid, 'CLARIFICATION', run))


def audited(user, txid, operation, fn):
    db = store()
    try:
        result = fn()
    except (PermissionError, ValueError, KeyError):
        db.log_access(user, txid, operation, 'DENIED')
        raise
    db.log_access(user, txid, operation, 'ALLOWED')
    return result


def review_route(txid,body,user,override):
    def run():
        db=store(); old=db.latest(txid)
        s=review(user,old,body.revision,body.action,body.reason,override)
        db.save(s,user,'OVERRIDE' if override else 'REVIEW',body.revision)
        return view(user,s)
    return handle(lambda: audited(user, txid, 'OVERRIDE' if override else 'REVIEW', run))


@app.post('/cases/{txid}/review')
def case_review(txid:str,body:Review,user=Depends(actor)):
    return review_route(txid,body,user,False)


@app.post('/cases/{txid}/override')
def case_override(txid:str,body:Review,user=Depends(actor)):
    return review_route(txid,body,user,True)


@app.get('/transactions/{txid}/timeline')
def timeline(txid:str,user=Depends(actor)):
    return handle(lambda: audited(user, txid, 'TIMELINE', lambda: store().timeline(user,txid)))


@app.get('/transactions/{txid}/graph')
def graph(txid:str,user=Depends(actor)):
    def run():
        s=store().latest(txid); authorize(user,s,{'analyst','supervisor','auditor'})
        return {'paths':s['paths'],'screenings':s['screenings'],'scope':s.get('graph_metadata', {})}
    return handle(lambda: audited(user, txid, 'GRAPH', run))


@app.post('/transactions/{txid}/simulate')
def simulate(txid: str, scenario: str = 'VERIFIED_DEPOSIT', user=Depends(actor)):
    def run():
        s=store().latest(txid); authorize(user,s,{'analyst','supervisor'})
        return counterfactual(s, scenario)
    return handle(lambda: audited(user, txid, 'SIMULATE', run))


class ReplayRequest(BaseModel):
    index: int | None = Field(default=None, ge=0)
    dataset_id: str = 'fixture'


def require_staff(user):
    authorize(user, {}, {'analyst', 'supervisor', 'auditor'})


@app.get('/datasets')
def datasets(user=Depends(actor)):
    def run():
        require_staff(user)
        return registry().summary(registry().get('fixture'))
    return handle(run)


@app.post('/replay/next')
def replay_next(body: ReplayRequest, user=Depends(actor)):
    def run():
        authorize(user, {}, {'analyst', 'supervisor'})
        reg = registry()
        txs = reg.get(body.dataset_id)['transactions']
        index = reg.cursor(body.dataset_id) if body.index is None else body.index
        if index >= len(txs):
            return {'done': True, 'next_index': len(txs), 'assessment': None}
        result = assess_registered(txs[index]['transaction_id'], user, body.dataset_id)
        next_index = reg.advance(body.dataset_id, index) if body.index is None else index + 1
        return {'done': False, 'next_index': next_index, 'assessment': result}
    return handle(run)


@app.get('/cases')
def cases(user=Depends(actor)):
    def run():
        require_staff(user)
        db = store()
        with db.connect() as connection:
            ids = connection.execute('SELECT id FROM cases ORDER BY id').fetchall()
        result = []
        for (txid,) in ids:
            state = db.latest(txid)
            try:
                authorize(user, state, {'analyst', 'supervisor', 'auditor'})
            except PermissionError:
                continue
            result.append({'transaction_id': txid, 'revision': state['revision'],
                           'recommendation': state['recommendation']['action'],
                           'case_status': state.get('case_status', 'OPEN'),
                           'assigned_reviewer': state.get('assigned_reviewer')})
        return result
    return handle(run)


@app.get('/metrics')
def metrics(user=Depends(actor)):
    def run():
        require_staff(user)
        return {'synthetic': True, 'scenario_count': 4, 'counts': evaluate(report=False)}
    return handle(run)


class DatasetUpload(BaseModel):
    transactions: str = Field(max_length=MAX_BYTES)
    entities: str = Field(max_length=MAX_BYTES)
    sanctions: str = Field(max_length=MAX_BYTES)
    mapping: dict[str, str] = Field(default_factory=dict)
    synthetic_confirmed: bool


@app.post('/datasets')
def register_dataset(body: DatasetUpload, user=Depends(actor)):
    def run():
        authorize(user, {}, {'analyst', 'supervisor'})
        if not body.synthetic_confirmed:
            raise ValueError('Only authorized synthetic data is permitted')
        import csv
        try:
            data = prepare(body.transactions, body.entities, body.sanctions, body.mapping)
        except csv.Error as exc:
            raise ValueError('Malformed CSV') from exc
        return registry().register(data)
    return handle(run)


@app.get('/datasets/list')
def list_datasets(user=Depends(actor)):
    return handle(lambda: (require_staff(user), registry().list())[1])


class Assignment(BaseModel):
    revision: int = Field(ge=1)
    reviewer: str


class Outcome(BaseModel):
    revision: int = Field(ge=1)
    status: str
    reason: str = Field(min_length=1, max_length=500)


@app.post('/cases/{txid}/assign')
def assign_case(txid: str, body: Assignment, user=Depends(actor)):
    def run():
        db = store()
        state = assign(user, db.latest(txid), body.revision, body.reviewer)
        db.save(state, user, 'ASSIGNED', body.revision)
        return view(user, state)
    return handle(lambda: audited(user, txid, 'ASSIGN', run))


@app.post('/cases/{txid}/outcome')
def outcome(txid: str, body: Outcome, user=Depends(actor)):
    def run():
        db = store()
        state = record_outcome(user, db.latest(txid), body.revision, body.status, body.reason)
        db.save(state, user, 'OUTCOME', body.revision)
        return view(user, state)
    return handle(lambda: audited(user, txid, 'OUTCOME', run))


@app.get('/session')
def session(user=Depends(actor)):
    return {'actor': user, 'role': ROLES[user][0]}


@app.get('/metrics/extended')
def metrics_extended(user=Depends(actor)):
    def run():
        require_staff(user)
        return extended_evaluation()
    return handle(run)


class SyntheticPayment(BaseModel):
    dataset_id: str = 'fixture'
    transaction_id: str = Field(pattern=r'^[A-Za-z0-9_.-]{1,80}$')
    timestamp: str
    sender_id: str = Field(min_length=1, max_length=120)
    receiver_id: str = Field(min_length=1, max_length=120)
    amount: str = Field(min_length=1, max_length=40)
    description: str = Field(default='', max_length=500)
    synthetic_confirmed: bool


@app.post('/payments/assess')
def assess_synthetic(body: SyntheticPayment, user=Depends(actor)):
    """Assess an explicitly simulated pending payment against registered history."""
    def run():
        authorize(user, {}, {'analyst', 'supervisor'})
        if not body.synthetic_confirmed:
            raise ValueError('Only synthetic payments permitted')
        data = registry().get(body.dataset_id)
        txid = 'SIM:' + body.dataset_id + ':' + body.transaction_id
        current = parse({'transaction_id': txid, 'timestamp': body.timestamp,
                         'sender_id': body.sender_id, 'receiver_id': body.receiver_id,
                         'amount': body.amount, 'currency': 'INR', 'status': 'INITIATED',
                         'description': body.description})
        current['dataset_id'] = body.dataset_id
        current['source_row'] = None
        current['source_kind'] = 'SYNTHETIC_SUBMISSION'
        db = store()
        try:
            old = db.latest(txid)
        except KeyError:
            old = None
        if old is not None:
            if old['current'] != current:
                raise ValueError('Conflicting synthetic transaction identifier')
            return view(user, old)
        state = assess(data['transactions'], current, data['sanctions'], data['entities'], data['versions'])
        db.save(state, user, 'ASSESSED', 0)
        return view(user, state)
    return handle(run)
