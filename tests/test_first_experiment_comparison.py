"""Condition isolation and honest comparisons of scripted/imported responses."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from build_first_experiment_pairs import artifacts
from replay_first_experiment import lines, request_for
from compare_first_experiment import (CONDITIONS, canonical, compare, comparison_request,
                                      demo_observations, export_requests, recover_view,
                                      request_records, save_comparison, sha)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        reference = artifacts()
        self.prompts = reference['public/prompts.jsonl']
        self.manifest = reference['private/manifest.json']

    def test_views_preserve_all_public_facts_and_only_checklist_differs(self):
        for packet in lines(self.prompts):
            a, b, c = [comparison_request(packet, condition) for condition in CONDITIONS]
            self.assertEqual(a['messages'], request_for(packet)['messages'])
            self.assertEqual(recover_view(b['messages'][1]['content']), packet)
            self.assertEqual(b['messages'][1]['content'], c['messages'][1]['content'])
            self.assertEqual(a['messages'][0], b['messages'][0])
            self.assertTrue(c['messages'][0]['content'].startswith(b['messages'][0]['content']))

    def test_36_unique_sessions_and_hashed_requests(self):
        records = request_records(self.prompts)
        self.assertEqual(len(records), 36)
        self.assertEqual(len({r['request']['session_id'] for r in records}), 36)
        for r in records:
            self.assertEqual(r['request_sha256'], sha(canonical(r['request'])))
            self.assertEqual(len(r['request']['messages']), 2)

    def test_private_top_level_fields_rejected(self):
        packet = lines(self.prompts)[0]
        for key in ('expected_claims', 'private_world_truth', 'situation'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                comparison_request(dict(packet, **{key: 'private'}), 'rereading')

    def test_identical_scripted_answers_have_no_manufactured_method_effect(self):
        for profile in ('correct', 'incorrect'):
            report = compare(self.prompts, self.manifest, demo_observations(self.prompts, self.manifest, profile))
            for contrast in report['contrasts']:
                self.assertEqual(contrast['joint_accuracy_difference_right_minus_left'], 0)
                self.assertEqual(contrast['matched_valid_packets'], 12)
            self.assertEqual(report['planned_claim_judgments'], 108)

    def test_incomplete_profiles_keep_failures_and_withhold_differences(self):
        for profile in ('malformed', 'missing', 'empty'):
            report = compare(self.prompts, self.manifest, demo_observations(self.prompts, self.manifest, profile))
            self.assertTrue(all(c['joint_accuracy_difference_right_minus_left'] is None for c in report['contrasts']))
            for arm in report['conditions'].values():
                self.assertFalse(arm['complete'])

    def test_swapped_condition_wrong_hash_unknown_and_duplicate_rejected(self):
        rows = lines(demo_observations(self.prompts, self.manifest, 'correct'))
        variants = [rows + [rows[0]], [dict(rows[0], condition_id='other')],
                    [dict(rows[0], condition_id='rereading')],
                    [dict(rows[0], request_sha256='wrong')]]
        for changed in variants:
            with self.assertRaises(ValueError):
                compare(self.prompts, self.manifest, '\n'.join(canonical(r) for r in changed))

    def test_one_condition_can_be_incomplete_without_hiding_other_results(self):
        rows = lines(demo_observations(self.prompts, self.manifest, 'correct'))[1:]
        report = compare(self.prompts, self.manifest, '\n'.join(canonical(r) for r in rows))
        self.assertEqual(report['conditions']['full_history']['coverage']['missing'], 1)
        self.assertTrue(report['conditions']['rereading']['complete'])
        self.assertFalse(report['contrasts'][0]['complete'])
        self.assertTrue(report['contrasts'][1]['complete'])

    def test_nonzero_contrast_from_an_injected_answer_is_measured(self):
        rows = lines(demo_observations(self.prompts, self.manifest, 'correct'))
        changed = next(r for r in rows if r['condition_id'] == 'support_checking')
        answer = json.loads(changed['raw_response'])
        answer['claims'][0]['status'] = 'unsupported'
        changed['raw_response'] = canonical(answer)
        report = compare(self.prompts, self.manifest, '\n'.join(canonical(r) for r in rows))
        contrast = report['contrasts'][1]
        self.assertAlmostEqual(contrast['joint_accuracy_difference_right_minus_left'], -1 / 36)
        self.assertEqual(contrast['packets'][0]['right_minus_left_joint_correct'], -1)

    def test_public_export_never_loads_private_labels(self):
        with tempfile.TemporaryDirectory() as tmp, patch('compare_first_experiment.load_inputs', side_effect=AssertionError('Private read')):
            output = Path(tmp) / 'public-export'
            export_requests(output, self.prompts)
            self.assertEqual({p.name for p in output.iterdir()}, {'requests.jsonl', 'configuration.json'})
            self.assertNotIn('expected_claims', (output / 'requests.jsonl').read_text())

    def test_saved_comparison_preserves_origin_inputs_and_hashes(self):
        raw = demo_observations(self.prompts, self.manifest, 'correct')
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run'
            report = save_comparison(output, self.prompts, self.manifest, raw, 'scripted:correct')
            self.assertIn('NONLLM', report['artifact_kind'])
            self.assertEqual((output / 'responses.jsonl').read_text(), raw)
            run = json.loads((output / 'run.json').read_text())
            self.assertFalse(run['configuration']['provider_contacted'])
            self.assertIsNone(run['configuration']['shared_model_snapshot'])
            for relative, expected in run['file_sha256'].items():
                self.assertEqual(sha((output / relative).read_text()), expected)
            with self.assertRaises(FileExistsError):
                save_comparison(output, self.prompts, self.manifest, raw, 'scripted:correct')


if __name__ == '__main__':
    unittest.main()
