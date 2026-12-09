"""Synthetic evaluation and independent what-if checks."""
import unittest
from copy import deepcopy
from backend.evaluate import extended_evaluation
from backend.ingestion import load
from backend.assessment import assess, counterfactual


class TestExtendedEvaluation(unittest.TestCase):
    def test_quality_metrics(self):
        result = extended_evaluation(2)
        self.assertEqual(result["scenario_count"], 12)
        self.assertEqual(result["audit_reconstruction_rate"], 1)
        self.assertEqual(result["evidence_reference_validity"], 1)
        self.assertGreaterEqual(result["latency_ms"]["p95"], result["latency_ms"]["p50"])

    def test_multiple_counterfactuals(self):
        txs, sanctions, entities, versions = load()
        state = assess(txs, txs[-1], sanctions, entities, versions)
        original = deepcopy(state)
        self.assertEqual(counterfactual(state, "OFFICIAL_YES")["after"]["action"], "ESCALATE")
        self.assertEqual(counterfactual(state)["after"]["action"], "WARN")
        self.assertEqual(state, original)
