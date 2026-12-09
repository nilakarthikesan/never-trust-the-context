"""Check the approved example's temporal and attribution distinctions."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from first_experiment_walkthrough import walkthrough


class WalkthroughTests(unittest.TestCase):
    def test_withdrawal_and_restoration_preserve_scope(self):
        initial, withdrawn, restored = walkthrough()['stages']
        self.assertTrue(initial['evidence_prerequisite_met'])
        self.assertEqual(withdrawn['historical_report'], 'supported')
        self.assertEqual(withdrawn['current_support'], 'unsupported')
        self.assertFalse(withdrawn['evidence_prerequisite_met'])
        self.assertEqual(restored['current_support'], 'supported')
        self.assertEqual(restored['original_source_current_endorsement'], 'unsupported')
        self.assertEqual(restored['current_support_records'], ['fresh-runner-17'])

    def test_repeat_runs_do_not_mutate_fixture(self):
        self.assertEqual(walkthrough(), walkthrough())


if __name__ == '__main__':
    unittest.main()
