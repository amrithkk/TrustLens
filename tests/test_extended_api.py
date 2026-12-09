"""End-to-end HTTP tests using registered synthetic datasets and case lifecycle."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    from backend.main import app
except ImportError:
    TestClient = None
from test_datasets import HEADER, ROW, ENTITIES, SANCTIONS


@unittest.skipIf(TestClient is None, "Optional HTTP packages unavailable")
class TestExtendedAPI(unittest.TestCase):
    def test_upload_replay_and_outcome(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {
                'TRUSTLENS_DB': str(Path(directory) / 'test.db'),
                'TRUSTLENS_TOKEN_ANALYST': 'test-a',
                'TRUSTLENS_TOKEN_SUPERVISOR': 'test-s',
                'TRUSTLENS_TOKEN_RAHUL': 'test-c'}):
            client = TestClient(app)
            staff = {'Authorization': 'Bearer test-a'}
            supervisor = {'Authorization': 'Bearer test-s'}
            customer = {'Authorization': 'Bearer test-c'}
            data = {'transactions': HEADER + ROW + ROW, 'entities': ENTITIES,
                    'sanctions': SANCTIONS, 'synthetic_confirmed': True}
            self.assertEqual(client.post('/datasets', headers=customer, json=data).status_code, 403)
            result = client.post('/datasets', headers=staff, json=data)
            self.assertEqual(result.status_code, 200, result.text)
            identifier = result.json()['id']
            replay = client.post('/replay/next', headers=staff, json={'dataset_id': identifier})
            self.assertEqual(replay.status_code, 200, replay.text)
            state = replay.json()['assessment']
            txid = state['transaction_id']
            self.assertEqual(state['screenings']['receiver']['status'], 'POTENTIAL_IDENTITY_MATCH')
            self.assertTrue(client.post('/replay/next', headers=staff,
                                       json={'dataset_id': identifier}).json()['done'])
            result = client.post(f'/cases/{txid}/assign', headers=supervisor,
                                 json={'revision': 1, 'reviewer': 'analyst'})
            self.assertEqual(result.status_code, 200, result.text)
            result = client.post(f'/cases/{txid}/review', headers=staff,
                                 json={'revision': 2, 'action': 'REFER_SANCTIONS', 'reason': 'Demo'})
            self.assertEqual(result.status_code, 200, result.text)
            result = client.post(f'/cases/{txid}/outcome', headers=staff,
                                 json={'revision': 3, 'status': 'UNRESOLVED', 'reason': 'Demo'})
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()['case_status'], 'CLOSED')
