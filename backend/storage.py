"""Phases 1, 6, 7: local demo authentication and versioned SQLite snapshots."""
import json
import sqlite3
from datetime import datetime, timezone
from copy import deepcopy
from contextlib import contextmanager, closing
from .contracts import validate_assessment

# Demo identities only; API secrets are supplied by environment, never here.
ROLES={"rahul":("customer","C001"),"vijay":("customer","C002"),
       "analyst":("analyst",None),"analyst2":("analyst",None),"supervisor":("supervisor",None),"auditor":("auditor",None)}


def authorize(actor,state,allowed):
    role,owner=ROLES.get(actor,(None,None))
    if role not in allowed or (role=="customer" and owner!=state["current"]["sender_id"]):
        raise PermissionError("Access denied")
    if role == "analyst" and state.get("assigned_reviewer") not in (None, actor):
        raise PermissionError("Case assigned to another reviewer")
    return role


def view(actor,state):
    role=authorize(actor,state,{"customer","analyst","supervisor","auditor"})
    if role=="customer":
        question = state["question"]
        customer_question = {k: question[k] for k in ("id", "text", "options")} if question else None
        return {"transaction_id":state["transaction_id"],"revision":state["revision"],
                "amount_minor":state["current"]["amount_minor"],"currency":state["current"]["currency"],
                "question":customer_question,"status":state["authorized_action"] or ("SAFETY_CHECK" if state["recommendation"]["action"]!="ALLOW" else "READY")}
    # Synthetic analyst queue is shared; production requires assignment and field policy.
    result = deepcopy(state)
    if role == "auditor":
        result["question"] = None
    return result


class Store:
    def __init__(self,path):
        self.path=str(path)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS cases(
                id TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS snapshots(
                case_id TEXT NOT NULL REFERENCES cases(id), revision INTEGER NOT NULL,
                actor TEXT NOT NULL, event TEXT NOT NULL, recorded_at TEXT NOT NULL,
                payload TEXT NOT NULL, PRIMARY KEY(case_id,revision));
                CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON snapshots
                BEGIN SELECT RAISE(ABORT,'append only'); END;
                CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON snapshots
                BEGIN SELECT RAISE(ABORT,'append only'); END;
                CREATE TABLE IF NOT EXISTS access_audit(id INTEGER PRIMARY KEY, actor TEXT NOT NULL,
                    case_id TEXT NOT NULL, operation TEXT NOT NULL, outcome TEXT NOT NULL, recorded_at TEXT NOT NULL);
                PRAGMA user_version=2;''')

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path,timeout=5)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                yield db

    def latest(self,case):
        with self.connect() as db:
            row=db.execute('SELECT payload FROM snapshots WHERE case_id=? ORDER BY revision DESC LIMIT 1',(case,)).fetchone()
        if not row: raise KeyError(case)
        return json.loads(row[0])

    def save(self,state,actor,event,expected):
        # Authorization is enforced at the persistence boundary too.
        roles = {'ASSESSED': {'analyst', 'supervisor'},
                 'CLARIFIED': {'customer'}, 'REVIEW': {'analyst', 'supervisor'},
                 'OVERRIDE': {'supervisor'}, 'ASSIGNED': {'supervisor'},
                 'OUTCOME': {'analyst', 'supervisor'}}
        validate_assessment(state)
        authorize(actor, state, roles.get(event, set()))
        case=state['transaction_id']
        if case != state['current']['transaction_id']:
            raise ValueError('Transaction mismatch')
        if event == 'ASSESSED' and (state['authorized_action'] is not None or state['asked']):
            raise ValueError('Invalid initial state')
        if (event == 'ASSESSED') != (expected == 0):
            raise ValueError('Invalid initial event')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            current=db.execute('SELECT COALESCE(MAX(revision),0) FROM snapshots WHERE case_id=?',(case,)).fetchone()[0]
            if current!=expected or state['revision']!=expected+1: raise ValueError('Stale revision')
            if expected:
                previous = json.loads(db.execute(
                    'SELECT payload FROM snapshots WHERE case_id=? AND revision=?',
                    (case, expected)).fetchone()[0])
                authorize(actor, previous, roles[event])
                if previous['current'] != state['current'] or previous['config'] != state['config']:
                    raise ValueError('Historical facts or configuration changed')
                for key in ('features', 'screenings', 'paths', 'graph_metadata', 'dataset_versions'):
                    if previous.get(key) != state.get(key):
                        raise ValueError('Historical evidence context changed')
                if previous.get('case_status') == 'CLOSED':
                    raise ValueError('Case already closed')
                if event == 'CLARIFIED':
                    from .assessment import answer
                    last = state['evidence'][-1]
                    expected_state = answer(previous, expected, last['values']['question_id'],
                                            last['values']['answer'], last['as_of'])
                elif event in ('REVIEW', 'OVERRIDE'):
                    expected_state = review(actor, previous, expected, state['authorized_action'],
                                            state['outcome']['reason'], event == 'OVERRIDE')
                elif event == 'ASSIGNED':
                    expected_state = assign(actor, previous, expected, state['assigned_reviewer'])
                elif event == 'OUTCOME':
                    expected_state = record_outcome(actor, previous, expected,
                                                   state['investigation_outcome']['status'],
                                                   state['investigation_outcome']['reason'])
                else:
                    raise ValueError('Unknown transition')
                if state != expected_state:
                    raise ValueError('Snapshot differs from authorized transition')
            db.execute('INSERT OR IGNORE INTO cases VALUES (?)',(case,))
            db.execute('INSERT INTO snapshots VALUES (?,?,?,?,?,?)',(case,state['revision'],actor,event,datetime.now(timezone.utc).isoformat(),json.dumps(state,sort_keys=True,allow_nan=False)))

    def log_access(self, actor, case, operation, outcome):
        with self.connect() as db:
            db.execute('INSERT INTO access_audit(actor,case_id,operation,outcome,recorded_at) VALUES(?,?,?,?,?)',
                       (actor,case,operation,outcome,datetime.now(timezone.utc).isoformat()))

    def timeline(self,actor,case):
        authorize(actor,self.latest(case),{'analyst','supervisor','auditor'})
        with self.connect() as db:
            rows=db.execute('SELECT revision,actor,event,recorded_at,payload FROM snapshots WHERE case_id=? ORDER BY revision',(case,)).fetchall()
        return [{'revision':r,'actor':a,'event':e,'recorded_at':t,'state':json.loads(p)} for r,a,e,t,p in rows]


def review(actor,state,revision,action,reason,override=False):
    authorize(actor,state,{'supervisor'} if override else {'analyst','supervisor'})
    if revision != state['revision'] or state.get('case_status') == 'CLOSED':
        raise ValueError('Stale or closed case')
    if state['authorized_action'] is not None and (not override or state['authorized_action'] not in {'REFER_INVESTIGATION','HOLD_SIMULATED'}):
        raise ValueError('Only an eligible reversible disposition may be overridden')
    if not reason.strip(): raise ValueError('Reason required')
    if state['recommendation']['mandatory_review']:
        allowed={'REFER_SANCTIONS'}
    elif state['current']['status']!='INITIATED':
        allowed={'REFER_INVESTIGATION'}
    elif state['recommendation']['action']=='ESCALATE':
        allowed={'REFER_INVESTIGATION','CANCEL_SIMULATED','HOLD_SIMULATED'}
    elif state['recommendation']['action']=='CLARIFY':
        allowed={'REFER_INVESTIGATION'}
    else:
        allowed={'ALLOW_SIMULATED','REFER_INVESTIGATION','CANCEL_SIMULATED'}
    if action not in allowed: raise ValueError('Prohibited transition')
    s=deepcopy(state); s['revision']+=1
    s['authorized_action']=action
    s['outcome']={'disposition':action,'reason':reason,'simulated':True,'override':override}
    s['question']=None
    s['case_status']='DISPOSITION_RECORDED'
    return s


def assign(actor, state, revision, reviewer):
    """A supervisor assigns an open case to an authenticated demo analyst."""
    authorize(actor, state, {'supervisor'})
    if revision != state['revision'] or state.get('case_status') == 'CLOSED':
        raise ValueError('Stale or closed case')
    if ROLES.get(reviewer, (None,))[0] != 'analyst':
        raise ValueError('Unknown analyst')
    s = deepcopy(state)
    s['revision'] += 1
    s['assigned_reviewer'] = reviewer
    return s


def record_outcome(actor, state, revision, status, reason):
    """Record a separate explicitly simulated investigation outcome and close."""
    authorize(actor, state, {'analyst', 'supervisor'})
    if revision != state['revision'] or state.get('case_status') != 'DISPOSITION_RECORDED':
        raise ValueError('Disposition required before outcome')
    if status not in {'SIMULATED_SCAM', 'SIMULATED_LEGITIMATE', 'UNRESOLVED'} or not reason.strip():
        raise ValueError('Invalid outcome')
    if state['authorized_action'] == 'HOLD_SIMULATED':
        raise ValueError('Resolve simulated hold before closing')
    s = deepcopy(state)
    s['revision'] += 1
    s['investigation_outcome'] = {'status': status, 'reason': reason, 'simulated': True}
    s['case_status'] = 'CLOSED'
    return s
