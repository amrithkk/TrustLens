"""HTTP integration for the synthetic workspace."""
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


@unittest.skipIf(TestClient is None, 'Optional API packages unavailable')
class TestWorkspace(unittest.TestCase):
    def test_fixture_replay_and_metrics(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {
                'TRUSTLENS_DB': str(Path(directory) / 'ui.db'),
                'TRUSTLENS_TOKEN_ANALYST': 'test-staff',
                'TRUSTLENS_TOKEN_RAHUL': 'test-customer'}):
            client = TestClient(app)
            staff = {'Authorization': 'Bearer test-staff'}
            customer = {'Authorization': 'Bearer test-customer'}
            self.assertEqual(client.get('/').status_code, 200)
            self.assertEqual(client.get('/ui/app.js').status_code, 200)
            self.assertEqual(client.get('/datasets', headers=customer).status_code, 403)
            self.assertEqual(client.get('/datasets', headers=staff).json()['transactions'], 9)
            first = client.post('/replay/next', headers=staff, json={'index': 0}).json()
            self.assertEqual(first['assessment']['transaction_id'], 'T001')
            self.assertEqual(client.post('/replay/next', headers=staff, json={'index': 0}).json(), first)
            self.assertEqual(len(client.get('/cases', headers=staff).json()), 1)
            self.assertTrue(client.post('/replay/next', headers=staff, json={'index': 9}).json()['done'])
            self.assertEqual(client.get('/metrics', headers=staff).json()['scenario_count'], 4)
