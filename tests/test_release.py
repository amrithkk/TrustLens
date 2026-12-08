"""Release smoke tests for the offline demonstration and evaluation."""
import io
import unittest
from contextlib import redirect_stdout
from backend.demo import main
from backend.evaluate import evaluate


class TestRelease(unittest.TestCase):
    def test_complete_demo(self):
        output = io.StringIO()
        with redirect_stdout(output):
            main()
        report = output.getvalue()
        for expected in ('Initial: CLARIFY Q1', 'Ratio: 63.6943',
                         'What-if: WARN', 'After answer: ESCALATE',
                         'Outcome: CANCEL_SIMULATED', "(3, 'REVIEW')"):
            self.assertIn(expected, report)

    def test_evaluation_is_reproducible(self):
        with redirect_stdout(io.StringIO()):
            result = evaluate()
        self.assertEqual(result, evaluate(report=False))
        self.assertEqual(result['baseline'], {'tp': 1, 'fp': 1, 'tn': 1, 'fn': 1})
        self.assertEqual(result['trustlens'], {'tp': 2, 'fp': 1, 'tn': 1, 'fn': 0})
