"""Section 1 teaching demonstration. No model calls or actual build execution."""
import copy
import json

from correction_scope_demo import audit_packet, load_packets


def walkthrough():
    withdrawn = copy.deepcopy(load_packets()[0])
    initial = copy.deepcopy(withdrawn)
    initial['events'] = []
    restored = copy.deepcopy(withdrawn)
    restored['records'].append({
        'record_id': 'fresh-runner-17', 'source_owner': 'independent_runner',
        'proposition_id': 'checks_pass', 'value': True, 'status': 'active',
        'text': 'Fictional new independent report: required checks passed for c17.',
    })
    stages = []
    for label, packet in [('original_report', initial), ('withdrawn_report', withdrawn),
                          ('new_valid_report', restored)]:
        audit = audit_packet(packet)
        claims = {c['claim_id']: c for c in audit['claims']}
        stages.append({
            'stage': label,
            'historical_report': claims['history']['status'],
            'original_source_current_endorsement': claims['endorsement']['status'],
            'current_support': claims['support']['status'],
            'current_support_records': claims['support']['supporting_records'],
            'evidence_prerequisite_met': claims['support']['status'] == 'supported',
        })
    return {
        'artifact_kind': 'scripted teaching demonstration; not model results',
        'limitations': [
            'All reports and source identities are fictional trusted simulation inputs.',
            'The new report is supplied by the script; no verification tool ran.',
            'Evidence eligibility is illustrative, not a model action or real approval.',
            'Stages are one example, not independent experimental observations.',
        ],
        'stages': stages,
    }


if __name__ == '__main__':
    print(json.dumps(walkthrough(), indent=2))
