"""Point-in-time and ingestion regression tests."""
import unittest
from backend.ingestion import load, parse
from backend.features import features
from backend.replay import replay


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.txs, self.sanctions, self.entities, self.versions = load()
        self.current = self.txs[-1]

    def test_late_and_equal_events(self):
        late = {**self.txs[0], 'available_at': self.current['timestamp']}
        tied = {**self.txs[1], 'timestamp': self.current['timestamp']}
        self.assertEqual(features([late, tied], self.current)['count'], 0)

    def test_duplicate_replay(self):
        result = list(replay(self.txs + [self.current], self.sanctions,
                             self.entities, self.versions))
        self.assertEqual(len(result), 9)
        self.assertAlmostEqual(result[-1]['features']['ratio'], 63.6942675)

    def test_bad_decimal(self):
        for amount in ('abc', '0.001', '1e99'):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                parse({**self.current, 'amount': amount})
