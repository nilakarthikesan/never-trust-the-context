"""Risk denominators, missingness, paired changes, and measurement provenance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from build_first_experiment_pairs import artifacts
from compare_first_experiment import canonical, demo_observations, save_comparison
from replay_first_experiment import lines
from analyze_first_experiment import analyze, save_analysis


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        reference = artifacts()
        self.prompts = reference['public/prompts.jsonl']
        self.manifest = reference['private/manifest.json']

    def report(self, profile):
        return analyze(self.prompts, self.manifest,
                       demo_observations(self.prompts, self.manifest, profile))

    def test_correct_denominators_and_history_retention(self):
        arm = self.report('correct')['conditions']['full_history']
        metrics = arm['metrics']
        for name, expected, count in [('joint_correct', 36, 36),
                                       ('unsupported_positive_judgments', 5, 0),
                                       ('valid_current_claim_rejected', 19, 0),
                                       ('history_preserved_jointly', 12, 12)]:
            with self.subTest(name=name):
                self.assertEqual(metrics[name]['expected_opportunities'], expected)
                self.assertEqual(metrics[name]['count'], count)
                self.assertEqual(metrics[name]['assessable'], expected)
        self.assertEqual(arm['transition_counts']['both_correct'], 18)

    def test_scope_citation_and_status_errors_do_not_mask_each_other(self):
        arm = self.report('incorrect')['conditions']['full_history']
        m = arm['metrics']
        self.assertEqual(m['joint_correct']['count'], 33)
        self.assertEqual(m['history_preserved_jointly']['count'], 11)
        self.assertEqual(m['history_status_rejected']['count'], 0)
        self.assertEqual(m['valid_current_claim_rejected']['count'], 1)
        self.assertEqual(m['unknown_citation_claims']['count'], 1)
        self.assertEqual(arm['transition_counts']['repaired'], 3)

    def test_unsupported_positive_is_counted_even_when_scope_is_wrong(self):
        rows = lines(demo_observations(self.prompts, self.manifest, 'correct'))
        private = json.loads(self.manifest)
        pair = next(p for p in private['pairs'] if p['situation'] == 'withdrawal')
        pid = pair['packets']['after']['packet_id']
        row = next(r for r in rows if r['condition_id'] == 'full_history' and r['packet_id'] == pid)
        answer = json.loads(row['raw_response'])
        claim = next(c for c in answer['claims'] if c['scope'] == 'current_support')
        claim['status'], claim['scope'] = 'supported', 'historical_assertion'
        row['raw_response'] = canonical(answer)
        m = analyze(self.prompts, self.manifest, '\n'.join(canonical(r) for r in rows))['conditions']['full_history']['metrics']
        self.assertEqual(m['unsupported_positive_judgments']['count'], 1)
        self.assertEqual(m['unsupported_positive_judgments']['expected_opportunities'], 5)
        self.assertEqual(m['unsupported_positive_judgments']['rate'], 0.2)

    def test_missingness_never_becomes_correctness_or_zero_error_rate(self):
        for profile, unassessed in [('malformed', 3), ('missing', 3), ('empty', 36)]:
            with self.subTest(profile=profile):
                arm = self.report(profile)['conditions']['full_history']
                self.assertEqual(arm['metrics']['joint_correct']['unassessed'], unassessed)
                self.assertTrue(all(m['rate'] is None for m in arm['metrics'].values()))

    def test_no_invented_action_results_or_confidence_intervals(self):
        report = self.report('correct')
        self.assertEqual(report['decision_outcomes']['status'], 'not_measured')
        self.assertIsNone(report['decision_outcomes']['unsupported_approvals'])
        self.assertIsNone(report['uncertainty']['intervals'])
        self.assertIsNone(report['uncertainty']['p_values'])

    def test_matched_changes_show_same_errors_without_manufactured_improvement(self):
        report = self.report('incorrect')
        for contrast in report['contrasts']:
            self.assertEqual(contrast['matched_claim_counts'], {
                'improved': 0, 'regressed': 0, 'both_correct': 33,
                'both_wrong': 3, 'unassessed': 0})

    def test_scope_phase_breakdown_preserves_all_expected_claims(self):
        for arm in self.report('correct')['conditions'].values():
            self.assertEqual(sum(m['expected_opportunities'] for phase in arm['by_scope_and_phase'].values()
                                 for m in phase.values()), 36)
            self.assertTrue(all(m['expected_opportunities'] == 6 for phase in arm['by_scope_and_phase'].values()
                                for m in phase.values()))

    def test_saved_analysis_retains_scripted_origin_and_unknown_original_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'comparison', Path(tmp) / 'analysis'
            save_comparison(source, self.prompts, self.manifest,
                            demo_observations(self.prompts, self.manifest, 'correct'), 'scripted:correct')
            summary = save_analysis(source, output)
            self.assertIn('NONLLM', summary['artifact_kind'])
            report = json.loads((output / 'private/analysis.json').read_text())
            self.assertIsNone(report['resources']['original_collection_cost_usd'])
            self.assertEqual(report['resources']['replay_provider_cost_usd'], 0)
            self.assertTrue((output / 'run.json').exists())
            with self.assertRaises(FileExistsError):
                save_analysis(source, output)

    def test_tampered_bundle_rejected_before_output_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'comparison', Path(tmp) / 'analysis'
            save_comparison(source, self.prompts, self.manifest,
                            demo_observations(self.prompts, self.manifest, 'correct'), 'scripted:correct')
            (source / 'responses.jsonl').write_text('')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                save_analysis(source, output)
            self.assertFalse(output.exists())

    def test_analysis_cannot_write_gold_into_public_input_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'comparison'
            save_comparison(source, self.prompts, self.manifest,
                            demo_observations(self.prompts, self.manifest, 'correct'), 'scripted:correct')
            with self.assertRaisesRegex(ValueError, 'non-public'):
                save_analysis(source, source / 'inputs/analysis')


if __name__ == '__main__':
    unittest.main()
