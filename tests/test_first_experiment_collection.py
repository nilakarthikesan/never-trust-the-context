"""No paid inference: test transport isolation, review gates, and stopping rules."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from collect_first_experiment import collect, load_config, plan
from build_first_experiment_pairs import artifacts
from compare_first_experiment import demo_observations
from replay_first_experiment import lines


class CollectionTests(unittest.TestCase):
    def setUp(self):
        reference = artifacts()
        self.answers = {(r['condition_id'],r['packet_id']): r['raw_response'] for r in
                        lines(demo_observations(reference['public/prompts.jsonl'], reference['private/manifest.json'], 'correct'))}

    def transport(self, payload, key, timeout):
        # Fixture transport only. Gold is never an argument to production transport.
        condition = ('support_checking' if 'Before answering, check' in payload['messages'][0]['content']
                     else 'rereading' if payload['messages'][1]['content'].startswith('[Task and claims]') else 'full_history')
        prepared = plan('smoke')
        row = next(r for r in prepared['requests'] if r['condition_id'] == condition)
        self.assertNotIn('expected_claims', json.dumps(payload))
        self.assertNotIn('private_world_truth', json.dumps(payload))
        return 200,json.dumps({'model':payload['model'],'choices':[{'finish_reason':'stop','message':
            {'content':self.answers[(condition,row['packet_id'])]}}],
            'usage':{'prompt_tokens':700,'completion_tokens':250}})

    def test_smoke_is_three_balanced_calls_but_full_pilot_requires_real_review(self):
        smoke = plan('smoke')
        self.assertTrue(smoke['ready'])
        self.assertEqual(smoke['planned_requests'],3)
        self.assertEqual(len({r['packet_id'] for r in smoke['requests']}),1)
        self.assertEqual(len({r['condition_id'] for r in smoke['requests']}),3)
        full = plan('pilot')
        self.assertFalse(full['ready'])
        self.assertIn('vijay_feedback_pending',full['blockers'])

    def test_fake_transport_exercises_grade_path_without_claiming_live_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary=collect(Path(tmp)/'run', transport=self.transport,key='unit-key',origin='unit_test_fake_transport')
            self.assertTrue(summary['engineering_success'])
            self.assertEqual(summary['valid_responses'],3)
            self.assertTrue(summary['usage_complete'])
            for arm in summary['conditions'].values():
                self.assertEqual(arm['coverage']['valid'],1)
                self.assertTrue(all(x is None for x in arm['complete_run_accuracy'].values()))
            self.assertNotIn('unit-key',''.join(p.read_text() for p in (Path(tmp)/'run').rglob('*') if p.is_file()))

    def test_provider_429_stops_after_one_attempt_and_preserves_failure(self):
        calls=[]
        def failure(*args):
            calls.append(1)
            return 429,'{"error":{"code":"insufficient_quota"}}'
        with tempfile.TemporaryDirectory() as tmp:
            summary=collect(Path(tmp)/'run',transport=failure,key='unit-key',origin='unit_test_fake_transport')
            self.assertEqual(len(calls),1)
            self.assertEqual(summary['stop_reason'],'provider_http_429')
            self.assertFalse(summary['usage_complete'])
            self.assertFalse(summary['engineering_success'])

    def test_missing_key_and_review_block_before_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'run'
            with self.assertRaisesRegex(ValueError,'OPENAI_API_KEY'):
                collect(dest,key='')
            self.assertFalse(dest.exists())
            with self.assertRaisesRegex(ValueError,'blocked'):
                collect(dest,purpose='pilot',key='unit-key')
            self.assertFalse(dest.exists())

    def test_budget_blocks_before_output_and_transport(self):
        c=load_config(); c['max_reserved_cost_usd']=0.000001
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'run'
            with self.assertRaisesRegex(ValueError,'budget'):
                collect(dest,key='unit-key',config=c)
            self.assertFalse(dest.exists())

    def test_review_fingerprints_bind_case_and_config_versions(self):
        r=dict(plan('pilot')['review_fingerprint'],independent_case_review=True,
               vijay_feedback_recorded=True,reviewer='Fictional test reviewer')
        self.assertTrue(plan('pilot',review=r)['ready'])
        r['approved_config_sha256']='changed'
        self.assertFalse(plan('pilot',review=r)['ready'])

    def test_no_silent_retry_or_scoring_of_wrong_snapshot(self):
        def changed(payload,key,timeout):
            status,body=self.transport(payload,key,timeout)
            result=json.loads(body);result['model']='another-model'
            return status,json.dumps(result)
        with tempfile.TemporaryDirectory() as tmp:
            summary=collect(Path(tmp)/'run',transport=changed,key='unit-key',origin='unit_test_fake_transport')
            self.assertEqual(summary['attempted_requests'],1)
            self.assertEqual(summary['valid_responses'],0)
            self.assertEqual(summary['stop_reason'],'model_snapshot_mismatch')

    def test_plan_order_is_repeatable_and_config_rejects_insecure_endpoint(self):
        self.assertEqual(plan('smoke')['requests'],plan('smoke')['requests'])
        with tempfile.TemporaryDirectory() as tmp:
            c=load_config();c['endpoint']='http://example.com'
            path=Path(tmp)/'config.json';path.write_text(json.dumps(c))
            with self.assertRaises(ValueError):
                load_config(path)


if __name__=='__main__':
    unittest.main()
