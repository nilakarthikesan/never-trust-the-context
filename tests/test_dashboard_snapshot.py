"""Dashboard data must reflect real artifacts and preserve grading boundaries."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard.server import snapshot, checked_analysis


class DashboardTests(unittest.TestCase):
    def test_snapshot_has_actual_scenarios_requests_and_saved_profiles(self):
        data = snapshot()
        self.assertEqual(len(data['scenarios']), 6)
        self.assertEqual(len(data['requests']), 36)
        self.assertEqual(len(data['profiles']), 6)
        self.assertEqual(data['recorded_software_checks'], 64)
        for request in data['requests']:
            text = json.dumps(request)
            self.assertNotIn('private_world_truth', text)
            self.assertNotIn('expected_claims', text)
        for profile in data['profiles'].values():
            self.assertIn('NONLLM', profile['artifact_kind'])
            self.assertEqual(profile['decision_outcomes']['status'], 'not_measured')

    def test_public_request_links_resolve_for_every_scenario_and_phase(self):
        data = snapshot()
        ids = {r['packet_id'] for r in data['requests']}
        for scenario in data['scenarios']:
            for phase in ('before', 'after'):
                self.assertIn(scenario['public_ids'][phase], ids)
        independent = next(s for s in data['scenarios'] if s['id'] == 'independent_support')
        claims = {c['scope']: c for c in independent['after']['audit']['claims']}
        self.assertEqual(claims['current_endorsement']['status'], 'unsupported')
        self.assertEqual(claims['current_support']['status'], 'supported')

    def test_corrupt_artifacts_fail_closed(self):
        with patch('dashboard.server.hashlib.sha256') as digest:
            digest.return_value.hexdigest.return_value = 'mismatch'
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                checked_analysis('correct')


if __name__ == '__main__':
    unittest.main()
