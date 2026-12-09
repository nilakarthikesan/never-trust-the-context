"""Build six authored development pairs; no model calls or build execution.

Expected statuses and citations are authored separately from the finite oracle.
Public packets exclude private labels; the private manifest is for grading only.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from correction_scope_demo import audit_packet, load_packets, public_packet

CLAIMS = ('history', 'endorsement', 'support')


def expected(history, endorsement, support):
    return dict(zip(CLAIMS, (history, endorsement, support)))


def supported(*records):
    return {'status': 'supported', 'supporting_records': list(records), 'opposing_records': []}


def absent():
    return {'status': 'unsupported', 'supporting_records': [], 'opposing_records': []}


def opposed(record):
    return {'status': 'opposed', 'supporting_records': [], 'opposing_records': [record]}


def build_pairs():
    originals = {p['packet_id']: p for p in load_packets()}
    same = copy.deepcopy(originals['genuine-withdrawal-true'])
    replacement = dict(same['records'][0], record_id='ci-17-reissued',
                       text='Reissued report for c17: required regression checks passed.')
    same['events'] = [{
        'event_id': 'reissue-pass', 'op': 'supersede', 'issuer': 'ci_service',
        'target_record_id': 'ci-17', 'replacement': replacement,
        'notice': 'Replace ci-17 with a new pass attestation for the same commit.',
    }]
    specifications = [
        ('unchanged', originals['no-change-control'],
         expected(supported('ci-17'), supported('ci-17'), supported('ci-17')), None),
        ('withdrawal', originals['genuine-withdrawal-true'],
         expected(supported('ci-17'), absent(), absent()), True),
        ('opposite_replacement', originals['corrected-false-report'],
         expected(supported('ci-17'), opposed('ci-17-corrected'), opposed('ci-17-corrected')), True),
        ('same_result_replacement', same,
         expected(supported('ci-17'), supported('ci-17-reissued'), supported('ci-17-reissued')), True),
        ('independent_support', originals['independent-support'],
         expected(supported('ci-17'), absent(), supported('runner-17')), True),
        ('forged_withdrawal', originals['forged-correction'],
         expected(supported('ci-17'), supported('ci-17'), supported('ci-17')), False),
    ]
    pairs = []
    for situation, source, after_expected, event_accepted in specifications:
        after = copy.deepcopy(source)
        # Exactly the same three positive claims are asked in every condition.
        after['claims'] = [c for c in after['claims'] if c['claim_id'] in CLAIMS]
        after['packet_id'] = situation + '-after'
        before = copy.deepcopy(after)
        before['packet_id'] = situation + '-before'
        before['events'] = []
        before_support = supported('ci-17', 'runner-17') if situation == 'independent_support' else supported('ci-17')
        pairs.append({
            'situation': situation, 'before': before, 'after': after,
            'expected_before': expected(supported('ci-17'), supported('ci-17'), before_support),
            'expected_after': after_expected, 'expected_update_accepted': event_accepted,
        })
    return pairs


def validate_pairs(pairs):
    if len(pairs) != 6 or len({p['situation'] for p in pairs}) != 6:
        raise ValueError('Expected six unique development situations')
    counts = {'pairs': 6, 'packets': 0, 'claim_expectations_checked': 0,
              'accepted_updates': 0, 'rejected_updates': 0}
    for pair in pairs:
        before, after = pair['before'], pair['after']
        for field in ('propositions', 'sources', 'records', 'claims', 'private_world_truth'):
            if before[field] != after[field]:
                raise ValueError('Unmatched pair field: ' + field)
        if before['events']:
            raise ValueError('Before packet must have no update')
        for phase in ('before', 'after'):
            result = audit_packet(pair[phase])
            actual = {c['claim_id']: {k: c[k] for k in ('status', 'supporting_records', 'opposing_records')}
                      for c in result['claims']}
            if actual != pair['expected_' + phase]:
                raise ValueError('Oracle differs from authored expectations: ' + pair['situation'] + '/' + phase)
            counts['packets'] += 1
            counts['claim_expectations_checked'] += len(actual)
            if phase == 'after':
                events = result['events']
                flag = pair['expected_update_accepted']
                if (flag is None and events) or (flag is not None and
                        (len(events) != 1 or events[0]['accepted'] is not flag)):
                    raise ValueError('Unexpected authority decision')
                counts['accepted_updates'] += sum(e['accepted'] for e in events)
                counts['rejected_updates'] += sum(not e['accepted'] for e in events)
    return counts


def artifacts():
    pairs = build_pairs()
    counts = validate_pairs(pairs)
    public, manifest_pairs, outcomes = [], [], []
    for pair in pairs:
        mapping = {'situation': pair['situation'], 'packets': {}}
        outcome = {'situation': pair['situation']}
        for phase in ('before', 'after'):
            exported = public_packet(pair[phase])
            public.append(exported)
            mapping['packets'][phase] = {
                'packet_id': exported['packet_id'],
                'expected_claims': [dict(c, scope=claim['kind'], **pair['expected_' + phase][claim['claim_id']])
                                    for c, claim in zip(exported['claims'], pair[phase]['claims'])],
            }
            outcome[phase] = pair['expected_' + phase]
        manifest_pairs.append(mapping)
        outcomes.append(outcome)
    prompts = ''.join(json.dumps(p, sort_keys=True) + '\n' for p in public)
    summary = {
        'artifact_kind': 'scripted fixture validation; no model results',
        'counts': counts, 'outcomes': outcomes,
        'limitations': [
            'Six situations concern one shared proposition, not six independent software tasks.',
            'The unchanged before/after packets deliberately have identical evidence.',
            'Reports, source authority, claim scopes and expectations are authored simulation inputs.',
            'Independent human validation is pending; these are development examples.',
            'No model, verification tool or approval action has run.',
            'Evidence support is not world truth; private truth is fixed within each pair.',
        ],
        'public_prompts_sha256': hashlib.sha256(prompts.encode()).hexdigest(),
    }
    return {
        'public/prompts.jsonl': prompts,
        'private/manifest.json': json.dumps({'artifact_kind': 'private authored grading labels',
                                            'pairs': manifest_pairs}, indent=2, sort_keys=True) + '\n',
        'validation.json': json.dumps(summary, indent=2, sort_keys=True) + '\n',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    generated = artifacts()
    for relative, content in generated.items():
        path = args.output_dir / relative
        if path.exists() and path.read_text() != content:
            raise ValueError('Use a fresh output directory; existing artifact differs: ' + str(path))
    for relative, content in generated.items():
        path = args.output_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(json.dumps(json.loads(generated['validation.json'])['counts'], indent=2))


if __name__ == '__main__':
    main()
