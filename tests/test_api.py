import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    from backend.main import app
except ImportError:
    TestClient=None

@unittest.skipIf(TestClient is None,'Optional approved API packages unavailable')
class TestAPI(unittest.TestCase):
    def test_workflow(self):
        with TemporaryDirectory() as d, patch.dict(os.environ,{
            'TRUSTLENS_DB':str(Path(d)/'api.db'),
            'TRUSTLENS_TOKEN_ANALYST':'test-analyst',
            'TRUSTLENS_TOKEN_RAHUL':'test-rahul',
            'TRUSTLENS_TOKEN_VIJAY':'test-vijay',
            'TRUSTLENS_TOKEN_AUDITOR':'test-auditor'}):
            client=TestClient(app)
            def h(role): return {'Authorization':'Bearer test-'+role}
            self.assertEqual(client.post('/payments/T009/assess').status_code,401)
            r=client.post('/payments/T009/assess',headers=h('analyst'))
            self.assertEqual(r.status_code,200); self.assertEqual(r.json()['question']['id'],'Q1')
            self.assertEqual(client.get('/transactions/T009/assessment',headers=h('vijay')).status_code,403)
            r=client.get('/transactions/T009/assessment',headers=h('rahul'))
            self.assertNotIn('evidence',r.json())
            data={'revision':1,'question_id':'Q1','answer':'YES'}
            self.assertEqual(client.post('/transactions/T009/clarification',headers=h('rahul'),json=data).status_code,200)
            self.assertEqual(client.post('/transactions/T009/clarification',headers=h('rahul'),json=data).status_code,409)
            self.assertEqual(client.post('/cases/T009/review',headers=h('analyst'),json={'revision':2,'action':'CANCEL_SIMULATED','reason':'Synthetic scenario'}).status_code,200)
            self.assertEqual(len(client.get('/transactions/T009/timeline',headers=h('auditor')).json()),3)
