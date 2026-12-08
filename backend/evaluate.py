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
