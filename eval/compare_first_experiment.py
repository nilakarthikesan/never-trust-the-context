"""Public-only comparison requests and offline replay; no live model calls."""
import argparse
import hashlib
import json
from pathlib import Path

from build_first_experiment_pairs import artifacts
from replay_first_experiment import (ROOT, PROFILES, demo_responses, evaluate, lines,
                                     load_inputs, request_for, strict_json)

CONDITIONS = ('full_history', 'rereading', 'support_checking')
GROUPS = (
    ('Task and claims', ('artifact_kind', 'packet_id', 'task', 'propositions', 'claims')),
    ('Source authority', ('sources',)),
    ('Original reports', ('records',)),
    ('Update notices in supplied order', ('events',)),
)
PUBLIC_FIELDS = {key for _, keys in GROUPS for key in keys}
CHECKLIST = (
    '\nBefore answering, check the claim’s historical or current scope; whether each '
    'notice issuer is authorized to change its target report; whether reports are '
    'active, withdrawn or replaced; and which supporting or opposing reports remain. '
    'Return only the same structured answer, without an extra reasoning transcript.'
)


def canonical(value):
    return json.dumps(value, sort_keys=True)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def rereading_view(packet):
    if set(packet) != PUBLIC_FIELDS:
        raise ValueError('Expected only the declared public fields')
    return '\n\n'.join('[' + label + ']\n' + canonical({k: packet[k] for k in keys})
                       for label, keys in GROUPS)


def recover_view(view):
    """Round-trip check: presentation must not silently omit/change any public fact."""
    sections = view.split('\n\n')
    if len(sections) != len(GROUPS):
        raise ValueError('Incorrect evidence sections')
    packet = {}
    for section, (label, keys) in zip(sections, GROUPS):
        prefix = '[' + label + ']\n'
        if not section.startswith(prefix):
            raise ValueError('Incorrect section label')
        fields = strict_json(section[len(prefix):])
        if set(fields) != set(keys):
            raise ValueError('Incorrect section fields')
        packet.update(fields)
    return packet


def comparison_request(packet, condition):
    if condition not in CONDITIONS or set(packet) != PUBLIC_FIELDS:
        raise ValueError('Unknown condition or non-public input')
    request = request_for(packet)
    request['session_id'] = condition + ':' + packet['packet_id']
    if condition != 'full_history':
        request['messages'][1]['content'] = rereading_view(packet)
    if condition == 'support_checking':
        request['messages'][0]['content'] += CHECKLIST
    return request


def request_records(prompts):
    records = []
    for condition in CONDITIONS:
        for packet in lines(prompts):
            request = comparison_request(packet, condition)
            records.append({'condition_id': condition, 'packet_id': packet['packet_id'],
                            'request_sha256': sha(canonical(request)), 'request': request})
    return records


def demo_observations(prompts, manifest, profile):
    # Identical scripted answers across arms deliberately create no method effect.
    raw = {r['packet_id']: r['raw_response'] for r in lines(demo_responses(prompts, manifest, profile))}
    return ''.join(canonical({k: row[k] for k in ('condition_id', 'packet_id', 'request_sha256')}
                            | {'raw_response': raw[row['packet_id']]}) + '\n'
                   for row in request_records(prompts) if row['packet_id'] in raw)


def compare(prompts, manifest, observations):
    packets, _, _ = load_inputs(prompts, manifest)
    expected = {(r['condition_id'], r['packet_id']): r for r in request_records(prompts)}
    observed, seen = {c: [] for c in CONDITIONS}, set()
    for row in lines(observations):
        fields = {'condition_id', 'packet_id', 'request_sha256', 'raw_response'}
        if not isinstance(row, dict) or set(row) != fields or any(not isinstance(row[k], str) for k in fields):
            raise ValueError('Incorrect condition response envelope')
        key = (row['condition_id'], row['packet_id'])
        if key not in expected or key in seen:
            raise ValueError('Unknown or duplicate condition/packet response')
        if row['request_sha256'] != expected[key]['request_sha256']:
            raise ValueError('Response request hash does not match this condition')
        seen.add(key)
        observed[row['condition_id']].append({'packet_id': row['packet_id'], 'raw_response': row['raw_response']})
    reports = {c: evaluate(prompts, manifest, ''.join(canonical(r) + '\n' for r in observed[c]))
               for c in CONDITIONS}
    contrasts = []
    for left, right in [('full_history', 'rereading'), ('rereading', 'support_checking'),
                        ('full_history', 'support_checking')]:
        lreport, rreport = reports[left], reports[right]
        left_packets = {p['packet_id']: p for p in lreport['packets']}
        right_packets = {p['packet_id']: p for p in rreport['packets']}
        matched = []
        for packet in packets:
            pid = packet['packet_id']
            l, r = left_packets[pid], right_packets[pid]
            valid = l['outcome'] == r['outcome'] == 'valid'
            matched.append({'packet_id': pid, 'left_outcome': l['outcome'], 'right_outcome': r['outcome'],
                            'right_minus_left_joint_correct':
                            sum(c['all_correct'] for c in r['grades']) - sum(c['all_correct'] for c in l['grades'])
                            if valid else None})
        complete = lreport['complete'] and rreport['complete']
        contrasts.append({'left': left, 'right': right, 'complete': complete,
                          'joint_accuracy_difference_right_minus_left':
                          rreport['complete_run_accuracy']['all_correct'] - lreport['complete_run_accuracy']['all_correct']
                          if complete else None,
                          'matched_valid_packets': sum(p['right_minus_left_joint_correct'] is not None for p in matched),
                          'packets': matched})
    return {'artifact_kind': 'offline comparison replay; response origin unverified',
            'planned_requests': 36, 'planned_claim_judgments': 108,
            'conditions': reports, 'contrasts': contrasts,
            'limitations': ['One shared development proposition; judgments are not independent tasks.',
                            'Request hashes bind condition labels, not provider/model authenticity.',
                            'No provider, token measurement, verification tool or action was invoked.']}


def configuration():
    return {'provider_contacted': False, 'calls_per_packet_per_condition': 1,
            'shared_model_snapshot': None, 'shared_decoding': None, 'shared_max_output_tokens': None,
            'status': 'offline requests only; model and common budgets must be fixed in Section 6',
            'response_fields': ['claim_id', 'scope', 'status', 'supporting_records', 'opposing_records']}


def write_new(output, files):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def export_requests(output, prompts):
    # The export path uses public packets only; it does not load the private manifest.
    rows = request_records(prompts)
    if len(rows) != 36 or len({r['request']['session_id'] for r in rows}) != 36:
        raise ValueError('Expected 36 independent requests')
    write_new(output, {'requests.jsonl': ''.join(canonical(r) + '\n' for r in rows),
                       'configuration.json': json.dumps(configuration(), indent=2, sort_keys=True) + '\n'})


def save_comparison(output, prompts, manifest, observations, origin):
    report = compare(prompts, manifest, observations)
    report['artifact_kind'] = ('scripted NONLLM comparison; no empirical method effect'
                               if origin.startswith('scripted:') else report['artifact_kind'])
    for condition in report['conditions'].values():
        condition['artifact_kind'] = report['artifact_kind']
    files = {'inputs/prompts.jsonl': prompts, 'private/manifest.json': manifest,
             'requests.jsonl': ''.join(canonical(r) + '\n' for r in request_records(prompts)),
             'responses.jsonl': observations,
             'private/comparison.json': json.dumps(report, indent=2, sort_keys=True) + '\n'}
    sources = ['eval/compare_first_experiment.py', 'eval/replay_first_experiment.py',
               'eval/build_first_experiment_pairs.py', 'eval/correction_scope_demo.py',
               'eval/fixtures/correction_scope_cases.json']
    run = {'artifact_kind': report['artifact_kind'], 'origin': origin, 'configuration': configuration(),
           'provider_cost_usd': 0, 'usage': None,
           'file_sha256': {n: sha(t) for n, t in files.items()},
           'source_sha256': {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in sources},
           'contrasts': [{k: v for k, v in c.items() if k != 'packets'} for c in report['contrasts']]}
    files['run.json'] = json.dumps(run, indent=2, sort_keys=True) + '\n'
    write_new(output, files)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('export', 'demo', 'replay'):
        p = commands.add_parser(command)
        p.add_argument('--output-dir', type=Path, required=True)
        if command != 'demo':
            p.add_argument('--prompts', type=Path, required=True)
        if command == 'replay':
            p.add_argument('--private-manifest', type=Path, required=True)
            p.add_argument('--responses', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'export':
        if args.output_dir.resolve() == args.prompts.resolve().parent or args.prompts.resolve().parent in args.output_dir.resolve().parents:
            raise ValueError('Use a separate export directory')
        export_requests(args.output_dir, args.prompts.read_text())
        print('Exported 36 public-only requests; no provider contacted.')
    elif args.command == 'demo':
        reference = artifacts()
        prompts, manifest = reference['public/prompts.jsonl'], reference['private/manifest.json']
        args.output_dir.mkdir(parents=True, exist_ok=False)
        summary = {}
        for profile in PROFILES:
            report = save_comparison(args.output_dir / profile, prompts, manifest,
                                     demo_observations(prompts, manifest, profile), 'scripted:' + profile)
            summary[profile] = {'coverage': {c: r['coverage'] for c, r in report['conditions'].items()},
                                'contrasts': [{k: v for k, v in c.items() if k != 'packets'} for c in report['contrasts']]}
        (args.output_dir / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
        print('Five scripted comparisons saved; complete profiles have zero between-condition differences.')
    else:
        destination = args.output_dir.resolve()
        inputs = [args.prompts.resolve(), args.private_manifest.resolve(), args.responses.resolve()]
        if (any(destination == p or destination in p.parents for p in inputs)
                or inputs[0].parent == destination or inputs[0].parent in destination.parents):
            raise ValueError('Use an output directory separate from public inputs')
        report = save_comparison(args.output_dir, args.prompts.read_text(), args.private_manifest.read_text(),
                                 args.responses.read_text(), 'imported:unverified')
        print(json.dumps({'coverage': {c: r['coverage'] for c, r in report['conditions'].items()}}, indent=2))


if __name__ == '__main__':
    main()
