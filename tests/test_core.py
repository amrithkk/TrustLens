import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
from backend.ingestion import load,parse
from backend.assessment import assess,answer,counterfactual
from backend.detection import screen
from backend.storage import Store,view,review


class TestCore(unittest.TestCase):
    def setUp(self):
        self.txs,self.sanctions,self.entities,self.versions=load()
        self.current=self.txs[-1]
        self.s=assess(self.txs,self.current,self.sanctions,self.entities,self.versions)

    def test_features(self):
        f=self.s['features']; self.assertEqual((f['mean_minor'],f['median_minor'],f['mad_minor']),(314000,300000,150000))
        self.assertAlmostEqual(f['ratio'],63.6942675)
        self.assertEqual(f['fan_in_24h'],2)

    def test_leakage(self):
        future={**self.current,'transaction_id':'FUTURE','timestamp':'2027-01-01T00:00:00+00:00','status':'COMPLETED'}
        other=assess(self.txs+[future],self.current,self.sanctions,self.entities,self.versions)
        self.assertEqual(self.s,other)

    def test_screening(self):
        self.assertEqual(self.s['screenings']['receiver']['status'],'NO_MATCH_IDENTIFIED')
        self.assertEqual(self.s['paths'][0]['transaction_ids'],['T006'])
        self.assertEqual(screen('S001',self.entities,self.sanctions,self.s['config'])['status'],'CONFIRMED_IDENTITY_MATCH')
        self.assertEqual(screen('OTHER',{'OTHER':'XYZ Trading Ltd'},self.sanctions,self.s['config'])['status'],'POTENTIAL_IDENTITY_MATCH')

    def test_intents(self):
        ids={e['id'] for e in self.s['evidence']}
        for h in self.s['hypotheses']:
            self.assertTrue(set(h['supporting']+h['contradicting'])<=ids)
        self.assertIn('UNKNOWN',{h['intent'] for h in self.s['hypotheses']})
        self.assertEqual(self.s['question']['id'],'Q1')
        updated=answer(self.s,1,'Q1','YES')
        self.assertEqual(updated['recommendation']['action'],'ESCALATE')
        self.assertIsNone(updated['question'])
        self.assertEqual(updated['hypotheses'][0]['intent'],'IMPERSONATION')

    def test_budget(self):
        s=answer(self.s,1,'Q1','SKIP'); s=answer(s,2,'Q2','UNSURE')
        self.assertIsNone(s['question']); self.assertEqual(s['recommendation']['action'],'ESCALATE')
        self.assertFalse(any(e['type']=='OFFICIAL_YES' for e in s['evidence']))

    def test_stale(self):
        with self.assertRaises(ValueError): answer(self.s,0,'Q1','YES')
        with self.assertRaises(ValueError): answer(self.s,1,'Q2','YES')

    def test_rbac(self):
        self.assertNotIn('screenings',view('rahul',self.s))
        with self.assertRaises(PermissionError): view('vijay',self.s)
        with self.assertRaises(PermissionError): review('rahul',self.s,1,'REFER_INVESTIGATION','x')
        with self.assertRaises(PermissionError): review('analyst',self.s,1,'REFER_INVESTIGATION','x',True)

    def test_mandatory(self):
        current={**self.current,'receiver_id':'S001'}
        s=assess(self.txs,current,self.sanctions,self.entities,self.versions)
        self.assertEqual(s['recommendation']['action'],'SANCTIONS_REVIEW'); self.assertIsNone(s['question'])
        with self.assertRaises(ValueError): review('supervisor',s,1,'ALLOW_SIMULATED','x',True)

    def test_completed(self):
        s=assess(self.txs,{**self.current,'status':'COMPLETED'},self.sanctions,self.entities,self.versions)
        self.assertEqual(s['recommendation']['action'],'RETROSPECTIVE_REVIEW'); self.assertIsNone(s['question'])

    def test_counterfactual(self):
        old=deepcopy(self.s); result=counterfactual(self.s)
        self.assertEqual(old,self.s); self.assertEqual(result['after']['action'],'WARN')

    def test_audit(self):
        with TemporaryDirectory() as d:
            db=Store(Path(d)/'x.db'); db.save(self.s,'analyst','ASSESSED',0)
            s=answer(self.s,1,'Q1','YES'); db.save(s,'rahul','CLARIFIED',1)
            with self.assertRaises(ValueError): db.save(s,'rahul','CLARIFIED',1)
            self.assertEqual(db.timeline('auditor','T009')[0]['state'],self.s)
            with self.assertRaises(PermissionError): db.timeline('rahul','T009')

    def test_bad_input(self):
        row={**self.current,'amount':'NaN'}
        with self.assertRaises(ValueError): parse(row)

    def test_routine(self):
        current={**self.current,'receiver_id':'B001','amount_minor':200000}
        s=assess(self.txs,current,self.sanctions,self.entities,self.versions)
        self.assertEqual(s['recommendation']['action'],'ALLOW'); self.assertIsNone(s['question'])
