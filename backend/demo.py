"""Offline demo using only Python standard library."""
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from .ingestion import load
from .assessment import assess, answer, counterfactual
from .storage import Store, review


def main():
    txs,sanctions,entities,versions=load()
    with TemporaryDirectory() as folder:
        db=Store(Path(folder)/'demo.db')
        # Replay each row using only the prefix already available.
        history=[]
        for current in txs:
            s=assess(history,current,sanctions,entities,versions)
            db.save(s,'analyst','ASSESSED',0)
            history.append(current) # Observed events only; never synthetic dispositions.
        s=db.latest('T009')
        print('Initial:',s['recommendation']['action'],s['question']['id'])
        print('Mean / median / MAD (paise):',s['features']['mean_minor'],s['features']['median_minor'],s['features']['mad_minor'])
        print('Ratio:',round(s['features']['ratio'],4))
        print('Exposure:',json.dumps(s['paths']))
        print('What-if:',counterfactual(s)['after']['action'])
        s=answer(s,1,'Q1','YES'); db.save(s,'rahul','CLARIFIED',1)
        print('After answer:',s['recommendation']['action'])
        s=review('analyst',s,2,'CANCEL_SIMULATED','Fictional customer voluntarily cancelled after specialist contact')
        db.save(s,'analyst','REVIEW',2)
        print('Outcome:',s['authorized_action'])
        print('Timeline:',[(e['revision'],e['event']) for e in db.timeline('auditor','T009')])


if __name__=='__main__': main()
