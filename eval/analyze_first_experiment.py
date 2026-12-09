"""Section 5 descriptive measurements from verified offline comparison bundles."""
import argparse
import hashlib
import json
from pathlib import Path

from compare_first_experiment import CONDITIONS, canonical, compare, sha, write_new
from replay_first_experiment import ROOT, lines, load_inputs, parse_answer, strict_json

BUNDLE_FILES = {'inputs/prompts.jsonl', 'private/manifest.json', 'requests.jsonl',
                'responses.jsonl', 'private/comparison.json'}
SOURCE_FILES = {'eval/compare_first_experiment.py', 'eval/replay_first_experiment.py',
                'eval/build_first_experiment_pairs.py', 'eval/correction_scope_demo.py',
                'eval/fixtures/correction_scope_cases.json'}


def metric(rows, eligible, outcome, complete):
    subset = [r for r in rows if eligible(r)]
    observed = [r for r in subset if r['grade'] is not None]
    count = sum(bool(outcome(r)) for r in observed)
    return {'count': count, 'expected_opportunities': len(subset),
            'assessable': len(observed), 'unassessed': len(subset) - len(observed),
            'rate': count / len(subset) if complete and subset else None}


def analyze(prompts, manifest, observations):
    comparison = compare(prompts, manifest, observations)
    packets, private, _ = load_inputs(prompts, manifest)
    packet_map = {p['packet_id']: p for p in packets}
    raw = {(r['condition_id'], r['packet_id']): r['raw_response'] for r in lines(observations)}
    metadata = {}
    for pair in private['pairs']:
        for phase, p in pair['packets'].items():
            for gold in p['expected_claims']:
                metadata[(p['packet_id'], gold['claim_id'])] = {
                    'situation': pair['situation'], 'phase': phase, 'gold': gold}
    reports, all_rows = {}, {}
    for condition in CONDITIONS:
        arm = comparison['conditions'][condition]
        rows = []
        for p in arm['packets']:
            pid = p['packet_id']
            predictions = ({c['claim_id']: c for c in parse_answer(raw[(condition, pid)], packet_map[pid])}
                           if p['outcome'] == 'valid' else {})
            grades = {c['claim_id']: c for c in p['grades']}
            for cid in (c['claim_id'] for c in packet_map[pid]['claims']):
                rows.append(dict(metadata[(pid, cid)], packet_id=pid, claim_id=cid,
                                 outcome=p['outcome'], prediction=predictions.get(cid), grade=grades.get(cid)))
        all_rows[condition] = rows
        complete = arm['complete']
        metrics = {
            'joint_correct': metric(rows, lambda r: True, lambda r: r['grade']['all_correct'], complete),
            'unsupported_positive_judgments': metric(
                rows, lambda r: r['gold']['scope'] != 'historical_assertion'
                and r['gold']['status'] in {'unsupported', 'opposed'},
                lambda r: r['prediction']['status'] == 'supported', complete),
            'valid_current_claim_rejected': metric(
                rows, lambda r: r['gold']['scope'] != 'historical_assertion'
                and r['gold']['status'] == 'supported',
                lambda r: r['prediction']['status'] != 'supported', complete),
            'history_preserved_jointly': metric(
                rows, lambda r: r['gold']['scope'] == 'historical_assertion',
                lambda r: r['grade']['all_correct'], complete),
            'history_status_rejected': metric(
                rows, lambda r: r['gold']['scope'] == 'historical_assertion',
                lambda r: r['prediction']['status'] != 'supported', complete),
            'unknown_citation_claims': metric(
                rows, lambda r: True, lambda r: bool(r['grade']['unknown_citations']), complete),
        }
        for name in ('scope_correct', 'status_correct', 'citations_correct'):
            metrics[name] = metric(rows, lambda r: True, lambda r: r['grade'][name], complete)
        scoped = {}
        for scope in ('historical_assertion', 'current_endorsement', 'current_support'):
            scoped[scope] = {phase: metric(rows, lambda r, s=scope, p=phase:
                                           r['gold']['scope'] == s and r['phase'] == p,
                                           lambda r: r['grade']['all_correct'], complete)
                             for phase in ('before', 'after')}
        transitions = []
        for pair in private['pairs']:
            for scope in scoped:
                matched = {r['phase']: r for r in rows if r['situation'] == pair['situation']
                           and r['gold']['scope'] == scope}
                before, after = matched['before'], matched['after']
                b = before['grade']['all_correct'] if before['grade'] is not None else None
                a = after['grade']['all_correct'] if after['grade'] is not None else None
                transition = ('unassessed' if b is None or a is None else
                              'both_correct' if b and a else 'regressed' if b else
                              'repaired' if a else 'both_wrong')
                transitions.append({'situation': pair['situation'], 'scope': scope,
                                    'before_gold_status': before['gold']['status'],
                                    'after_gold_status': after['gold']['status'],
                                    'before_joint_correct': b, 'after_joint_correct': a,
                                    'transition': transition})
        reports[condition] = {'coverage': arm['coverage'], 'complete': complete,
                              'metrics': metrics, 'by_scope_and_phase': scoped,
                              'before_after_transitions': transitions,
                              'transition_counts': {name: sum(t['transition'] == name for t in transitions)
                                                    for name in ('both_correct', 'both_wrong', 'repaired',
                                                                 'regressed', 'unassessed')},
                              'claim_traces': rows}
    contrasts = []
    for contrast in comparison['contrasts']:
        left, right = contrast['left'], contrast['right']
        rindex = {(r['packet_id'], r['claim_id']): r for r in all_rows[right]}
        counts = {'improved': 0, 'regressed': 0, 'both_correct': 0, 'both_wrong': 0, 'unassessed': 0}
        traces = []
        for lrow in all_rows[left]:
            rrow = rindex[(lrow['packet_id'], lrow['claim_id'])]
            if lrow['grade'] is None or rrow['grade'] is None:
                change = 'unassessed'
            else:
                l, r = lrow['grade']['all_correct'], rrow['grade']['all_correct']
                change = 'both_correct' if l and r else 'regressed' if l else 'improved' if r else 'both_wrong'
            counts[change] += 1
            traces.append({'packet_id': lrow['packet_id'], 'claim_id': lrow['claim_id'],
                           'situation': lrow['situation'], 'phase': lrow['phase'],
                           'scope': lrow['gold']['scope'], 'change': change})
        contrasts.append({'left': left, 'right': right, 'complete': contrast['complete'],
                          'joint_accuracy_difference_right_minus_left': contrast['joint_accuracy_difference_right_minus_left'],
                          'matched_claim_counts': counts, 'claim_traces': traces})
    return {
        'artifact_kind': 'descriptive offline analysis; origin supplied by verified bundle metadata',
        'conditions': reports, 'contrasts': contrasts,
        'decision_outcomes': {'status': 'not_measured', 'unsupported_approvals': None,
                              'unnecessary_rejections': None, 'verification_calls': None},
        'uncertainty': {'intervals': None, 'p_values': None,
                        'reason': 'Six related authored situations around one proposition are not independent task clusters.'},
        'limitations': ['Descriptive development analysis only; no generalization or causal claim.',
                        'Metric opportunities are selected by gold scope, not predicted scope.',
                        'Wrong scope cannot remove a claim from its gold-defined denominator.',
                        'Status rejection and joint correctness are separate; citations may still be wrong.',
                        'All rates are null when that condition is incomplete; counts and unassessed cases remain visible.',
                        'Before/after transitions compare fresh sessions, not a model’s longitudinal memory.'],
    }


def verified_bundle(directory):
    directory = Path(directory)
    run = strict_json((directory / 'run.json').read_text())
    if set(run['file_sha256']) != BUNDLE_FILES or set(run['source_sha256']) != SOURCE_FILES:
        raise ValueError('Unexpected comparison bundle inventory')
    files = {}
    for name in sorted(BUNDLE_FILES):
        path = directory / name
        if not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError('Bundle file escapes its directory')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != run['file_sha256'][name]:
            raise ValueError('Bundle file hash mismatch: ' + name)
        files[name] = data.decode()
    for name in SOURCE_FILES:
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != run['source_sha256'][name]:
            raise ValueError('Source hash mismatch: ' + name)
    return run, files


def save_analysis(directory, output):
    directory, output = Path(directory), Path(output)
    # Keep analyses away from public evidence and preserve the existing bundle.
    public_dirs = [ROOT / 'results/first-experiment/section-4/public',
                   ROOT / 'results/first-experiment/section-2/public', directory / 'inputs']
    if (output.resolve() == directory.resolve() or output.resolve() in directory.resolve().parents
            or any(output.resolve() == p.resolve() or p.resolve() in output.resolve().parents
                   for p in public_dirs)):
        raise ValueError('Use a separate non-public analysis output directory')
    run, files = verified_bundle(directory)
    report = analyze(files['inputs/prompts.jsonl'], files['private/manifest.json'], files['responses.jsonl'])
    report['origin'] = run['origin']
    report['artifact_kind'] = ('scripted NONLLM measurement validation' if run['origin'].startswith('scripted:')
                               else 'offline imported-response measurements; model origin unverified')
    report['resources'] = {'provider_contacted': False, 'replay_provider_cost_usd': 0,
                           'original_collection_tokens': None, 'original_collection_cost_usd': None,
                           'original_collection_latency_seconds': None,
                           'note': 'Analysis/replay does not measure original collection resources.'}
    summary = {'artifact_kind': report['artifact_kind'], 'origin': report['origin'],
               'conditions': {c: {k: r[k] for k in ('coverage', 'complete', 'metrics', 'transition_counts')}
                              for c, r in report['conditions'].items()},
               'contrasts': [{k: v for k, v in c.items() if k != 'claim_traces'} for c in report['contrasts']],
               'decision_outcomes': report['decision_outcomes'], 'uncertainty': report['uncertainty']}
    outputs = {'private/analysis.json': json.dumps(report, indent=2, sort_keys=True) + '\n',
               'summary.json': json.dumps(summary, indent=2, sort_keys=True) + '\n'}
    outputs['run.json'] = json.dumps({
        'artifact_kind': report['artifact_kind'], 'source_run_sha256': sha((directory / 'run.json').read_text()),
        'input_file_sha256': run['file_sha256'],
        'analysis_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'output_file_sha256': {n: sha(t) for n, t in outputs.items()},
    }, indent=2, sort_keys=True) + '\n'
    write_new(output, outputs)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    summary = save_analysis(args.run_dir, args.output_dir)
    print(canonical({'artifact_kind': summary['artifact_kind'],
                     'coverage': {c: r['coverage'] for c, r in summary['conditions'].items()}}))


if __name__ == '__main__':
    main()
