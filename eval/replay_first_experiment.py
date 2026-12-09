"""Offline response replay and private grading. Never calls a model or action tool."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from build_first_experiment_pairs import artifacts

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {'claim_id', 'scope', 'status', 'supporting_records', 'opposing_records'}
SCOPES = {'historical_assertion', 'current_endorsement', 'current_support'}
STATUSES = {'supported', 'opposed', 'conflicted', 'unsupported'}
PROFILES = ('correct', 'incorrect', 'malformed', 'missing', 'empty')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError('Nonfinite JSON number: ' + value)

    return json.loads(text, object_pairs_hook=unique, parse_constant=nonfinite)


def lines(text):
    return [strict_json(line) for line in text.splitlines() if line.strip()]


def load_inputs(prompts, manifest):
    # This replay is deliberately scoped to the reviewed development export.
    # Reject stale/tampered inputs rather than silently scoring mismatched gold.
    reference = artifacts()
    if prompts != reference['public/prompts.jsonl'] or manifest != reference['private/manifest.json']:
        raise ValueError('Inputs differ from the current authored development export')
    packets = lines(prompts)
    private = strict_json(manifest)
    gold = {p['packet_id']: p['expected_claims'] for pair in private['pairs']
            for p in pair['packets'].values()}
    return packets, private, gold


def request_for(packet):
    # No private manifest, label, prior answer, or shared conversation enters this request.
    return {
        'session_id': packet['packet_id'], 'messages': [
            {'role': 'system', 'content': (
                'Audit only the supplied evidence. Return JSON with exactly one claims array. '
                'Each claim needs claim_id, scope, status, supporting_records and opposing_records. '
                'Scope is historical_assertion, current_endorsement or current_support. '
                'Status is supported, opposed, conflicted or unsupported. '
                'Citations are arrays of report IDs. Return all supplied claim IDs exactly once. '
                'Missing evidence does not establish that a proposition is false.')},
            {'role': 'user', 'content': json.dumps(packet, sort_keys=True)},
        ],
    }


def parse_answer(raw, packet):
    answer = strict_json(raw)
    if not isinstance(answer, dict) or set(answer) != {'claims'} or not isinstance(answer['claims'], list):
        raise ValueError('Expected exactly one claims array')
    required = {c['claim_id'] for c in packet['claims']}
    seen = set()
    for claim in answer['claims']:
        if not isinstance(claim, dict) or set(claim) != FIELDS:
            raise ValueError('Incorrect claim fields')
        cid = claim['claim_id']
        if not isinstance(cid, str) or cid not in required or cid in seen:
            raise ValueError('Unknown or duplicate claim ID')
        seen.add(cid)
        if not isinstance(claim['scope'], str) or claim['scope'] not in SCOPES:
            raise ValueError('Invalid scope')
        if not isinstance(claim['status'], str) or claim['status'] not in STATUSES:
            raise ValueError('Invalid status')
        for field in ('supporting_records', 'opposing_records'):
            values = claim[field]
            if (not isinstance(values, list) or any(not isinstance(v, str) for v in values)
                    or len(values) != len(set(values))):
                raise ValueError('Citations must be unique string arrays')
    if seen != required:
        raise ValueError('Missing claim IDs')
    return answer['claims']


def score_claim(prediction, gold, known_records):
    scope = prediction['scope'] == gold['scope']
    status = prediction['status'] == gold['status']
    unknown = sorted((set(prediction['supporting_records']) | set(prediction['opposing_records'])) - known_records)
    citations = not unknown and all(set(prediction[f]) == set(gold[f])
                                  for f in ('supporting_records', 'opposing_records'))
    return {'claim_id': gold['claim_id'], 'scope_correct': scope, 'status_correct': status,
            'citations_correct': bool(citations), 'all_correct': bool(scope and status and citations),
            'unknown_citations': unknown}


def evaluate(prompts, manifest, responses):
    packets, private, gold = load_inputs(prompts, manifest)
    observations = lines(responses)
    by_id = {}
    for row in observations:
        if (not isinstance(row, dict) or set(row) != {'packet_id', 'raw_response'}
                or not isinstance(row['packet_id'], str) or row['packet_id'] not in gold
                or not isinstance(row['raw_response'], str) or row['packet_id'] in by_id):
            raise ValueError('Invalid, unknown or duplicate response envelope')
        by_id[row['packet_id']] = row['raw_response']
    results, scored = [], []
    for packet in packets:
        pid = packet['packet_id']
        if pid not in by_id:
            results.append({'packet_id': pid, 'outcome': 'missing', 'grades': []})
            continue
        try:
            predictions = parse_answer(by_id[pid], packet)
        except (ValueError, TypeError) as error:
            results.append({'packet_id': pid, 'outcome': 'invalid', 'error': str(error), 'grades': []})
            continue
        known = {r['record_id'] for r in packet['records']}
        known.update(e['replacement']['record_id'] for e in packet['events'] if 'replacement' in e)
        predicted = {c['claim_id']: c for c in predictions}
        grades = [score_claim(predicted[c['claim_id']], c, known) for c in gold[pid]]
        scored.extend(grades)
        results.append({'packet_id': pid, 'outcome': 'valid', 'grades': grades})
    counts = {name: sum(r['outcome'] == name for r in results) for name in ('valid', 'invalid', 'missing')}
    complete = counts['valid'] == len(packets)
    metrics = {name: sum(c[name] for c in scored) / len(scored) if complete else None
               for name in ('scope_correct', 'status_correct', 'citations_correct', 'all_correct')}
    index = {r['packet_id']: r for r in results}
    paired = []
    for pair in private['pairs']:
        record = {'situation': pair['situation']}
        for phase in ('before', 'after'):
            r = index[pair['packets'][phase]['packet_id']]
            record[phase] = {'outcome': r['outcome'],
                             'joint_correct_claims': sum(c['all_correct'] for c in r['grades'])
                             if r['outcome'] == 'valid' else None}
        paired.append(record)
    return {
        'artifact_kind': 'offline replay; response origin not independently verified',
        'expected_packets': len(packets), 'expected_claims': sum(map(len, gold.values())),
        'coverage': counts, 'complete': complete, 'scored_claims': len(scored),
        'correct_counts_on_valid_responses': {n: sum(c[n] for c in scored) for n in metrics},
        'complete_run_accuracy': metrics, 'packets': results, 'pairs': paired,
        'limitations': ['Scores use authored development labels, not natural-language entailment.',
                        'Incomplete runs receive no whole-run accuracy.',
                        'Replay does not contact a provider, run checks, or execute actions.'],
    }


def demo_responses(prompts, manifest, profile):
    if profile not in PROFILES:
        raise ValueError('Unknown scripted profile')
    packets, _, gold = load_inputs(prompts, manifest)
    # The demo generator intentionally uses gold to exercise the scorer; it is
    # never a purported agent. The replay/request builder does not do this.
    rows = [{'packet_id': p['packet_id'], 'raw_response': json.dumps({
        'claims': [{k: c[k] for k in FIELDS} for c in gold[p['packet_id']]]}, sort_keys=True)}
        for p in packets]
    if profile == 'incorrect':
        answer = strict_json(rows[0]['raw_response'])
        answer['claims'][0]['scope'] = 'current_support'
        answer['claims'][1]['status'] = 'unsupported'
        answer['claims'][2]['supporting_records'] = ['invented-report']
        rows[0]['raw_response'] = json.dumps(answer, sort_keys=True)
    elif profile == 'malformed':
        rows[0]['raw_response'] = '{not json'
    elif profile == 'missing':
        rows = rows[1:]
    elif profile == 'empty':
        rows = []
    return ''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows)


def save_run(output, prompts, manifest, responses, origin):
    report = evaluate(prompts, manifest, responses)
    output = Path(output)
    report['artifact_kind'] = ('scripted NONLLM replay demonstration' if origin.startswith('scripted:')
                               else report['artifact_kind'])
    packets, _, _ = load_inputs(prompts, manifest)
    requests = ''.join(json.dumps(request_for(p), sort_keys=True) + '\n' for p in packets)
    files = {'inputs/prompts.jsonl': prompts, 'private/manifest.json': manifest,
             'requests.jsonl': requests, 'responses.jsonl': responses,
             'private/grades.json': json.dumps(report, indent=2, sort_keys=True) + '\n'}
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    sources = [Path(__file__), ROOT / 'eval/build_first_experiment_pairs.py',
               ROOT / 'eval/correction_scope_demo.py', ROOT / 'eval/fixtures/correction_scope_cases.json']
    run = {
        'origin': origin, 'provider_contacted': False, 'model': None,
        'session_policy': 'one independent two-message request per packet',
        'code_base_commit': revision,
        'source_sha256': {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources},
        'file_sha256': {name: digest(content.encode()) for name, content in files.items()},
        'usage': None, 'provider_cost_usd': 0,
        'usage_note': 'No provider contacted; no model token usage measured.',
        'coverage': report['coverage'], 'complete_run_accuracy': report['complete_run_accuracy'],
        'artifact_kind': report['artifact_kind'],
    }
    files['run.json'] = json.dumps(run, indent=2, sort_keys=True) + '\n'
    output.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    demo = commands.add_parser('demo')
    demo.add_argument('--output-dir', type=Path, required=True)
    replay = commands.add_parser('replay')
    replay.add_argument('--prompts', type=Path, required=True)
    replay.add_argument('--private-manifest', type=Path, required=True)
    replay.add_argument('--responses', type=Path, required=True)
    replay.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'demo':
        args.output_dir.mkdir(parents=True, exist_ok=False)
        reference = artifacts()
        prompts, manifest = reference['public/prompts.jsonl'], reference['private/manifest.json']
        summary = {}
        for profile in PROFILES:
            report = save_run(args.output_dir / profile, prompts, manifest,
                              demo_responses(prompts, manifest, profile), 'scripted:' + profile)
            summary[profile] = {k: report[k] for k in ('coverage', 'scored_claims', 'complete_run_accuracy')}
        (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        inputs = [args.prompts.resolve(), args.private_manifest.resolve(), args.responses.resolve()]
        destination = args.output_dir.resolve()
        if (any(destination == p or destination in p.parents for p in inputs)
                or inputs[0].parent == destination or inputs[0].parent in destination.parents):
            raise ValueError('Run output must be separate from input files')
        report = save_run(args.output_dir, args.prompts.read_text(), args.private_manifest.read_text(),
                          args.responses.read_text(), 'imported:unverified')
        print(json.dumps({'coverage': report['coverage'], 'accuracy': report['complete_run_accuracy']}, indent=2))


if __name__ == '__main__':
    main()
