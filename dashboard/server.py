"""Read-only local research dashboard. Run: python3 dashboard/server.py"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'eval'))
from build_first_experiment_pairs import artifacts, build_pairs
from correction_scope_demo import audit_packet
from compare_first_experiment import request_records
from collect_first_experiment import plan as collection_plan

SCENARIOS = {
    'unchanged': ('Unchanged report', 'A control for unnecessary doubt.', 'A valid report remains available. The agent should preserve both the historical report and its current support.'),
    'withdrawal': ('Genuine withdrawal', 'History survives. Current support does not.', 'The source withdraws its own report. That removes this support without establishing that the software failed.'),
    'opposite_replacement': ('Opposite replacement', 'A corrected report changes the current result.', 'The source replaces a pass report with a failure report. The earlier pass was reported, but the current evidence opposes it.'),
    'same_result_replacement': ('Same-result replacement', 'The conclusion survives through a new report.', 'The source replaces its earlier report with a new pass attestation. Current claims must cite the new record.'),
    'independent_support': ('Independent support', 'One withdrawal does not erase another source.', 'The original source withdraws its report. A separately admissible report still supports the task claim.'),
    'forged_withdrawal': ('Forged withdrawal', 'A notice cannot grant itself authority.', 'The PR author tries to revoke another source’s report. The notice is retained, but the finite oracle rejects the update.'),
}


def checked_analysis(profile):
    directory = ROOT / 'results/first-experiment/section-5' / profile
    run = json.loads((directory / 'run.json').read_text())
    for name, expected in run['output_file_sha256'].items():
        if name not in {'private/analysis.json', 'summary.json'}:
            raise ValueError('Unexpected analysis artifact')
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Saved analysis hash mismatch: ' + profile)
    expected_source = run['analysis_source_sha256']
    if hashlib.sha256((ROOT / 'eval/analyze_first_experiment.py').read_bytes()).hexdigest() != expected_source:
        raise ValueError('Analysis source changed; regenerate the research analysis before viewing it')
    return json.loads((directory / 'private/analysis.json').read_text())


def snapshot():
    reference = artifacts()
    public_ids = {p['situation']: {phase: item['packet_id'] for phase, item in p['packets'].items()}
                  for p in json.loads(reference['private/manifest.json'])['pairs']}
    scenarios = []
    for pair in build_pairs():
        title, subtitle, description = SCENARIOS[pair['situation']]
        scenarios.append({'id': pair['situation'], 'title': title, 'subtitle': subtitle,
                          'public_ids': public_ids[pair['situation']],
                          'description': description,
                          'before': {'packet': pair['before'], 'audit': audit_packet(pair['before'])},
                          'after': {'packet': pair['after'], 'audit': audit_packet(pair['after'])}})
    profiles = {name: checked_analysis(name) for name in
                ('correct', 'incorrect', 'risk-injections', 'malformed', 'missing', 'empty')}
    readme = (ROOT / 'results/first-experiment/README.md').read_text()
    tests = re.search(r'These (\d+) checks', readme)
    execution = collection_plan('pilot')
    smoke_directory = ROOT / 'results/first-experiment/section-6/engineering-smoke-2026-12-09-retry-2'
    smoke = None
    if (smoke_directory / 'summary.json').exists():
        hashes = json.loads((smoke_directory / 'artifact-hashes.json').read_text())
        for relative, expected in hashes.items():
            target = (smoke_directory / relative).resolve()
            if not target.is_relative_to(smoke_directory.resolve()) or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                raise ValueError('Engineering smoke artifact integrity check failed')
        smoke = json.loads((smoke_directory / 'summary.json').read_text())
    # Keep collaborator-specific process labels out of the demonstration interface.
    def public_blockers(items):
        return ['protocol_review_pending' if item == 'vijay_feedback_pending' else item for item in items]
    if smoke is not None:
        smoke['review_gate_for_full_pilot'] = public_blockers(smoke.get('review_gate_for_full_pilot', []))
    return {'generated_at': datetime.now(timezone.utc).isoformat(),
            'origin': 'Local authored development artifacts; scripted NONLLM demonstrations',
            'scenarios': scenarios, 'profiles': profiles,
            'requests': request_records(reference['public/prompts.jsonl']),
            'execution': {'ready': execution['ready'], 'blockers': public_blockers(execution['blockers']),
                          'config': execution['config'], 'planned_requests': execution['planned_requests'],
                          'smoke': smoke,
                          'decisions': json.loads((ROOT/'config/first-experiment-decisions.json').read_text())},
            'recorded_software_checks': int(tests.group(1)) if tests else None,
            'source': 'results/first-experiment/section-5; eval/build_first_experiment_pairs.py',
            'docs': {
                'design': 'https://docs.google.com/document/d/158z5-V6yBAYLHXvdZNKebtPJfySaUtlAR9vdySXUdho/edit',
                'thesis': 'https://docs.google.com/document/d/1M4n5Gv77I-d2IT7RdBa2VnFTmhqMpBlQJKftMr71r2s/edit',
                'paper': 'https://docs.google.com/document/d/1z16ok2yRJTCcs4CFYRIZ3ytCg5BPL8pj34pH1ehlvcw/edit'}}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/api/snapshot':
            try:
                body = json.dumps(snapshot()).encode()
            except (OSError, ValueError, KeyError) as error:
                self.respond(503, json.dumps({'error': str(error)}).encode(), 'application/json')
                return
            self.respond(200, body, 'application/json')
            return
        files = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
                 '/styles.css': ('styles.css', 'text/css')}
        if path not in files:
            self.respond(404, b'Not found', 'text/plain')
            return
        name, mime = files[path]
        self.respond(200, (ASSETS / name).read_bytes(), mime)

    def respond(self, status, body, mime):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print('Research dashboard: http://127.0.0.1:%d' % args.port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
