"""Replay must preserve failures, isolate public inputs, and grade imported data."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from build_first_experiment_pairs import artifacts
from replay_first_experiment import (demo_responses, evaluate, lines, load_inputs,
                                     request_for, save_run, strict_json)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        reference = artifacts()
        self.prompts = reference['public/prompts.jsonl']
        self.manifest = reference['private/manifest.json']

    def replay(self, profile):
        return evaluate(self.prompts, self.manifest,
                        demo_responses(self.prompts, self.manifest, profile))

    def test_correct_replay_checks_all_claims(self):
        report = self.replay('correct')
        self.assertEqual(report['coverage'], {'valid': 12, 'invalid': 0, 'missing': 0})
        self.assertEqual(report['scored_claims'], 36)
        self.assertTrue(all(v == 1 for v in report['complete_run_accuracy'].values()))
        self.assertEqual(len(report['pairs']), 6)

    def test_scope_status_and_citation_errors_are_independent(self):
        report = self.replay('incorrect')
        self.assertEqual(report['correct_counts_on_valid_responses'], {
            'scope_correct': 35, 'status_correct': 35, 'citations_correct': 35, 'all_correct': 33})
        self.assertEqual(report['packets'][0]['grades'][2]['unknown_citations'], ['invented-report'])

    def test_missing_invalid_and_empty_never_receive_complete_accuracy(self):
        for profile, valid, invalid, missing in [('malformed', 11, 1, 0), ('missing', 11, 0, 1), ('empty', 0, 0, 12)]:
            with self.subTest(profile=profile):
                report = self.replay(profile)
                self.assertEqual(report['coverage'], dict(valid=valid, invalid=invalid, missing=missing))
                self.assertTrue(all(v is None for v in report['complete_run_accuracy'].values()))
                self.assertEqual(report['scored_claims'], valid * 3)

    def test_duplicate_json_keys_and_nonfinite_values_rejected(self):
        for raw in ['{"claims": [], "claims": []}', '{"value": NaN}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_json(raw)

    def test_unknown_or_duplicate_response_envelope_rejected(self):
        rows = lines(demo_responses(self.prompts, self.manifest, 'correct'))
        for changed in [rows + [rows[0]], [dict(rows[0], packet_id='unknown')]]:
            with self.assertRaises(ValueError):
                evaluate(self.prompts, self.manifest, '\n'.join(json.dumps(r) for r in changed))

    def test_invalid_claim_shapes_are_preserved_as_packet_failures(self):
        base = lines(demo_responses(self.prompts, self.manifest, 'correct'))
        answer = strict_json(base[0]['raw_response'])
        cases = [None, {'claims': []}, {'claims': answer['claims'] + [answer['claims'][0]]},
                 {'claims': answer['claims'], 'extra': 'not allowed'}]
        for malformed in cases:
            rows = list(base)
            rows[0] = dict(rows[0], raw_response=json.dumps(malformed))
            report = evaluate(self.prompts, self.manifest, '\n'.join(json.dumps(r) for r in rows))
            self.assertEqual(report['coverage']['invalid'], 1)

    def test_stale_or_modified_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Inputs differ'):
            load_inputs(self.prompts.replace('c17', 'c18'), self.manifest)
        with self.assertRaisesRegex(ValueError, 'Inputs differ'):
            load_inputs(self.prompts, self.manifest + ' ')

    def test_each_request_contains_only_public_packet_in_fresh_session(self):
        packets, _, _ = load_inputs(self.prompts, self.manifest)
        for packet in packets:
            request = request_for(packet)
            self.assertEqual(request['session_id'], packet['packet_id'])
            self.assertEqual([m['role'] for m in request['messages']], ['system', 'user'])
            self.assertEqual(strict_json(request['messages'][1]['content']), packet)
            self.assertNotIn('expected_claims', json.dumps(request))
            self.assertNotIn('private_world_truth', json.dumps(request))

    def test_exact_raw_responses_and_file_hashes_are_saved(self):
        raw = demo_responses(self.prompts, self.manifest, 'malformed')
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run'
            save_run(output, self.prompts, self.manifest, raw, 'scripted:malformed')
            self.assertEqual((output / 'responses.jsonl').read_text(), raw)
            manifest = strict_json((output / 'run.json').read_text())
            self.assertFalse(manifest['provider_contacted'])
            self.assertIsNone(manifest['model'])
            for relative, expected in manifest['file_sha256'].items():
                self.assertEqual(hashlib.sha256((output / relative).read_bytes()).hexdigest(), expected)
            self.assertTrue(manifest['source_sha256'])
            with self.assertRaises(FileExistsError):
                save_run(output, self.prompts, self.manifest, raw, 'scripted:malformed')

    def test_imported_predictions_are_not_claimed_as_verified_model_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = save_run(Path(tmp) / 'run', self.prompts, self.manifest,
                              demo_responses(self.prompts, self.manifest, 'correct'), 'imported:unverified')
            self.assertIn('not independently verified', report['artifact_kind'])


if __name__ == '__main__':
    unittest.main()
