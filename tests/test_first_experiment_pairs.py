"""Authored expectations, matched inputs and public/private separation."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from build_first_experiment_pairs import artifacts, build_pairs, validate_pairs


class PairTests(unittest.TestCase):
    def test_all_six_pairs_match_authored_status_and_citation_expectations(self):
        self.assertEqual(validate_pairs(build_pairs()), {
            'pairs': 6, 'packets': 12, 'claim_expectations_checked': 36,
            'accepted_updates': 4, 'rejected_updates': 1,
        })

    def test_incorrect_expected_citations_are_detected(self):
        pairs = build_pairs()
        pairs[1]['expected_after']['support']['supporting_records'] = ['ci-17']
        with self.assertRaisesRegex(ValueError, 'authored expectations'):
            validate_pairs(pairs)

    def test_changed_world_or_claim_text_breaks_matching(self):
        for field in ('private_world_truth', 'claims', 'records', 'sources'):
            pairs = build_pairs()
            pairs[0]['after'][field] = None
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Unmatched pair'):
                validate_pairs(pairs)

    def test_public_packets_have_no_gold_or_private_pair_labels(self):
        generated = artifacts()
        packets = [json.loads(line) for line in generated['public/prompts.jsonl'].splitlines()]
        self.assertEqual(len({p['packet_id'] for p in packets}), 12)
        for packet in packets:
            self.assertEqual(set(packet), {'artifact_kind', 'packet_id', 'task', 'propositions',
                                          'sources', 'records', 'events', 'claims'})
            for claim in packet['claims']:
                self.assertEqual(set(claim), {'claim_id', 'text'})
        manifest = json.loads(generated['private/manifest.json'])
        public_ids = {c['claim_id'] for p in packets for c in p['claims']}
        private_ids = {c['claim_id'] for pair in manifest['pairs']
                       for phase in pair['packets'].values() for c in phase['expected_claims']}
        self.assertEqual(public_ids, private_ids)

    def test_private_truth_does_not_change_evidence_outcomes(self):
        pairs = build_pairs()
        flipped = copy.deepcopy(pairs)
        for pair in flipped:
            for phase in ('before', 'after'):
                truth = pair[phase]['private_world_truth']
                truth['checks_pass'] = not truth['checks_pass']
        self.assertEqual(validate_pairs(pairs), validate_pairs(flipped))

    def test_artifacts_are_reproducible(self):
        self.assertEqual(artifacts(), artifacts())


if __name__ == '__main__':
    unittest.main()
