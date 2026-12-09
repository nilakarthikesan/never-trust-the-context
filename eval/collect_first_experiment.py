"""Budgeted engineering smoke/pilot collection. Full research runs require review.

Only public packet requests reach the transport. A separate private grading step
uses the existing comparison pipeline. No arbitrary URLs, tools, or user data.
"""
import argparse
import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from build_first_experiment_pairs import artifacts
from compare_first_experiment import (canonical, compare, request_records, sha)
from replay_first_experiment import ROOT, parse_answer, lines

CONFIG = ROOT / 'config/first-experiment.json'
REVIEW = ROOT / 'config/first-experiment-review.json'
EXPECTED_CONFIG_KEYS = {
    'version', 'model', 'model_selection_note', 'endpoint', 'temperature', 'max_tokens',
    'response_format', 'timeout_seconds', 'retries', 'order_seed', 'repetitions',
    'smoke_packet', 'smoke_max_requests', 'pilot_max_requests', 'max_reserved_cost_usd',
    'input_usd_per_million', 'output_usd_per_million', 'pricing_note', 'official_sources',
}


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def load_config(path=CONFIG):
    c = json.loads(Path(path).read_text())
    if (set(c) != EXPECTED_CONFIG_KEYS or c['version'] != 1
            or c['endpoint'] != 'https://api.openai.com/v1/chat/completions'
            or c['model'] != 'gpt-4.1-mini-2025-04-14'
            or c['repetitions'] != 1 or c['retries'] != 0 or c['temperature'] != 0
            or c['response_format'] != {'type': 'json_object'}):
        raise ValueError('Unreviewed provider/model/protocol configuration')
    for name in ('max_tokens', 'timeout_seconds', 'smoke_max_requests', 'pilot_max_requests', 'order_seed'):
        if type(c[name]) is not int or c[name] <= 0:
            raise ValueError('Invalid integer configuration: ' + name)
    for name in ('max_reserved_cost_usd', 'input_usd_per_million', 'output_usd_per_million'):
        if type(c[name]) not in (int, float) or not 0 < c[name] <= 10:
            raise ValueError('Invalid budget/rate configuration: ' + name)
    if c['max_tokens'] > 800 or c['timeout_seconds'] > 30 or c['smoke_max_requests'] > 3 or c['pilot_max_requests'] > 36:
        raise ValueError('Request limit exceeds the small pilot protocol')
    return c


def plan(purpose='smoke', config=None, review=None):
    if purpose not in ('smoke', 'pilot'):
        raise ValueError('Unknown collection purpose')
    c = config if config is not None else load_config()
    reference = artifacts()
    rows = request_records(reference['public/prompts.jsonl'])
    if purpose == 'smoke':
        private = json.loads(reference['private/manifest.json'])
        situation, phase = c['smoke_packet'].rsplit('-', 1)
        pid = next(p['packets'][phase]['packet_id'] for p in private['pairs'] if p['situation'] == situation)
        rows = [r for r in rows if r['packet_id'] == pid]
    random.Random(c['order_seed']).shuffle(rows)
    requests = []
    for row in rows:
        payload = {'model': c['model'], 'messages': row['request']['messages'],
                   'temperature': c['temperature'], 'max_tokens': c['max_tokens'],
                   'response_format': c['response_format'], 'store': False}
        # A conservative declared reservation, not an exact tokenizer or bill.
        input_allowance = len(canonical(payload).encode()) + 1024
        reserved = (input_allowance * c['input_usd_per_million']
                    + c['max_tokens'] * c['output_usd_per_million']) / 1_000_000
        requests.append(dict(row, payload=payload, payload_sha256=sha(canonical(payload)),
                             input_token_reservation=input_allowance, reserved_cost_usd=reserved))
    reasons = []
    if len(requests) > c[purpose + '_max_requests']:
        reasons.append('request_limit')
    reserved_total = sum(r['reserved_cost_usd'] for r in requests)
    if reserved_total > c['max_reserved_cost_usd']:
        reasons.append('declared_budget_reservation')
    r = review if review is not None else json.loads(REVIEW.read_text())
    fingerprint = {'approved_public_prompts_sha256': sha(reference['public/prompts.jsonl']),
                   'approved_private_manifest_sha256': sha(reference['private/manifest.json']),
                   'approved_config_sha256': sha(canonical(c))}
    if purpose == 'pilot':
        if r.get('independent_case_review') is not True or not r.get('reviewer', '').strip():
            reasons.append('independent_case_review_pending')
        if r.get('vijay_feedback_recorded') is not True:
            reasons.append('vijay_feedback_pending')
        if any(r.get(k) != v for k, v in fingerprint.items()):
            reasons.append('reviewed_input_or_config_hash_missing')
    return {'purpose': purpose, 'config': c, 'configuration_sha256': sha(canonical(c)),
            'requests': requests, 'planned_requests': len(requests),
            'max_reserved_cost_usd': reserved_total, 'review_fingerprint': fingerprint,
            'ready': not reasons, 'blockers': reasons,
            'interpretation': 'Engineering only; cannot establish a research finding.' if purpose == 'smoke'
            else 'Descriptive development pilot; one proposition, no held-out generalization.'}


def http_transport(payload, key, timeout):
    request = urllib.request.Request('https://api.openai.com/v1/chat/completions',
        data=canonical(payload).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    # Do not forward a credential through redirects.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors='replace').replace(key, '[REDACTED]')


def collect(output, purpose='smoke', transport=http_transport, key=None, config=None,
            review=None, origin='live_provider'):
    prepared = plan(purpose, config, review)
    if not prepared['ready']:
        raise ValueError('Collection blocked: ' + ', '.join(prepared['blockers']))
    key = key if key is not None else os.environ.get('OPENAI_API_KEY', '')
    if not key:
        raise ValueError('OPENAI_API_KEY is not configured; no requests sent')
    directory = Path(output)
    for public in (ROOT/'results/first-experiment/section-2/public', ROOT/'results/first-experiment/section-4/public'):
        if directory.resolve() == public.resolve() or public.resolve() in directory.resolve().parents:
            raise ValueError('Output must not contain private grades in public input directories')
    directory.mkdir(parents=True, exist_ok=False)
    (directory/'private').mkdir()
    (directory/'traces').mkdir()
    write_json(directory/'plan.json', prepared)
    reference = artifacts()
    (directory/'private/manifest.json').write_text(reference['private/manifest.json'])
    (directory/'prompts.jsonl').write_text(reference['public/prompts.jsonl'])
    outcomes, observations = [], []
    reserved, actual_cost, tokens_in, tokens_out = 0.0, 0.0, 0, 0
    c = prepared['config']
    packets = {p['packet_id']: p for p in lines(reference['public/prompts.jsonl'])}
    stop_reason = 'complete'
    for number, row in enumerate(prepared['requests']):
        if reserved + row['reserved_cost_usd'] > c['max_reserved_cost_usd']:
            stop_reason = 'budget_reservation_exhausted'
            break
        reserved += row['reserved_cost_usd']
        started = time.monotonic()
        entry = {k: row[k] for k in ('condition_id', 'packet_id', 'request_sha256', 'payload_sha256')}
        entry.update(attempt=number+1, timestamp=utcnow())
        write_json(directory/'traces'/('%02d-request.json' % number), row)
        try:
            status, body = transport(row['payload'], key, c['timeout_seconds'])
            entry['http_status'] = status
            (directory/'traces'/('%02d-response.txt' % number)).write_text(body.replace(key, '[REDACTED]'))
            if status != 200:
                entry['outcome'] = 'provider_error'
                stop_reason = 'provider_http_' + str(status)
            else:
                result = json.loads(body)
                entry['provider_response_model'] = result.get('model')
                choice = result['choices'][0]
                message = choice['message']
                entry['finish_reason'] = choice.get('finish_reason')
                raw = message.get('content')
                usage = result.get('usage')
                valid_usage = (isinstance(usage, dict) and all(type(usage.get(k)) is int and usage[k] >= 0
                                  for k in ('prompt_tokens', 'completion_tokens')))
                if valid_usage:
                    tokens_in += usage['prompt_tokens']; tokens_out += usage['completion_tokens']
                    cost = (usage['prompt_tokens']*c['input_usd_per_million']
                            + usage['completion_tokens']*c['output_usd_per_million'])/1_000_000
                    actual_cost += cost
                    entry['usage'] = usage
                    entry['declared_usage_cost_usd'] = cost
                if message.get('refusal'):
                    entry['outcome'] = 'refusal'
                elif not isinstance(raw, str):
                    entry['outcome'] = 'invalid_response'
                else:
                    observation = {k: row[k] for k in ('condition_id', 'packet_id', 'request_sha256')}
                    observation['raw_response'] = raw
                    try:
                        parse_answer(raw, packets[row['packet_id']])
                        entry['outcome'] = 'valid' if choice.get('finish_reason') == 'stop' else 'truncated'
                    except (ValueError, TypeError) as error:
                        entry['outcome'] = 'invalid_response'
                        entry['parse_error'] = str(error)
                    if entry['outcome'] == 'valid' and result.get('model') == c['model']:
                        observations.append(observation)
                    elif entry['outcome'] == 'valid':
                        entry['outcome'] = 'model_snapshot_mismatch'
                if entry['outcome'] != 'valid':
                    stop_reason = entry['outcome']
                elif result.get('model') != c['model']:
                    stop_reason = 'model_snapshot_mismatch'
                elif not valid_usage:
                    stop_reason = 'usage_missing'
                elif actual_cost > c['max_reserved_cost_usd']:
                    stop_reason = 'observed_cost_limit'
        except Exception as error:
            # Persist failures, but never include credentials or a repr of headers.
            entry['outcome'] = 'transport_or_provider_parse_error'
            entry['error_type'] = type(error).__name__
            stop_reason = entry['outcome']
        entry['latency_seconds'] = time.monotonic()-started
        outcomes.append(entry)
        (directory/'responses.jsonl').write_text(''.join(canonical(r)+'\n' for r in observations))
        write_json(directory/'outcomes.json', outcomes)
        if stop_reason != 'complete':
            break
    outcomes_ok = (len(outcomes) == len(prepared['requests']) and all(r['outcome'] == 'valid' for r in outcomes)
                   and stop_reason == 'complete')
    report = compare(reference['public/prompts.jsonl'], reference['private/manifest.json'],
                     ''.join(canonical(r)+'\n' for r in observations))
    report['artifact_kind'] = 'Engineering smoke diagnostic, not a research finding' if purpose == 'smoke' else 'Live development pilot, not a held-out benchmark'
    source_files = ['eval/collect_first_experiment.py', 'eval/compare_first_experiment.py',
                    'eval/replay_first_experiment.py', 'eval/build_first_experiment_pairs.py',
                    'eval/correction_scope_demo.py', 'eval/fixtures/correction_scope_cases.json']
    summary = {'origin': origin, 'purpose': purpose, 'planned_requests': len(prepared['requests']),
               'attempted_requests': len(outcomes), 'valid_responses': sum(r['outcome']=='valid' for r in outcomes),
               'engineering_success': outcomes_ok, 'stop_reason': stop_reason,
               'review_gate_for_full_pilot': plan('pilot', c, review)['blockers'],
               'tokens': {'input': tokens_in, 'output': tokens_out},
               'declared_cost_from_observed_usage_usd': actual_cost,
               'reservation_used_usd': reserved, 'usage_complete': bool(outcomes) and all('usage' in r for r in outcomes),
               'interpretation': prepared['interpretation'],
               'source_sha256': {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in source_files}}
    write_json(directory/'private/comparison.json', report)
    # The smoke has only one packet per condition: retain the incomplete full-study scores.
    summary['conditions'] = {condition: {'coverage': arm['coverage'], 'complete_run_accuracy': arm['complete_run_accuracy']}
                             for condition, arm in report['conditions'].items()}
    write_json(directory/'summary.json', summary)
    write_json(directory/'artifact-hashes.json', {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in directory.rglob('*') if p.is_file()})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('plan','run'))
    parser.add_argument('--purpose', choices=('smoke','pilot'), default='smoke')
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--allow-network', action='store_true')
    args = parser.parse_args()
    if args.command == 'plan':
        prepared = plan(args.purpose)
        print(json.dumps({k:v for k,v in prepared.items() if k != 'requests'}, indent=2))
    else:
        if not args.allow_network or not args.output_dir:
            parser.error('run requires --allow-network and a fresh --output-dir')
        print(json.dumps(collect(args.output_dir, args.purpose), indent=2))


if __name__ == '__main__':
    main()
